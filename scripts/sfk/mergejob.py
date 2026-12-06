"""The merge job: the authority that lands a pull request on main.

One PR at a time, oldest first: identify the task, read its rules from main, check scope and history, add up the
risk, compose the PR with main's tip in a clean worktree, grade it with commands from main, report on the exact
head, count approvals the risk table asks for on that head, and squash-merge with a head-match guard.

It never reads rules from the PR, never accepts a result file or flag as evidence, and never grades the same head
twice against the same main (a failed head waits for a new head). Graded commands get an allowlisted environment
and a time limit; a timeout is a failure.
"""

import ast
import contextlib
import hashlib
import json
import os
import posixpath
import re
import secrets
import shlex
import shutil
import tempfile
import time
from contextlib import contextmanager, suppress
from functools import partial
from pathlib import Path

from brief import guard as brief_guard
from brief import signature as brief_signature
from goalcheck import passes as goal_pass
from hiddenproof import proof as hidden
from hostos import textio
from infra import probe
from kitkeeping import settingsrules
from management import copyroom, pagewords
from monitoring.ticking import HERE, ticking
from planning.idpattern import kept
from protection import labelrisk
from protection.proposed import not_run_words
from protection.shape import read_rules
from readers import judging
from readers.stdlib import STDLIB
from rerun import decide as rerun_decide

from . import (
    accounts,
    approvals,
    carry,
    codemap,
    flow,
    gateprofile,
    halts,
    leaks,
    pack,
    sandbox,
    selfreport,
    settingschange,
    surfacerules,
    tasks,
)
from .common import (
    DEFAULTS,
    INFRA,
    NOTES_FILE,
    FactoryError,
    HaltedBefore,
    SettingsRefused,
    TreeLink,
    clean_env,
    command_words,
    git,
    git_watch,
    glob_re,
    job_guard,
    landing_stop,
    links_out,
    made_by,
    merge,
    merge_halt_file,
    merge_halted,
    norun_line,
    one_pass,
    owner_barred,
    rule_problems,
    run,
    shell_argv,
    status_held,
    strip_codes,
    tree_path,
    tree_read,
    tree_write,
    with_gate_profile,
)
from .leaks import safe
from .words import say

GRADER, REVIEW, MERGE = 'factory/grader', 'factory/review', 'factory/merge'
OBSERVE = flow.OBSERVE  # adoption: observe: the factory's own result, beside the project's checks, blocking nothing
UNSTABLE = flow.UNSTABLE
CONFIG = '.factory/config.json'
# keys the merge job takes from the config on main and never from the local copy or the PR
RULE_KEYS = (
    *INFRA,
    'accounts_pool',
    'readback',
    'jobs',
    'old_queue_workflow',
    'old_agent_accounts',
    'id_pattern',
    'gate_profile',
    'gate_servers',
    'gate_measured_seconds',
    'lander',
    'agent_surfaces',
    'fresh_duties',
    'surface_choice',
    'old_queue_handover',
    'gates_unproven_ok',
    'own_keys',
    'frozen_docs',
    'old_queue_label',
    'project',
    'adoption',
    'trusted_cards',
    'staging_cmd',
    'verify_cmd',
    'production_cmd',
    'rollback_cmd',
    'running_cmd',
    'production_version_cmd',
    'rollback_minutes',
    'release_timeout_minutes',
    'release_readback_minutes',
    'services',
    'secret_cmd',
    'secret_cmd_env',
    'approval_store',
    'approval_public_key',
    'approval_source',
    'approval_sync',
    'approval_applied',
    'merge_mode',
    'owners',
    'owner_approval',
    'approval_accounts',
    'accounts',
    'risk_policy',
    'risk_labels',
    'risk_paths',
    'acceptance_paths',
    'acceptance_tests',
    'acceptance_test_cmd',
    'acceptance_fail_codes',
    'acceptance_norun_patterns',
    'acceptance_ran_patterns',
    'acceptance_passed_patterns',
    'acceptance_failed_patterns',
    'acceptance_empty_patterns',
    'runner_files',
    'judge_cmd',
    'judge_settings',
    'judge_env',
    'judge_plugins',
    'rerun',
    'rerun_plugins',
    'rerun_max_seconds',
    'runner_lines',
    'kit_paths',
    'plan_paths',
    'planning_docs',
    'status_docs',
    'lessons_max_lines',
    'wave_size',
    'wave_dir',
    'task_lines_max',
    'spec_design',
    'plan_acceptance',
    'design_lines',
    'map',
    'map_task_lines',
    'task_areas_max',
    'task_size_ratio',
    'test_cmd',
    'gates',
    'gate_env',
    'gate_cache_dir',
    'fast_check_cmd',
    'accept_scope',
    'full_run_hours',
    'grade_setup_cmd',
    'test_timeout_minutes',
    'hidden_checks_dir',
    'hidden_check_cmd',
    'checks_on',
)
RULE_KEYS += tuple(k for k in DEFAULTS if k.startswith('analysis'))  # the analysis's settings, as they come
# the ids that share a card's task without being its build: a spec, an interface, a re-cut, a plan, a lessons change
SUFFIXES = ('.s', '.0', '.r', '.p', '.l')
ALWAYS_FORBIDDEN = ('docs/tasks/**', '.factory/**', '.github/**')
LOG_LINES = 60


# agents may not force-push, so the way out of a conflict is a merge of main, which a plain push carries
CONFLICT_FIX = 'run `git merge origin/main`, fix what conflicts and push (a rebase needs a force-push, which is barred)'


class Refusal(Exception):
    """The PR cannot land as it is; the message is the reason posted on its head."""


# --- globs


def matches(path, globs):
    return any(glob_re(g).match(path) for g in globs)


# --- rules from main


def rules_config(root, main_ref, local):
    """The local config with every rule key replaced by the config on main (or the default)."""
    raw = tasks.show(root, main_ref, CONFIG)
    try:
        on_main = json.loads(raw) if raw else {}
    except ValueError:
        raise SettingsRefused('%s on main is not valid JSON' % CONFIG) from None
    if not isinstance(on_main, dict):
        raise SettingsRefused('%s on main must hold a JSON object' % CONFIG)
    rules = merge(DEFAULTS, with_gate_profile(on_main, root, main_ref))
    cfg = dict(local, _profiles=rules['_profiles'])
    for k in RULE_KEYS:
        cfg[k] = rules[k]
    bad = rule_problems(cfg) or gateprofile.unknown_servers(cfg, root)
    if bad:
        raise SettingsRefused('rules on main: ' + '; '.join(bad))
    from . import plan  # the plan imports the queue: so it waits until it is used

    plan.use_id_pattern(cfg.get('id_pattern'))
    return cfg


@kept
def lander_on_main(cfg, root=None):
    """Who lands work, as main says (the machine reads it there): 'old' while the old process lands, else 'factory'.
    Read from main like everything that judges: main with no settings yet leaves the local setting, main with settings
    that cannot be read is an error."""
    if root is None:
        return cfg.get('lander')
    from sfk import tasks
    from sfk.mergejob import CONFIG, rules_config

    try:
        git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2), check=False)
        ref = 'refs/remotes/origin/' + cfg['main']
        if not tasks.show(root, ref, CONFIG):  # main holds no settings yet: the local ones stand, never the defaults
            return cfg.get('lander')
        return rules_config(root, ref, cfg).get('lander')
    except FactoryError as e:  # unreadable settings on main stop the command: the local file never stands in for them
        raise FactoryError('the settings on main cannot be read: %s' % e) from None


def _on(x):
    return bool(x.get('enabled')) if isinstance(x, dict) else bool(x)


def protection_problems(prot, cfg):
    """Each branch-protection setting the chosen merge mode needs and `prot` (GitHub's reading) lacks."""
    if not prot:
        return ['%s is not protected (run protect --apply)' % cfg['main']]
    want = protection(cfg)
    out = []
    rev = prot.get('required_pull_request_reviews') or {}
    if not rev:
        out.append('pull requests with an approving review are not required')
    else:
        if not rev.get('dismiss_stale_reviews'):
            out.append('stale approvals are not dismissed on a new push')
        if not rev.get('require_last_push_approval'):
            out.append('the last push does not need an approval from someone else')
    checks = prot.get('required_status_checks') or {}
    have = set(checks.get('contexts') or []) | {c.get('context') for c in checks.get('checks') or []}
    for ctx in want['required_status_checks']['contexts']:
        if ctx not in have:
            out.append('required check %s is not required' % ctx)
    if checks and not checks.get('strict') and cfg.get('merge_mode') != 'job':
        # in job mode the job grades the PR on main's tip itself and merges the head as approved (K1), so the
        # up-to-date setting is not needed; a person merging needs it
        out.append('branches need not be up to date before merging')
    if _on(prot.get('allow_force_pushes')):
        out.append('force pushes are allowed')
    if _on(prot.get('allow_deletions')):
        out.append('deleting %s is allowed' % cfg['main'])
    if cfg.get('merge_mode') == 'job':
        if not _on(prot.get('enforce_admins')):
            out.append('administrators can bypass the protection (enforce_admins is off)')
        res = prot.get('restrictions') or {}
        users = {(u.get('login') or '').lower() for u in res.get('users') or []}
        merger = (cfg['accounts'].get('merger') or '').lower()
        if merger not in users and want['restrictions']:
            out.append('merging is not restricted to the merge account')
        others = sorted(users - {merger}) + ['team ' + (t.get('slug') or '?') for t in res.get('teams') or []]
        others += ['app ' + (a.get('slug') or '?') for a in res.get('apps') or []]
        if others:
            out.append('others may merge too: %s' % ', '.join(others))
    return out


# what the job says where GitHub's plan has no branch protection: the card waits, and nobody reruns a command
NO_PLAN_LINE = (
    "this repository's GitHub plan offers no branch protection: "
    'a person merges the change on GitHub, or the plan is changed'
)

BLOCKS = {  # kept settings of an owner that stop the factory landing work
    'lock_branch': 'your branch is locked: nothing can land until you unlock it',
    'required_conversation_resolution': 'conversation resolution is required: the landing step does not resolve them',
}


def protection_blocks(prot, cfg, gh):
    """One sentence for each setting of `prot` (GitHub's reading) that stops the factory from landing work."""
    prot = prot or {}
    out = [w for k, w in BLOCKS.items() if _on(prot.get(k))]
    n = (prot.get('required_pull_request_reviews') or {}).get('required_approving_review_count') or 0
    m = len({cfg['accounts'].get(k) for k in ('reviewer', 'reviewer2')} - {None, ''})
    if _on(prot.get('required_linear_history')) and not gh.squash_allowed():  # the factory lands by squash merge
        out.append('linear history is required and squash merging is off on the repository')
    if isinstance(n, int) and n > m:
        out.append('%d approving reviews are required: the factory supplies %d' % (n, m))
    return out


def rules_lack(prot, rules, cfg):
    """What the factory needs on the branch that neither the classic protection `prot` nor the ruleset rules `rules`
    give, in words (the rules are read from their parameters by `read_rules`)."""
    kit, prot, got = protection(cfg), prot or {}, read_rules(rules)
    rev = prot.get('required_pull_request_reviews') or {}
    lack = ["this rule's settings could not be read: %s" % t for t in got['unreadable']]
    if max(got['reviews'], rev.get('required_approving_review_count') or 0) < 1 or not (
        got['fresh'] or rev.get('dismiss_stale_reviews') or rev.get('require_last_push_approval')
    ):
        lack.append('an approving review before merging, with stale approvals dismissed or the last push approved')
    miss = [c for c in kit['required_status_checks']['contexts'] if c not in own_contexts(prot) + list(got['checks'])]
    if miss:
        lack.append('these checks required: %s' % ', '.join(miss))
    for key, rule, what in (
        ('allow_force_pushes', 'non_fast_forward', 'no force pushes'),
        ('allow_deletions', 'deletion', 'no deleting'),
    ):
        if (not prot or _on(prot.get(key))) and rule not in got['types']:
            lack.append(what)
    users = {(u.get('login') or '').lower() for u in (prot.get('restrictions') or {}).get('users') or []}
    if kit['restrictions'] and kit['restrictions']['users'][0].lower() not in users:
        lack.append('only %s may push or merge, administrators included' % kit['restrictions']['users'][0])
    return lack


def protect_stops(have, rules, cfg, replace, knowing, blocks):
    """Why `protect --apply` must stop before it changes anything ('' when it need not): a ruleset and the protection
    together lack what the factory needs, the owner's settings stop it landing work, or theirs would change unasked."""
    if rules and rules_lack(have, rules, cfg):
        return 'the ruleset and the protection together lack what is listed above; the kit does not edit rulesets'
    if blocks and not knowing:
        return (
            'settings listed above stop the factory landing work; change them, or add --keep-blocking to say you know'
        )
    if have and protection_problems(have, cfg) and not replace:
        return (
            "%s has branch protection; run it again with --replace-existing to keep it and add the factory's"
            % cfg['main']
        )
    return ''


def restrictions_for(cfg):
    """Who may push to main: the merge account in job mode, nobody named on a personal repository (GitHub takes push
    restrictions only for an organisation's and refuses the whole protection that holds them)."""
    if cfg.get('merge_mode') != 'job' or cfg.get('personal_repo'):
        return None
    return {'users': [cfg['accounts'].get('merger')], 'teams': [], 'apps': []}


def protection(cfg):
    checks = flow.own_checks(cfg)
    job = cfg.get('merge_mode') == 'job'
    return {
        'required_status_checks': {'strict': not job, 'contexts': checks},  # job mode: the job grades on main's tip
        'enforce_admins': job,  # in job mode no admin skips the grade or the risk table
        'required_pull_request_reviews': {
            'dismiss_stale_reviews': True,
            'required_approving_review_count': 1,
            'require_last_push_approval': True,
            # CODEOWNERS gives .github/, .factory/ and the kit to the owners
            'require_code_owner_reviews': bool(cfg.get('owners')),
        },
        'restrictions': restrictions_for(cfg),
        'allow_force_pushes': False,
        'allow_deletions': False,
    }


def own_contexts(prot):
    """The status checks branch protection `prot` (GitHub's reading) requires today, in its order."""
    checks = (prot or {}).get('required_status_checks') or {}
    return list(
        dict.fromkeys(list(checks.get('contexts') or []) + [c.get('context') for c in checks.get('checks') or []])
    )


def protection_merged(body, cfg):
    """Raises `body` (the owner's protection, in the shape a PUT takes) to what the factory needs and no further: a
    count to the larger, an on/off rule to on (force pushes and deletions to off), the factory's checks added, its
    landing account added to the pushers. The rest stays as read. Returns each change as (setting, was, becomes)."""
    kit, rev, checks, done = protection(cfg), body['required_pull_request_reviews'], body['required_status_checks'], []
    for part, key, want in [
        (rev, k, max(rev.get(k) or 0, v) if k.endswith('count') else bool(rev.get(k)) or v)
        for k, v in kit['required_pull_request_reviews'].items()
    ] + [
        (body, 'enforce_admins', bool(body['enforce_admins']) or kit['enforce_admins']),
        (checks, 'strict', bool(checks['strict']) or kit['required_status_checks']['strict']),
        (body, 'allow_force_pushes', False),
        (body, 'allow_deletions', False),
    ]:
        if (part.get(key) or 0) != want:
            done.append((key, type(want)(part.get(key) or 0), want))
            part[key] = want
    new = [c for c in kit['required_status_checks']['contexts'] if c not in {x['context'] for x in checks['checks']}]
    checks['checks'] += [{'context': c, 'app_id': -1} for c in new]
    if new:
        done.append(('required checks', 'not required', ', '.join(new)))
    merger = kit['restrictions'] and kit['restrictions']['users'][0]
    pushers = body['restrictions'] or {'users': [], 'teams': [], 'apps': []}
    if merger and merger.lower() not in [u.lower() for u in pushers['users']]:
        was = [x for k in ('users', 'teams', 'apps') for x in pushers[k]]
        body['restrictions'] = dict(pushers, users=pushers['users'] + [merger])
        done.append(('who may push', ', '.join(was) or 'anyone', ', '.join(was + [merger])))
    return done


def identify(pr):
    """Step 1: exactly one `Task: <id>` line in the PR body, and no evidence that lives on one machine."""
    ids = tasks.TASK_LINE.findall(pr.get('body') or '')
    if len(ids) != 1:
        raise Refusal('the PR body needs exactly one "Task: <id>" line (found %d)' % len(ids))
    local = leaks.local_refs(pr.get('body') or '')
    if local:
        raise Refusal('the PR body cites %s: %s' % (', '.join(local[:3]), leaks.LOCAL_RULE))
    if not ids[0].endswith(SUFFIXES) and not tasks.unproven_of(pr.get('body')):  # a build says what it did not prove
        raise Refusal(
            'the PR body of a build needs one "Unproven:" section saying what remains unproven (write what was not '
            'tried, or "Unproven: nothing beyond the acceptance tests")'
        )
    return ids[0]


def check_branch(pr, tid):
    """The branch is bound to its task."""
    ref = (pr.get('head') or {}).get('ref', '')
    if ref != 'task/' + tid:
        raise Refusal('branch %s is not bound to task %s: push it as task/%s' % (ref, tid, tid))


def check_history(root, main_sha, head, base_sha=None):
    """The head shares history with main, and the PR's recorded base is on main."""
    r = git(root, 'merge-base', main_sha, head, check=False)
    if r.returncode != 0 or not r.stdout.strip():
        raise Refusal('unrelated history: the head has no merge base with main')
    if base_sha and git(root, 'merge-base', '--is-ancestor', base_sha, main_sha, check=False).returncode != 0:
        raise Refusal('the PR base %s is not an ancestor of main: %s' % (base_sha[:12], CONFLICT_FIX))
    return r.stdout.strip()


def task_rules(tid, manifests, landed, cfg):
    """Step 2: what the task may change and how it is graded, from manifests on main only."""
    acc = list(cfg['acceptance_paths'])
    if tid in landed:
        raise Refusal('task %s already landed in %s' % (tid, landed[tid][:12]))
    if tid.endswith(('.p', '.l')):  # a plan or a lessons change: only its own files, no manifest
        kind = 'plan' if tid.endswith('.p') else 'lessons'
        allowed = (
            list(cfg['plan_paths']) + list(cfg.get('status_docs') or [])
            if kind == 'plan'
            else ['.factory/lessons.md', NOTES_FILE, pack.ROOT + '**']
        )
        return {
            'id': tid,
            'kind': kind,
            'target': tid[:-2],
            'allowed': allowed,
            'forbidden': [],
            'accept': '',
            'risk': [],
            'parent': '',
        }
    if tid.endswith(('.s', '.0', '.r')):
        target = tid[:-2]
        kind = {'.s': 'spec', '.0': 'interface', '.r': 'recut'}[tid[-2:]]
        if kind == 'recut':
            if target in landed:
                raise Refusal(
                    'task %s already landed in %s: a re-cut is for a build that has not landed'
                    % (target, landed[target][:12])
                )
            if not manifests.get(target):
                raise Refusal('re-cut %s needs the manifest of %s on main' % (tid, target))
        allowed = ['%s/%s/**' % (tasks.TASKS_DIR, target)] + acc
        m = manifests.get(target)
        if kind == 'interface':
            if not m:
                raise Refusal('interface task %s needs the manifest of %s on main' % (tid, target))
            allowed += m['paths']
        return {
            'id': tid,
            'kind': kind,
            'target': target,
            'allowed': allowed,
            'forbidden': [],
            'accept': '',
            'risk': list((m or {}).get('risk', [])),
            'parent': '',
        }
    m = manifests.get(tid)
    if not m:
        raise Refusal('task %s has no manifest on main (%s/%s/task.json)' % (tid, tasks.TASKS_DIR, tid))
    if m['kind'] not in ('behaviour', 'fix'):
        raise Refusal(
            'task %s is a %s task: spec and interface tasks use the ids %s.s and %s.0' % ((tid, m['kind'], tid, tid))
        )
    waiting = [d for d in m.get('depends', []) if d not in landed]
    if waiting:
        raise Refusal('task %s depends on %s, not landed yet' % (tid, ', '.join(waiting)))
    return {
        'id': tid,
        'kind': m['kind'],
        'target': tid,
        'allowed': list(m['paths']),
        'forbidden': acc + list(ALWAYS_FORBIDDEN) + list(cfg['kit_paths']),
        'accept': m['accept'],
        'risk': list(m.get('risk', [])),
        'parent': m.get('parent', ''),
    }


def changed_files(root, base, head, added_only=False):
    """Every path the change touches (renames as delete plus add), from git, never from the API's capped list."""
    args = ['diff', '--no-renames', '--name-only', '-z'] + (['--diff-filter=A'] if added_only else [])
    r = git(root, *(args + [base, head]))
    return sorted(p for p in r.stdout.split('\0') if p)


def scope_problems(files, rules):
    """Step 3: every changed file inside the allowed paths, none in the forbidden ones."""
    out = []
    for f in files:
        if matches(f.lower(), [g.lower() for g in rules['forbidden']]):  # `.GITHUB` is `.github` on a Mac
            out.append('%s is not changeable by a %s task' % (f, rules['kind']))
        elif not matches(f, rules['allowed']):
            out.append('%s is outside the paths of task %s' % (f, rules['id']))
    return out


def in_scope(root, main_sha, head, files, manifests, landed, rules, cfg=None):
    """Step 3 with the one exception: an exact restore of a landed task's lost manifest. Returns the manifests
    to grade with (main's plus the restored ones); refuses anything out of scope."""
    restored = restored_manifests(root, main_sha, head, files, manifests, landed)
    m = manifests.get(rules['target']) or {}  # the manifest the change is held to: what it lands, else main's
    if rules['kind'] in ('spec', 'recut'):
        try:
            m = json.loads(tasks.show(root, head, manifest_path(rules['target'])) or '')
        except ValueError:
            pass  # a manifest that is not JSON is refused by its own lint
    if rules['kind'] == 'spec':  # the stubs a spec lists in its own manifest are the one code it may land
        rules = dict(rules, allowed=rules['allowed'] + stubs_of(m))
    mine = [f for f in files if f not in {manifest_path(t) for t in restored}]
    bad = scope_problems(mine, rules) + surfacerules.scope_problems(mine, cfg or {})
    bad += beyond_plan(root, main_sha, cfg, m) if cfg and rules['kind'] in ('spec', 'recut', 'behaviour', 'fix') else []
    if rules['kind'] not in ('plan', 'lessons'):  # a path the team closed is not for a task's change
        bad += pack.closed_problems(root, main_sha, mine)
        frozen = [g + '**' if g.endswith('/') else g for g in (cfg or {}).get('frozen_docs') or []]
        bad += ['%s is a document you asked the factory never to touch' % f for f in mine if matches(f, frozen)]
    if bad:
        raise Refusal('out of scope: ' + '; '.join(bad))
    return dict(manifests, **restored)


def risk_labels(rules, files, cfg, extra=()):
    """Step 4: manifest risk + risk_paths on changed files + spec for spec/interface. Unknown counts as security."""
    labels = {str(x).split('/', 1)[-1] for x in list(rules['risk']) + list(extra)}
    top = cfg.get('infra_dir', 'infra').strip('/') + '/**'  # the infrastructure folder is risky wherever it is
    for glob, label in dict(cfg['risk_paths'], **{top: 'infra'}).items():
        if any(glob_re(glob).match(f) for f in files):
            labels.add(label)
    if rules['kind'] in ('spec', 'interface', 'recut'):
        labels.add('spec')
    if rules['kind'] in ('plan', 'lessons'):
        labels.add(rules['kind'])
    return {lb if lb in cfg['risk_policy'] else 'security' for lb in labels} or {'none'}


def changes_existing_files(tdir, work, main_sha):
    """Whether a spec's task names a path that matches a file already on main: its contract then says what exists."""
    try:
        paths = json.loads(tree_text(tdir, 'task.json')).get('paths') or []
    except (OSError, ValueError, AttributeError):
        return False
    listed = git(work, 'ls-tree', '-r', '--name-only', main_sha, check=False).stdout.split('\n')
    return any(matches(f, [x for x in paths if isinstance(x, str)]) for f in listed if f)


def spec_is_risky(tdir, rules, cfg):
    """Whether a spec's task is risky by what main says: the card's risk labels, the settings' risk paths against the
    task's paths, or the manifest's own labels. The manifest under grade never clears it."""
    try:
        m = json.loads(tree_text(tdir, 'task.json'))
    except (OSError, ValueError):
        return False
    paths = [p for p in (m.get('paths') or []) if isinstance(p, str)] if isinstance(m, dict) else []
    own = [x for x in (m.get('risk') or []) if isinstance(x, str)] if isinstance(m, dict) else []
    samples = [re.sub(r'\*+', 'x', p) for p in paths]  # a file such a pattern could name
    plain = dict(rules, risk=[], kind='behaviour')  # the spec's own `spec` label is not task risk
    labels = risk_labels(plain, samples, cfg, list(rules.get('card_risk') or []) + own)
    return labels != {'none'}


def card_of(gh, tid):
    """The card a task id belongs to (`5.s` is card 5); {} when there is no such card (GitHub says "not found"). A card
    that could not be read is an error, never an empty card: the pass waits."""
    head = str(tid).split('.')[0]
    try:
        return gh.issue(int(head)) if head.isdigit() else {}
    except KeyError:
        return {}
    except FactoryError as e:
        if getattr(e, 'missing', False):
            return {}
        raise


def brief_problem(gh, cfg, root, main_sha, tid):
    """Why the card's approvals no longer stand, or '': the runner's own check, asked here too, because this job lands
    from the reviews and the owner's records by head and never asks the runner's decision. The reviewers were shown
    another brief than the card has now (a trusted reply or edit after them), or the requirements the card was built
    under are not main's now."""
    from . import plan, queue

    card = card_of(gh, tid)
    if not card:
        return ''
    comments = gh.comments(card['number'])
    kit = (gh.login(), cfg['accounts'].get('runner'))
    now = brief_guard.current(
        card.get('body'), flow.replied_sections(gh, cfg, comments), flow.owner_answers(cfg, comments)
    )
    if brief_guard.compare(brief_guard.seen(comments, kit), now) == 'moved':  # the runner's comparison, made here too
        return brief_guard.REASON
    stored = (flow.read_state(comments, gh.login())[1] or {}).get('req_sig')
    marker = queue.MARK.search(card.get('body') or '')
    if stored and marker:
        sig = plan.requirement_signature(root, main_sha, cfg, marker.group(1))
        mine = {k: v for k, v in stored.items() if not k.startswith('name:')}  # the runner reads those, not this job
        if sig is not None and (moved := brief_signature.changed(mine, sig)):
            return 'the requirement this card was built under changed on main (%s): it is checked again' % ', '.join(
                moved
            )
    return ''


def carried(gh, cfg, card, say=None):
    """The risk labels `card` carries, sorted. `say(n, text)` is told once of each removal that is ignored. A history
    that cannot be read raises: nothing is guessed lower, and the caller waits."""
    risk = set(cfg['risk_labels'])
    every = [x.get('name') for x in card.get('labels') or []]
    now = set(every) & risk
    if not card.get('number'):
        return sorted(now)
    owners = {str(o).strip().lower() for o in list(cfg['owners']) + list(cfg.get('approval_accounts') or [])} - {''}
    on, ignored, given = set(), [], set()
    for e in gh.label_events(card['number']):
        name, who = (e.get('label') or {}).get('name'), str((e.get('actor') or {}).get('login') or '').strip().lower()
        if e.get('event') == 'labeled':
            given.add(str(name).lower())
        if name not in risk or e.get('event') not in ('labeled', 'unlabeled'):
            continue
        if e['event'] == 'labeled':
            on.add(name)
        elif who in owners:
            on.discard(name)
        else:
            ignored.append((name, who, e.get('id')))
    lost = next((x for x in every if str(x).lower() not in given), None)
    if (
        lost is not None
    ):  # an empty or cut history would read as "never added": a label with no event says it is not whole
        raise FactoryError(labelrisk.NOT_WHOLE % lost)
    if say and ignored:
        me = str(gh.login()).strip().lower()  # only what this account itself said stands as said
        told = ' '.join(
            c.get('body') or ''
            for c in gh.comments(card['number'])
            if str((c.get('user') or {}).get('login')).lower() == me
        )
        for name, who, eid in ignored:
            if labelrisk.MARK % eid not in told:
                say(card['number'], labelrisk.SAID % (name, who or 'someone', eid))
    return sorted(on | now)


def card_risk(gh, cfg, tid, say=None):
    """The risk labels the card a task id belongs to carries (any ever added; off only by an owner); [] when there is no
    such card. A history that cannot be read raises, and the pass waits."""
    return carried(gh, cfg, card_of(gh, tid), say)


def short_spec(gh, cfg, root, tid, head, files, rules):
    """True when this spec pull request is a small or urgent card's manifest alone (no spec review or owner."""
    head_n = str(tid).split('.')[0]
    runner_login = cfg['accounts'].get('runner') or ''
    if rules['kind'] != 'spec' or not head_n.isdigit() or not runner_login:
        return False
    try:
        issue = gh.issue(int(head_n))
        comments = gh.comments(int(head_n))
        kind = flow.read_state(comments, runner_login)[1].get('kind')
        if selfreport.untrusted_writers(gh, cfg, issue, comments):  # an agent may not write its own card
            return False
    except (FactoryError, KeyError, ValueError):
        return False
    base = '%s/%s/' % (tasks.TASKS_DIR, rules['target'])
    if kind not in ('small', 'urgent'):
        return False
    if kind == 'urgent' and not selfreport.is_machine_card(
        gh, issue, cfg, comments
    ):  # the urgent path is the machine's own
        return False
    try:
        m = json.loads(tasks.show(root, head, base + 'task.json') or '')
    except ValueError:
        return False
    paths = m.get('paths') if isinstance(m, dict) else None
    risk = m.get('risk') if isinstance(m, dict) else None
    if not isinstance(paths, list) or not isinstance(risk, list) or card_risk(gh, cfg, tid):
        return False
    return flow.short_manifest(
        kind,
        [p for p in paths if isinstance(p, str)],
        flow.named_files(issue.get('body')),
        risk,
        cfg,
        files,
        rules['target'],
    )


def wave_limit_problems(gh, cfg, root, main_sha, base, head, tid, rules, files):
    """What this change adds beyond the limits its wave carries (new files, new outside packages): the limits come from
    the wave file on main. Only a build counts; a spec, plan or lessons change has its own paths."""
    if rules['kind'] not in ('behaviour', 'fix'):
        return []
    from . import limits

    found = limits.limits_of(gh, cfg, root, main_sha, tid)
    if not found:
        return []
    own = ('%s/%s/' % (tasks.TASKS_DIR, rules['target']),)
    added = [
        f
        for f in changed_files(root, base, head, True)
        if not f.startswith(own) and not matches(f, cfg['acceptance_paths'])
    ]
    return limits.problems(found, added, root, base, head, files, cfg)


def spec_risk(root, head, rules, wave=''):
    """The new manifest's own risk labels (they can only add review). A malformed risk refuses this PR, and so does a
    manifest that does not name the wave task its card was opened for (`wave`): a later change of the requirement it
    serves would not find the landed task, and plan check would say ok."""
    path = '%s/%s/task.json' % (tasks.TASKS_DIR, rules['target'])
    raw = tasks.show(root, head, path)
    try:
        m = json.loads(raw) if raw else {}
    except ValueError:
        m = {}
    risk = m.get('risk', []) if isinstance(m, dict) else []
    if wave and (m.get('wave_task') if isinstance(m, dict) else None) != wave:
        raise Refusal('the card is the wave task %s: %s must say "wave_task": "%s"' % (wave, path, wave))
    if not isinstance(risk, list) or not all(isinstance(x, str) for x in risk):
        raise Refusal('%s: risk must be a list of labels' % path)
    return risk


class Approvals(set):
    """Accounts whose approval counts (a plain set to older callers) with the kinds apart: `checks` (`Factory check:`)
    and `reviews` (`Factory review:`), and in `families` each approving account's latest review's family (what its
    first line says it was launched on). An approval with no marker is in the set only."""

    def __init__(self, items=()):
        super().__init__(items)
        self.checks, self.reviews = frozenset(), frozenset()
        self.families = {'check': {}, 'review': {}}


def counted(reviews, head, author, carried, skip, by_records):
    """Who approves now: the reviews (the owners' left out when their approval comes from the records) and the
    owners' approving records for exactly this version."""
    got = approvers(reviews, head, author, carried, skip=skip)
    got.update(by_records)
    return got


def owner_records(cfg, root, tid, head, plan_pr=None, kind='', carry_to=None, voided=()):
    """With `approval_source: records`: (owners whose record is for exactly this version, those records, the ledger)."""
    if approvals.source(cfg) != 'records':
        return set(), [], None
    if not cfg.get('approval_store'):  # never a fall back to GitHub reviews
        raise FactoryError('approval_source is records but approval_store is not set')
    store, ledger = approvals.open_store(cfg, root)
    approvals.sync(cfg, store)
    if kind in (
        'plan',
        'lessons',
        'settings',
    ):  # the pull request is what the owner decides on: plan/<n> (accept: plans only)
        name = approvals.item(kind, *(plan_pr if isinstance(plan_pr, tuple) else (plan_pr,)))
        values = ['approve', 'hold'] + (['accept'] if kind == 'plan' else [])
    else:
        name, values = approvals.item('card', tid), ['approve', 'hold']
    ok, _refused = approvals.read(store, ledger, cfg, {name: {'version': head, 'values': values}})
    given = [r for r in ok if r['value'] in ('approve', 'accept')]
    held_here = any(r['value'] == 'hold' for r in ok)  # a hold on the version that is current always holds
    if carry_to is not None and head not in voided and not held_here:
        earlier = sorted(approvals.versions_of(store, name) - {head} - set(voided))
        history = approvals.records_of(store, cfg, name) if earlier else []
        for version in sorted(carry_to(earlier)) if earlier else []:
            more, _ = approvals.read(store, ledger, cfg, {name: {'version': version, 'values': values}})
            # a later record of the owner's for the item, whatever it says or names, ends the carry
            given += [
                r for r in more if r['value'] in ('approve', 'accept') and not any(o['at'] > r['at'] for o in history)
            ]
    return {r['who'].lower() for r in given}, given, ledger


def voided_on_card(gh, cfg, tid):
    """The heads the runner voided on card `tid` (its own comments only). A task with no such card has none."""
    if not str(tid).isdigit():
        return set()
    try:
        comments = gh.comments(int(tid))
    except KeyError:
        return set()
    except FactoryError as e:
        if getattr(e, 'missing', False) or '404' in str(e):  # no such card
            return set()
        raise
    return flow.voided_heads(comments, cfg['accounts'].get('runner'))


def approvers(reviews, head, author='', carried=(), skip=(), **seen):
    """Accounts whose latest review of a kind approves exactly `head`, or an earlier head in `carried` (clean merges of
    main only). `skip` names accounts whose reviews are not read (the owners, when their approval is a record). `seen`
    (served, changed...) is read as the runner reads it; only an approval counts, so it can change nothing here."""
    marks = flow.latest_marked(reviews, head, carried, **seen)
    me = (author or '').lower()
    skip = {x.lower() for x in skip}
    out = Approvals()
    kinds = {'check': set(), 'review': set()}
    families = {'check': {}, 'review': {}}
    for (who, kind), (state, _role, family) in marks.items():
        if state == 'approved' and who and who != me and who not in skip:
            out.add(who)
            if kind in kinds:
                kinds[kind].add(who)
                families[kind][who] = family
    out.checks, out.reviews = frozenset(kinds['check']), frozenset(kinds['review'])
    out.families = families
    return out


def missing_approvals(labels, approved, cfg, every=False, waived=False):
    """Step 8: what the risk table still needs; empty means every label's rule is met. A plain build needs the building
    side's approved check; a spec the planning side's review; a risky build a check, a review and two approving
    accounts (or, with one reviewer account, its check and review from different model families). A review with no
    marker counts only as an owner's approval."""
    acc = cfg['accounts']
    two = cfg.get('accounts_pool') == 'two'  # the reviewing account lands too: its reviews count as a reviewer's
    barred = owner_barred(cfg)  # one rule: the owner's own sign-in that lands work, in practice, is not an agent here
    agents = {(acc.get(k) or '').strip().lower() for k in ('builder',) + (() if two else ('merger',))} - {''}
    agents = {a for a in agents if a == (acc.get('builder') or '').strip().lower() or a in barred}
    reviewers = {(acc.get(k) or '').lower() for k in ('reviewer', 'reviewer2')} - {''}
    # an agent's account is never the owner, whatever the config lists: the second line after the config check
    owners = {o.lower() for o in list(cfg['owners']) + list(cfg.get('approval_accounts') or [])} - barred
    who = reviewers | owners
    kinds = isinstance(approved, Approvals)
    both = {a.lower() for a in approved} - agents
    revs = {a.lower() for a in (approved.reviews if kinds else approved)} & who - agents
    checks = {a.lower() for a in approved.checks} & who - agents if kinds else set()
    o = both & owners
    revs |= o  # an owner's approval is a person's look at the change, whatever its body says
    r = (revs | checks) & reviewers  # reviewer accounts' marked approvals only
    out = []
    if every and not o:  # owner_approval every: an owner's approval of this exact version, on every build
        out.append('approval: %s' % flow.NEEDS_OWNER)
    for lb in sorted(labels):
        rule = cfg['risk_policy'].get(lb, cfg['risk_policy']['security'])
        if rule == 'reviewer' and lb == 'spec' and not (revs or o):
            out.append('%s: %s' % (lb, flow.NEEDS_ONE))
        elif rule == 'reviewer' and lb in ('plan', 'lessons') and not (checks or waived):  # the owner is asked apart
            out.append('%s: %s' % (lb, flow.NEEDS_ONE))
        elif rule == 'reviewer' and lb != 'spec' and not (checks or o):
            out.append('%s: %s' % (lb, flow.NEEDS_ONE))
        elif rule == 'two' and not (
            two_met(cfg, r | o, revs, checks, approved.families if kinds else {}) and (checks or o or lb == 'spec')
        ):
            out.append('%s: %s' % (lb, flow.NEEDS_TWO))
            seen = approved_families(cfg, approved.families if kinds else {})
            fams = sorted(seen['check'] | seen['review'])  # said once, in words: what was seen
            say = "approvals from the %s family only: a second family's approval is needed" % '/'.join(fams)
            note = say if fams else 'a review with no family recorded does not count toward two families'
            if note not in out and not cfg['accounts'].get('reviewer2'):  # the family path is the one-account way
                out.append('families: ' + note)
        elif rule == 'owner' and not o:
            out.append('%s: %s' % (lb, flow.NEEDS_OWNER))
    return out


def two_met(cfg, both, revs, checks, families):
    """The 'two' rule: two distinct approving accounts, one of them a review; or, with one reviewer account, its
    approved check and its approved review each carrying a launched family, and the two different. Only a configured
    reviewer account's latest approving review of the kind counts, and a marker with no family is family unknown."""
    if len(both) >= 2 and revs:
        return True
    if cfg['accounts'].get('reviewer2') or not (checks and revs):
        return False
    fams = approved_families(cfg, families)
    return any(a != b for a in fams['check'] for b in fams['review'])


def approved_families(cfg, families):
    """{kind: families} of the approving latest reviews written by a configured reviewer account, a family the
    settings' models name (any other word is family unknown)."""
    mine = {(cfg['accounts'].get(k) or '').lower() for k in ('reviewer', 'reviewer2')} - {''}
    named = {str(v.get('family') or '').lower() for v in cfg['models'].values() if isinstance(v, dict)} - {''}
    return {k: {f for a, f in families.get(k, {}).items() if a in mine and f in named} for k in ('check', 'review')}


# --- compose and grade


def tree_text(tree, rel, **kw):
    """A file of a tree as text. A link that stays inside the tree (the making of the tree refused any that leaves it,
    and a command's is refused after it runs) is read where it points; a link that leads out is refused."""
    return tree_read(tree, os.path.relpath(os.path.realpath(os.path.join(tree, rel)), os.path.realpath(tree)), **kw)


MAIN_LINK = (
    "this project's main holds a link that leaves the project: %s: the factory does not work a project with such a "
    'link: replace it with a copy or remove it'
)
DIRTY = set()  # listings of site-packages that changed before a judge ran (practice mode)
MADE = {}  # a work tree -> (the commit the merge made, the root): what no command of the change may move


def tracked(root, ref):
    """How many files `ref` holds (what a copy of it is counted against): 0 when git cannot say."""
    got = git(root, 'ls-tree', '-r', '--name-only', ref, check=False).stdout
    return got.count('\n')


def room_to_grade(root, where, copies, what, ref):
    """Asks the disk for `copies` of the commit `ref` before any is made. A full disk is nobody's change's fault: it is
    not run (pending, graded again by itself when room returns), never a red failure on the change."""
    need, free, _ = copyroom.numbers(root, where, copies, what, ref)
    if need > free:
        raise gateprofile.NotRun(copyroom.SHORT % (need, free, need - free))


@contextmanager
def composed(root, main_sha, head):
    """Step 5: a clean worktree at main's tip with the head merged in. A conflict refuses. The commit the merge made is
    recorded before any command runs (`MADE`): `run_cmd` refuses the job when a command moved it, or changed what steers
    git, and what lands is that commit's tree."""
    room_to_grade(root, tempfile.gettempdir(), 1, 'the grade of a change', main_sha)
    tmp = Path(tempfile.mkdtemp(prefix='factory-grade-'))
    path = tmp / 'w'
    with ticking('copying the project to grade {change}', path, tracked(root, main_sha) if HERE['say'] else 0):
        git(root, 'worktree', 'add', '-q', '--detach', str(path), main_sha)
    try:
        if why := links_out(path):  # main's own, before the change is merged in: said as main's, not as the change's
            raise Refusal(MAIN_LINK % (re.search(r'folder: (.*?): that', why) or [0, why])[1])
        # no start while an earlier job's change to git's own settings is not undone or accepted (nobody's attempt used)
        with git_watch(root):
            who = ['-c', 'core.hooksPath=/dev/null', '-c', 'user.name=factory merge job']
            who += ['-c', 'user.email=factory@users.noreply.github.com']
            r = git(path, *who, 'merge', '-q', '--no-ff', '--no-edit', head, check=False)
            if r.returncode != 0:
                raise Refusal('conflict with main %s: %s' % (main_sha[:12], CONFLICT_FIX))
            MADE[str(path)] = git(path, 'rev-parse', 'HEAD').stdout.strip(), root
            if why := links_out(path):  # judged where each link PHYSICALLY resolves, before any command or read
                raise Refusal(why)
            from . import plan  # the plan imports the queue: so it waits until it is used

            names = lambda ref: git(path, 'ls-tree', '-r', '--name-only', '-z', ref).stdout.split('\0')  # noqa: E731
            if clash := sorted(set(plan.folded(names('HEAD'))) - set(plan.folded(names(main_sha)))):
                raise Refusal(
                    '%s and %s differ only by case or accent form, so a Mac may keep one: rename one' % clash[0]
                )
            yield path
    finally:
        MADE.pop(str(path), None)
        git(root, 'worktree', 'remove', '--force', str(path), check=False)
        git(root, 'worktree', 'prune', check=False)
        shutil.rmtree(str(tmp), ignore_errors=True)


@contextmanager
def graded_tree(root, main_sha, head, cfg):
    """The checkout every grade is made in: main's tip with `head` merged in (`composed`), and the project's test
    servers up around whatever is graded in it (`gateprofile.serving`). The first look, the second look, the runner's
    gate, the test of main, the full run and the hidden checks all grade in this one place, so none can run without
    them."""
    with composed(root, main_sha, head) as work, gateprofile.serving(cfg, root, main_sha):
        yield work


WRAPPER_ENV = 'FACTORY_GRADE_WRAPPER'
WRAPPER_FRESH = 30  # an answer is believed this many seconds: a loop that passes every minute asks again in every pass
WRAPPER_ASKED = {}  # (wrapper text, bytes of its files) -> (when it was asked, the refusal: '' when it is narrow)


def wrapper_from_env(environ=None):
    """The operator's container argv prefix for local grading, as a JSON list in FACTORY_GRADE_WRAPPER: only from
    the environment of whoever starts the job, never from a config file on main, in a checkout or in a PR."""
    raw = (os.environ if environ is None else environ).get(WRAPPER_ENV, '').strip()
    if not raw:
        return []
    try:
        wrap = json.loads(raw)
    except ValueError:
        wrap = None
    if not isinstance(wrap, list) or not wrap or not all(isinstance(a, str) and a for a in wrap):
        raise FactoryError('%s must be a JSON list of non-empty strings (a container argv prefix)' % WRAPPER_ENV)
    return wrap


def wrapper_missing(cfg):
    """Why a change's code may not run here, in plain words: a real project has no container wrapper (a practice
    project grades as you do). '' when it may. The one rule, read by the machine, the runner's gate, the page and
    doctor."""
    own = sandbox.on_this_computer(cfg) and cfg.get('checks_on') != 'machine'  # the checks run where the agents do
    if not cfg.get('_wrapper') and cfg.get('mode') == 'real' and not own:
        return say(
            'This project is marked as real work, but no container wrapper is set for the tests of a change (%s)'
            % WRAPPER_ENV,
            "A change's code would run as the user that holds the token, so no change is tested and nothing lands",
            'Set it on the computer that runs the machine and the runner (docs/SETTINGS.md), or mark it practice',
        )
    return wrapper_refusal(cfg)  # a wrapper that is set must also be narrow: what it mounts, who it runs as


def wrapper_own(root, point, fs, folders, wrapper):
    """True when a mount is the container tool's own or the probe's own work or home: the root of the container; a
    runtime file system at a place the tool itself fills (/dev, /dev/pts, /dev/shm, /dev/mqueue, under /proc and /sys);
    one of the runtime's three files, when its source has the same name and is not in the project, the home or the kit;
    a tmpfs the operator's own wrapper names; or the probe's own folder. Anything else mounts the computer's."""
    if os.path.basename(root.rstrip('/')) in folders:
        return True
    if point in probe.OWN_FILES:
        if os.path.basename(root) != os.path.basename(point) or root.startswith((os.getcwd(), probe.KIT)):
            return False
        # under the home folder only where a rootless runtime keeps a container's own files (its id is a long hex name)
        return not root.startswith(os.path.expanduser('~')) or bool(probe.RUNTIME_STORE.search(root))
    if fs not in probe.RUNTIME_FS or fs == 'devtmpfs':  # the computer's own /dev is not the tool's
        return False
    if point in probe.OWN_POINTS or point.startswith(probe.OWN_FOLDERS):
        return point != '/' or root == '/'
    return fs == 'tmpfs' and point in probe.tmpfs_named(wrapper)


def wrapper_wider(got, folders, wrapper=()):
    """[sentence] for each way the container is wider than the work it is for. `folders` are the unique names of the
    temporary folders the probe gave as {work} and {home}: a mount whose source ends in one of them is allowed."""
    out = []
    for root, point, fs in got['mounts']:
        if not wrapper_own(root, point, fs, folders, wrapper):
            where = root if root != '/' else point
            out.append(
                'it mounts %s from your computer (as %s), which holds more than the work folder' % (where, point)
            )
    if got['Uid'] == '0':
        out.append('it runs as root, so a change can leave files in the work folder that the kit cannot clean')
    if got['CapEff'].strip('0'):
        out.append('it holds capabilities a test does not need')
    if got.get('Seccomp') == '0' or got.get('attr') == 'unconfined':
        out.append("it switches off the confinement the container tool gives (seccomp or apparmor set to 'unconfined')")
    return out


def wrapper_probe(wrapper):
    """'' when the container the wrapper makes holds only the work (and the home made for the run); else the owner's
    words for each way it holds more. Runs one small program through it (not kept: the core keeps the answer)."""
    token, work = secrets.token_hex(12), tempfile.mkdtemp(prefix='probe-work-')
    home = tempfile.mkdtemp(prefix='probe-home-') if any('{home}' in a for a in wrapper) else ''
    try:
        argv = [a.replace('{work}', work).replace('{home}', home) for a in wrapper]
        r = run(
            argv + shell_argv(probe.PROGRAM % token, inside=bool(argv)),
            cwd=work,
            env=clean_env([]),
            timeout=probe.SECONDS,
        )
        left = [] if os.path.islink(work) else os.listdir(work)
        if r.returncode in (124, 125, 126, 127) or (r.returncode and not r.stdout):
            return say(
                'The container wrapper for the tests of a change does not start (it ended with %d)' % r.returncode,
                'Nothing could be graded behind it',
                'Run the wrapper by hand with a short command, fix it, then run again',
            )
        got = probe.facts(r.stdout)
        problem = (
            'it did not run the probe'
            if 'nonce %s' % token not in r.stdout.splitlines()
            else ''
            if got['mounts'] and 'Uid' in got and 'CapEff' in got
            else 'its mounts or its user could not be read'
        )
        if problem:
            return say(
                'The container wrapper for the tests of a change could not be checked: %s' % problem,
                'The kit cannot tell what a graded command could reach, so nothing is graded',
                'Make the wrapper run its command and print what it prints, then run again',
            )
        found = wrapper_wider(got, {os.path.basename(work), os.path.basename(home)} - {''}, wrapper)
        if left:
            found.append('the probe left %s in the work folder' % ', '.join(sorted(left)[:3]))
        return probe.words(found) if found else ''
    finally:
        for d in (work, home):
            if d and not os.path.islink(d):
                shutil.rmtree(d, ignore_errors=True)


def wrapper_refusal(cfg):
    """'' when the wrapper the job set gives a graded command only its work (or none is set); else the owner's words.
    Asked again when the wrapper's text or the bytes of a file it names change, and when the answer is old."""
    wrapper, now = cfg.get('_wrapper') or [], time.monotonic()
    if wrapper and not now - WRAPPER_ASKED.get(probe.key(wrapper), (-1e9,))[0] < WRAPPER_FRESH:
        WRAPPER_ASKED[probe.key(wrapper)] = (now, wrapper_probe(wrapper))
    return WRAPPER_ASKED[probe.key(wrapper)][1] if wrapper else ''


def wrapper_prefix(work, cfg):
    """The operator's container argv prefix with `{work}` and `{home}` filled in: what every graded command runs behind
    ([] when the job set none)."""
    return [a.replace('{work}', str(work)).replace('{home}', cfg.get('_home', '')) for a in cfg.get('_wrapper') or []]


def wrapped(cmd, work, cfg, shell=True):
    """The argv for one graded command: inside the operator's container (`{work}` replaced by the composed tree)
    when the job set one. Run by `sh -c`, or with no shell at all (the words of the command, run directly)."""
    if why := wrapper_refusal(cfg):  # no command goes behind a wrapper wider than the work, whoever asks
        raise FactoryError(why)
    prefix = wrapper_prefix(work, cfg)
    return prefix + (
        shell_argv(cmd, inside=bool(prefix)) if shell else cmd if isinstance(cmd, list) else command_words(cmd)
    )


def graded_env(cfg, env=None):
    """The environment of every graded command, a second run as the first: `env` (a judge's own) or the allowlist and
    the names in `gate_env`, and the run's own home folder."""
    env = dict(env) if env else clean_env(gateprofile.env_names(cfg))
    return dict(env, HOME=cfg['_home']) if cfg.get('_home') else env


def run_cmd(cmd, work, cfg, log, shell=True, env=None):
    """One graded command: allowlisted environment, time limit (exit 124 on timeout). A judging command (`accept`) is
    run with `shell=False`, so no shell word in it means anything."""
    log.append('$ ' + shell_argv(cmd)[2])  # a command written as a list is shown as the one line it runs as
    gone = []  # a `gate_env` name whose value looks like a secret on this machine is not passed, and the log says so
    gateprofile.env_names(cfg, gone)
    log.extend('gate_env: %s is not passed: its value looks like a secret' % n for n in gone)
    try:
        argv = wrapped(cmd, work, cfg, shell)
    except FactoryError as e:  # quotes that never close: it cannot run, and the log says why
        log.append(str(e))
        return 126
    with ticking('running the checks of {change}'):
        r = run(argv, cwd=str(work), env=graded_env(cfg, env), timeout=gateprofile.timeout_minutes(cfg) * 60)
    log.extend(strip_codes(r.stdout + r.stderr).rstrip().splitlines())
    log.append('exit %d%s' % (r.returncode, ' (timed out)' if r.returncode == 124 else ''))
    made, root = MADE.get(str(work), ('', ''))
    if made and (why := job_guard(work, made, root)):  # after every command of the change, before any read
        raise Refusal(why)
    return r.returncode


def rerun_problem(got, files, suite=False):
    """Why the facts of the kit's own run of `files` (rerun.decide.facts) do not show them passed, or ''."""
    cases, codes = got['cases'], got['code']
    if got['changed']:
        return 'the change edits %s, which the runner loads by itself: a person decides' % ', '.join(got['changed'])
    if not cases:
        if suite and codes == 5:  # a suite with no test in it (the acceptance tests are left out): nothing to run
            return ''
        return 'it wrote no report: it ended early, or ran nothing'
    dotted = [f[:-3].replace('/', '.') for f in files if f.endswith('.py')]
    if lacking := [d for d in dotted if not any(k.startswith(d) for k in cases)]:
        return 'it ran no case of %s' % ', '.join(lacking)
    if bad := sorted(k for k, v in cases.items() if v != 'passed'):
        return 'it did not pass %s' % ', '.join(bad[:3])
    return (
        ''
        if codes == 0
        else 'its exit status (%d) disagrees with its own report, which shows every case passed' % codes
    )


def rerun_check(cfg, work, main_sha, files, kind, log, omit=(), suite=False):
    """The `rerun` setting: the kit's own second run of `files` in a fresh copy, read from a report file. '' when it
    agrees with the first run (or is off, or the runner has no report); else the refusal. In `report` mode a refusal is
    only written to the log."""
    mode = cfg.get('rerun', 'report')
    if mode == 'off':
        return ''
    if not kind:
        log.append('rerun: not run, this runner has no report')
        return ''
    got = rerun_decide.facts(
        run_cmd,
        cfg,
        work,
        main_sha,
        files,
        kind,
        log,
        Path(work) if cfg.get('_wrapper') else Path(work).parent,
        cfg.get('rerun_plugins') or (),
        omit,
    )
    if not (why := rerun_problem(got, files, suite)):
        return ''
    if mode == 'report':
        log.append('rerun: would have refused: ' + why)
        return ''
    return "the kit's own second run: " + why


def rerun_suite(cfg, work, main_sha, log, took, omit):
    """The project's own suite, run a second time (`rerun: all`), without the acceptance tests the first run left out.
    Not run when the first run took longer than `rerun_max_seconds`, and said."""
    kind = gateprofile.chosen(cfg).get('rerun')
    if took > cfg.get('rerun_max_seconds', 600):
        log.append('rerun: the suite is not run a second time: the first run took %d seconds' % took)
        return ''
    where = ['tests'] if kind == 'unittest' else ['.']
    if kind == 'unittest' and not (Path(work) / 'tests').is_dir():
        log.append('rerun: not run, there is no tests folder to find the suite in')
        return ''
    return rerun_check(cfg, work, main_sha, where, kind, log, omit, True)


def judge_tars(work, main_sha, spec):
    """{'main': tar, 'spec': tar}: main's files, and the head's when `spec`, taken now from the root's own git folder
    (named, not asked of the tree) as tars beside the tree: a command of the change that runs later cannot alter what
    the judge unpacks. Called before any command of the project runs in the tree."""
    git_dir = git(work, 'rev-parse', '--path-format=absolute', '--git-common-dir').stdout.strip()
    out = {}
    room_to_grade(work, Path(work).parent, 2 if spec else 1, "the judge's copies of the files", main_sha)
    for name, sha in (('main', main_sha), ('spec', git(work, 'rev-parse', 'HEAD').stdout.strip()))[: 2 if spec else 1]:
        out[name] = str(Path(work).parent / (name + '.tar'))
        done = run(
            ['git', '--git-dir', git_dir, 'archive', '--format=tar', '-o', out[name], sha],
            env=dict(os.environ, GIT_NO_REPLACE_OBJECTS='1'),
        )
        if done.returncode:  # a tar that is not whole is not what the judge may unpack: not run, said as it is
            raise gateprofile.NotRun(
                ("the judge's copy of %s could not be made: %s" % (name, done.stderr.strip()))[:200]
            )
    return out


def canary_run(f, work, c, cfg, log):
    """For a tool that runs the code it judges in its own process (the profile has a `canary`): the acceptance test `f`
    and a failing test of the kit's own, under a name made now (it is in no file the change holds), written beside `f`
    and run with it in ONE run, then removed. 'passed' only when the tool's own report names the kit's test failed and
    `f` passed and the runner ended with the status its profile names for a run with one failing test (`exit`, when
    the profile names one: a runner killed, or ended by the product with another status, did not judge); 'failed' when
    it names both failed; else 'did not judge' (a run that swallows a failure, or reports neither)."""
    profile = gateprofile.reader(c, f)
    canary, folder = profile['canary'], posixpath.dirname(f)
    package, _, _ = gateprofile.class_of(profile, f).rpartition('.')
    name = ''.join(chr(65 + b % 26) for b in os.urandom(10))  # no fixed prefix
    cpath = posixpath.join(folder, name + '.' + f[len(folder) + 1 :].split('.', 1)[1])
    ccls = (package + '.' if package else '') + name
    text = canary['test'].get(posixpath.splitext(f)[1])
    if text is None:
        return 'did not judge'
    by_path = canary['subject'] == 'path'
    with tempfile.TemporaryDirectory(dir=str(Path(work).resolve()), prefix='.judge-') as tmp:
        init = os.path.relpath(Path(tmp) / 'init', work)
        textio.write_text((Path(tmp) / 'init'), canary.get('init', ''))
        a = 1 + os.urandom(1)[0] % 40  # a body that is not one fixed line: `{a}` is what it asserts against `{b}`
        tree_write(
            work,
            cpath,
            text.replace('{name}', name)
            .replace('{package}', package)
            .replace('{a}', str(a))
            .replace('{b}', str(a + 1)),
        )
        cmd = canary['cmd'].replace('{canary_path}', shlex.quote(cpath)).replace('{canary_class}', ccls)
        start = len(log) + 1
        try:
            ended = run_cmd(
                gateprofile.test_command(dict(c, acceptance_test_cmd=cmd.replace('{init}', shlex.quote(init))), f),
                work,
                cfg,
                log,
            )
        finally:
            os.unlink(tree_path(work, cpath))  # (a folder swapped for a link by the run is not followed)

    def says(key, who):  # the tool's own report names `who` as passed or failed
        rx = canary[key].replace('{subject}', re.escape(who)).replace('{simple}', re.escape(who.rsplit('.', 1)[-1]))
        return any(re.search(rx, x) for x in log[start:])

    mine = f if by_path else gateprofile.class_of(profile, f)
    if ended != canary.get('exit', ended):  # the runner ended by itself as a run with a failing test ends: not killed
        return 'did not judge'
    if says('failed', cpath if by_path else ccls):
        return 'failed' if says('failed', mine) else 'passed' if says('passed', mine) else 'did not judge'
    return 'did not judge'


def site_listing(cfg):
    """The judge's interpreter's site-packages by entry (name, size; a `.pth` by its text too): taken after the set-up,
    compared before the judge in practice mode. A detection: the same account can write it."""
    env = clean_env(gateprofile.env_names(cfg))
    py = shutil.which('python3', path=env.get('PATH')) or 'python3'
    site = run([py, '-I', '-c', 'import sysconfig;print(sysconfig.get_paths()["purelib"])'], env=env).stdout.strip()
    here = [Path(site, n) for n in sorted(os.listdir(site))] if os.path.isdir(site) else []
    return [
        (f.name, f.stat().st_size, f.name.endswith('.pth') and f.read_text(errors='replace', encoding='utf-8'))
        for f in here
    ]


def judge_run(f, work, c, cfg, log, spec=False):
    """The exit of the run of acceptance test `f`. With a `judge_cmd` the runner runs the test from a copy of main's
    files (at the spec stage, the spec's own tree), unpacked from git's objects into a folder made after the change's
    commands ended: as an interpreter that reads no environment variable and no working folder, with main's settings
    file named to it, an environment built here and no plug-in found by itself, so no file of the change is on its path
    or named to it; the tree is only where the product is, which the test starts by its relative path, in a process of
    its own. What the account the checks run as can write stays open: the interpreter's folders (a container wrapper
    that gives each command a fresh image closes that; doctor says when none does) and the judge's own folder. Behind a
    wrapper the folder is inside the mounted tree, the paths are relative to it and the interpreter is the image's. A
    profile without a `judge_cmd` runs its command in the tree."""
    if not c.get('judge_cmd') or not f.endswith(tuple(gateprofile.chosen(c).get('suffixes', ()))):
        return run_cmd(gateprofile.test_command(c, f), work, cfg, log)
    # what the judge's runner reads from its environment goes in the command itself (`env NAME=value ...`): a container
    # started by a wrapper does not get the variables of the process that started the container
    pairs = dict(
        c.get('judge_env', {}), **({'PYTEST_PLUGINS': ','.join(cfg['judge_plugins'])} if cfg['judge_plugins'] else {})
    )
    env = clean_env(gateprofile.env_names(cfg))
    boxed, here = bool(cfg.get('_wrapper')), str(Path(work).resolve())
    if cfg.get('_site') is not None and (now := site_listing(cfg)) != cfg['_site']:  # (practice mode only)
        DIRTY.add(repr(now))  # a grade that starts from this listing (a retry) is refused too
        log.append("$ the judge: its interpreter's site-packages changed since the set-up")
        return 126  # a detection: the account can write it, and a command's code can have
    py = (
        'python3' if boxed else shutil.which('python3', path=env.get('PATH')) or '/nonexistent'
    )  # a venv's stays its own
    paths = [] if boxed else run([py, '-I', '-c', 'import sys;print(*sys.path,sep="\\n")'], env=env).stdout.split('\n')
    if not boxed and any(x and os.path.realpath(x).startswith(here) for x in paths + [py]):
        log.append('$ the judge: its interpreter reads the tree (an install of the change, or a path inside it)')
        return 126  # an interpreter that loads the change by itself judges nothing
    with tempfile.TemporaryDirectory(dir=here if boxed else str(Path(work).parent), prefix='.judge-') as tmp:
        snap = Path(tmp) / 'main'
        shutil.unpack_archive(
            cfg['_tars']['spec' if spec else 'main'], str(snap), 'tar'
        )  # taken before any command ran
        ini = next((snap / n for n in c.get('judge_settings', []) if (snap / n).is_file()), Path(tmp) / 'empty.ini')
        ini.touch()
        at = (lambda x: os.path.relpath(x, here)) if boxed else str  # noqa: E731  (relative to the mounted tree, or whole)
        cmd = gateprofile.fill(c['judge_cmd'], python=py, test=at(snap / f), judge_dir=at(snap), settings=at(ini))
        return run_cmd(
            ' '.join(['env'] + [shlex.quote('%s=%s' % kv) for kv in pairs.items()] + [cmd]), work, cfg, log, env=env
        )


CANNOT_RUN = (125, 126, 127)  # a container that did not start, the shell's "not executable", "command not found"


def cannot_run(code):
    """True when an exit says the command never ran to a verdict: it did not start, or a signal stopped it."""
    return code in CANNOT_RUN or code < 0 or code > 128


NOT_RUN = (
    'did not run, so it proves nothing: it must run and fail. Output: %s'  # what a runner's own line says of a run
)


def manifest_path(tid):
    return '%s/%s/task.json' % (tasks.TASKS_DIR, tid)


def restored_manifests(root, main_sha, head, files, manifests, landed):
    """{id: manifest} for each landed task whose manifest is gone from main and that this head brings back exactly
    as main last had it. Only that byte-identical restore is allowed outside the task's paths."""
    out = {}
    for tid in landed:
        path = manifest_path(tid)
        if tid in manifests or tid.endswith(SUFFIXES) or path not in files:
            continue
        # main's own history only: a side branch may have weakened the manifest before deleting it
        gone = git(
            root, 'log', '-1', '--first-parent', '--diff-filter=D', '--format=%H', main_sha, '--', path
        ).stdout.strip()
        before = tasks.show(root, gone + '^1', path) if gone else None
        if before is None or tasks.show(root, head, path) != before:
            continue
        try:
            m = json.loads(before)
        except ValueError:
            continue
        if not tasks.manifest_problems(m, tid):
            out[tid] = dict({'parent': '', 'risk': [], 'depends': []}, **m)
    return out


def without_acceptance(work, cfg):
    """Remove every acceptance test file from a scratch worktree before `test_cmd` runs: those run through each task's
    `accept`, and an open task's tests fail on purpose until its build lands. Returns the removed paths."""
    files = git(work, 'ls-files', '-z').stdout.split('\0')
    gone = [f for f in files if f and matches(f, cfg['acceptance_tests'])]
    for f in gone:
        os.unlink(tree_path(work, f))  # a folder on the way that a command made a link is not followed
    return gone


# calls that load or read a file: a string inside one of them names code the test would run or look into
READERS = {'import_module', '__import__', 'run_module', 'run_path', 'spec_from_file_location', 'exec', 'compile'}
READERS |= {'open', 'read_text', 'read_bytes', 'find_spec'}


# the readers that run what they are given: their first argument must be written out, not built at run time
LOADERS = {'import_module', '__import__', 'run_module', 'run_path', 'spec_from_file_location', 'exec', 'compile'}


def plain_name(call):
    """True when the first argument of a load is a string written out in the test."""
    first = call.args[0] if call.args else next((k.value for k in call.keywords), None)
    return first is None or (isinstance(first, ast.Constant) and isinstance(first.value, str))


def base_dirs(paths):
    """Every folder a source root could be, from the top level down to where each path glob starts: `src/pkg/**`
    gives the top level, `src/` and `src/pkg/`."""
    out = {''}
    for g in paths:
        parts = re.split(r'[*?]', g, maxsplit=1)[0].split('/')[:-1]
        out |= {'/'.join(parts[:i]) + '/' for i in range(1, len(parts) + 1)}
    return out


ACCEPTANCE = (
    'tests/acceptance/**',
)  # where the acceptance tests and their helpers live, when `acceptance_paths` is not set


def is_task_file(path, paths, helpers=ACCEPTANCE):
    """True when `path` is a file the task's paths cover and its build may write. A helper that lives under the
    acceptance folder (`helpers`: the project's `acceptance_paths`) is never the code the task builds, whatever the
    paths say: the build may not change it."""
    return matches(path, paths) and not matches(path, helpers)


def names_task_code(text, paths, root, helpers=ACCEPTANCE):
    """True when a string from a test is a module name or a path of a file under the task's paths, whichever folder its
    imports are rooted at. A dotted name must name an existing file; an unwritten module fails to import and the
    must-run check refuses the test; a path with its folder counts even if the file is not written yet."""
    rel = text.strip().replace('\\', '/')
    rel = rel[2:] if rel.startswith('./') else rel
    if rel.endswith('.py') and '/' in rel and is_task_file(rel, paths, helpers):
        return True  # a file named by its folder is the task's code, written yet or not
    if rel.endswith('.py'):
        files = [rel]
    else:
        base = rel.replace('.', '/')
        files = [base + '.py', base + '/__init__.py']
    if any(
        is_task_file(d + f, paths, helpers) and (Path(root) / d / f).is_file() for f in files for d in base_dirs(paths)
    ):
        return True
    # a module the task's paths could create counts by its name, written yet or not (an import wrapped so that a missing
    # module raises nothing is still the task's code), unless it is the standard library's, a dependency the project
    # declares, or a helper of the project under the acceptance tests
    if not rel.endswith('.py') and rel and all(part.isidentifier() for part in rel.split('.')):
        base = rel.replace('.', '/')  # an acceptance helper (a file or folder the build may not change) is no task code
        if matches(base + '/_', helpers) and ((Path(root) / base).is_dir() or (Path(root) / (base + '.py')).is_file()):
            return False
        if any(is_task_file(d + f, paths, helpers) for f in files for d in base_dirs(paths)):
            top = rel.split('.')[0]
            return top not in STDLIB and top.lower() not in declared_dependencies(root)
    return False


def declared_dependencies(root):
    """The third-party names a project declares, from its own requirements files and pyproject.toml, as module names
    (lower case, `-` as `_`). A verdict reads the project, never what happens to be installed where it runs."""
    names = set()
    for path in sorted(Path(root).glob('requirements*.txt')):
        try:
            lines = tree_text(root, path.name, errors='replace').splitlines()
        except OSError:
            continue
        for ln in lines:
            m = re.match(r'\s*([A-Za-z0-9][A-Za-z0-9._-]*)', ln.split('#')[0])
            if m and not ln.lstrip().startswith('-'):
                names.add(m.group(1))
    try:
        toml = tree_text(root, 'pyproject.toml', errors='replace')
    except OSError:
        toml = ''
    for block in re.findall(r'(?ms)^\s*(?:dependencies|requires)\s*=\s*\[(.*?)\]', toml):
        names |= set(re.findall(r'["\']([A-Za-z0-9][A-Za-z0-9._-]*)', block))
    return {n.lower().replace('-', '_').replace('.', '_') for n in names}


def called_name(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ''


def judged_code_lines(source, paths, root, helpers=ACCEPTANCE):
    """The line numbers where a Python test imports or reads code under `paths`."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []  # it does not run, and the must-run check says so
    found, moved = set(), set()  # moved: a path put on the import path, named only when no import of task code is
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.ImportFrom) and any(a.name == '*' for a in node.names):
            moved.add(node.lineno)  # what a star import takes in (a package's `__all__` names modules) is not read here
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names = [node.module or ''] + ['%s.%s' % (node.module, a.name) for a in node.names]
        elif isinstance(node, ast.Call) and ast.unparse(node.func) in ('sys.path.insert', 'sys.path.append'):
            moved.add(node.lineno)  # what a path put on the import path at run time holds is not the map's to follow
        elif isinstance(node, ast.Call) and called_name(node) in READERS:
            names = [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            if called_name(node) in LOADERS and not plain_name(node):
                found.add(node.lineno)  # a name put together at run time cannot be checked, so it is refused
        if any(n and names_task_code(n, paths, root, helpers) for n in names):
            found.add(node.lineno)
    return sorted(found or moved)


# the programs that run the file they are given, which is how a test drives a build from outside
EXECUTORS = {'sh', 'bash', 'python', 'python3', 'node', 'ruby', 'perl', 'php'}
# commands that take no file to read: whatever they are given, they judge nothing by the build's own words
NO_FILE = {'test', '[', 'echo', 'printf', 'true', 'false', 'exit', 'export', 'set', 'sleep', 'mkdir', 'touch'}
# an argument that does not name its file: a variable, a glob, `.` or `..`
VAGUE = re.compile(r'["\']?\$\{?\w+\}?["\']?(/\S*)?|[*?./\[\]-]+')


def vague(word, folder=False):
    """True when an argument does not name its file: a variable, a glob (any word glob for a folder, a path glob for a
    file: a pattern for `grep` is no path), `.`, `..` or, for a folder, a way up out of it."""
    glob = re.search(r'[*?\[]', word)
    return bool(VAGUE.fullmatch(word) or (glob and (folder or '/' in word)) or (folder and '..' in word))


def shell_hits(text, paths, helpers=ACCEPTANCE):
    """The lines of a shell test that read the build's code instead of running it. Code under `paths` may be run (as
    the command, or the script of an interpreter) and asked for (`test -f`); any other command that names it, or is
    given an argument that does not name its file (a variable, a glob, `.`), is refused: name the file."""
    frags = [re.split(r'[*?]', g, maxsplit=1)[0].lstrip('./') for g in paths]
    frags = [f for f in frags if f and not matches(f.rstrip('/') + '/_', helpers)]

    def names(w):
        return any((t.lstrip('./') + '/').startswith(f) for t in re.findall(r'[\w./-]+', w) for f in frags)

    found = set()
    for n, line in enumerate(text.splitlines(), 1):
        for cmd in re.split(r'[;&|`]|\$\(', line.split('#')[0]):
            try:
                c = shlex.split(cmd)  # the words the shell makes: 'sr''c', "s"rc and sr\\c are all src
            except ValueError:  # a quote this piece opens and a later piece closes (`$(` split it): the raw words
                c = cmd.split()
            while c and re.match(r'\w+=', c[0]):  # NAME=value is never a run: its value is read like an argument
                found |= {n} if names(c.pop(0).split('=', 1)[1]) else set()
            for i, w in enumerate(c):
                ran = i == 0 or (i == 1 and c[0] in EXECUTORS) or (c[0] in ('test', '[') and c[i - 1][:1] == '-')
                if names(w) and not ran:
                    found.add(n)
            if c and not names(c[0]) and not {c[0]} & (NO_FILE | EXECUTORS):
                folder = c[0] in ('cd', 'pushd')  # where the next command reads from: held to the rule of a file
                if any(vague(w, folder) for w in c[1:] if w[0] != '-'):
                    found.add(n)
    return sorted(found)


# a test that names a class that is not there does not compile, which is "did not run": the spec lands its stub
STUB_HINT = (
    ' (a test written against a class that does not exist yet needs the smallest stub of it: '
    'list it under "stubs" in task.json)'
)


def stubs_of(m):
    """The stubs a manifest (parsed) lists: the files, never a pattern."""
    got = m.get('stubs') if isinstance(m, dict) else None
    return [x for x in got if isinstance(x, str) and not re.search(r'[*?\[]', x)] if isinstance(got, list) else []


def stub_problems(work, main_sha, rules, cfg, paths, stubs):
    """'' when each stub the spec lists is the smallest stub (the profile says what that is) of code that is not on
    main yet, under the paths its task's build may change; else the first that is not. A test is no stub."""
    for s in stubs:
        f = Path(work) / s
        if not matches(s, paths):
            why = 'it is outside the paths of task %s: a stub starts the code its build writes' % rules['target']
        elif matches(s, cfg['acceptance_tests']):
            why = 'it is a test: a stub is code'
        elif git(work, 'cat-file', '-e', '%s:%s' % (main_sha, s), check=False).returncode == 0:
            why = 'it is on main already: a stub is for code that does not exist yet'
        elif not f.is_file():
            why = 'it is listed but not there'
        else:
            why = gateprofile.stub_problem(gateprofile.settings_of(cfg, s), s, tree_text(work, s, errors='replace'))
        if why:
            return 'stub %s: %s' % (s, why)
    return ''


def closure_problem(work, f, paths, cfg):
    """The reason a new Python acceptance test is refused because the files it imports, and the helpers beside it,
    reach the code its task's build writes through other files, or '' (and '' when no map can answer: the direct
    check of `judges_its_own_build` is all there is). Everything they import, followed by the map's edges, is read the
    way the test itself is: an import put together at run time, which no edge shows, is refused there too."""
    here = f.rsplit('/', 1)[0] + '/'
    starts = [
        x for x in git(work, 'ls-tree', '-r', '--name-only', 'HEAD', '--', here).stdout.split('\n') if x.endswith('.py')
    ]
    got = codemap.ask(work, git(work, 'rev-parse', 'HEAD').stdout.strip(), 'reach', starts or [f], 0, True)
    helpers = cfg.get('acceptance_paths') or ACCEPTANCE
    for x in (got or {}).get('files', ()):
        hit = judged_code_lines(git(work, 'show', 'HEAD:' + x, check=False).stdout, paths, work, helpers)
        if (hit or is_task_file(x, paths, helpers)) and x != f:
            return 'new acceptance test %s reaches code of its task by %s (line %d): drive it from outside' % (
                f,
                x,
                hit[0] if hit else 0,
            )
    return ''


def judges_its_own_build(work, rel, target, paths, cfg, stubs=(), held=()):
    """The reason a new acceptance test is refused for loading code its task's build writes, or ''. The profile that
    reads the file says how: Python as code, TypeScript and JavaScript by their import, require and file-read lines,
    JVM languages by the profile's own import form, a shell test by what its commands name (the code may be run or
    asked for, never read). A file no profile reads is refused: it is never read as if it were a shell script."""
    profile = gateprofile.reader(cfg, rel)
    if profile is None:
        return "new acceptance test %s: the factory has no test runner for %s files; add one in the project's pack" % (
            rel,
            Path(rel).suffix or 'such',
        )
    text = tree_text(work, rel, errors='replace')
    lines, helpers = text.splitlines(), cfg.get('acceptance_paths') or ACCEPTANCE
    named = {}  # the name each line of a JVM test loaded
    hits = {
        'python': lambda: judged_code_lines(text, paths, work, helpers),
        'typescript': lambda: gateprofile.ts_import_hits(text, rel, paths),
        'imports': lambda: gateprofile.jvm_hits(text, profile, list(paths) + list(held), stubs, named),
    }.get(profile['reads'], lambda: shell_hits(text, paths, helpers))()
    if not hits:
        return ''
    where = 'line %d: %s' % (hits[0], lines[hits[0] - 1].strip()[:120])
    hint = ''
    if profile.get('stub') and named:  # a class the test is written against is listed, with its file, as a stub
        hint = (
            '; to write the test against %s, list it under "stubs" in task.json, with the file of its stub'
            % (named[hits[0]])
        )
    return 'new acceptance test %s imports or reads code under the paths of task %s (%s): drive it from outside%s' % (
        rel,
        target,
        where,
        hint,
    )


def spec_added_tests(work, landed, rules, cfg):
    """The acceptance tests the task's landed spec commits added (the first spec, and a re-cut that narrowed it) that
    still exist, read from those commits on main. A task whose spec is not on main has none here."""
    shas = [landed[k] for k in ('%s.s' % rules['id'], '%s.r' % rules['id']) if landed.get(k)]
    now = set(git(work, 'ls-files', '-z').stdout.split('\0'))
    found = set()
    for sha in shas:
        r = git(work, 'diff-tree', '--no-commit-id', '--name-only', '--diff-filter=A', '-r', '-z', sha, check=False)
        found |= {f for f in r.stdout.split('\0') if f and f in now and matches(f, cfg['acceptance_tests'])}
    return sorted(found)


def main_tests(work, main_sha, rules, cfg):
    """The acceptance tests main holds under the task's own acceptance folder, however the spec landed (through the
    factory, by a person, or before the project was adopted): what main holds for a task is what judges it."""
    names = git(work, 'ls-tree', '-r', '--name-only', '-z', main_sha, check=False).stdout.split('\0')
    return [f for f in names if f and matches(f, cfg['acceptance_tests']) and '/%s/' % rules['id'] in '/' + f]


def own_folder_problem(rules, added):
    """A new acceptance test must sit under its task's own acceptance folder, so the build is judged by it and no
    other task's folder is touched."""
    for f in added:
        if '/%s/' % rules['target'] not in '/' + f:
            return (
                'new acceptance test %s is not under the folder of its task: put it under an "acceptance/%s/" folder'
                % (f, rules['target'])
            )
    return ''


def task_paths(work, rules):
    """The paths the build of this spec's task may change, from the manifest the spec lands."""
    try:
        m = json.loads(tree_text(work, manifest_path(rules['target'])))
        return [p for p in m['paths'] if isinstance(p, str)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def hidden_orphans(cfg, manifests, landed):
    """The folders of the hidden-checks folder whose name is no task on main (no manifest, nothing landed): a
    check that will never run is reported, not ignored."""
    base = cfg.get('hidden_checks_dir')
    try:
        names = sorted(p.name for p in Path(base).iterdir() if p.is_dir()) if base else []
    except OSError:
        return []
    return [n for n in names if n not in manifests and n not in landed]


# the machine's own folder is missing: nobody's change is to blame, so the grade is not run and no attempt is used
HIDDEN_MISSING = 'the hidden checks folder is missing or unreadable'


def hidden_failures(work, rules, cfg):
    """Run the task's hidden checks after the open ones pass: '' when all pass, else each failure's public line."""
    base = cfg.get('hidden_checks_dir')
    if not base or rules['kind'] not in ('behaviour', 'fix'):
        return ''
    folder = Path(base) / rules['target']
    if not Path(base).is_dir():
        raise gateprofile.NotRun(HIDDEN_MISSING)
    try:
        names = sorted(p.name for p in folder.iterdir() if p.is_file() and not p.name.endswith('.line'))
    except FileNotFoundError:
        return ''  # no hidden checks for this task
    except OSError:
        raise gateprofile.NotRun(HIDDEN_MISSING) from None
    failed = []
    for name in names:
        cmd = cfg['hidden_check_cmd'].replace('{path}', shlex.quote(str(folder / name)))
        code = run_cmd(cmd, work, cfg, [])  # as every graded command runs; its output is kept nowhere
        if cannot_run(code):
            return 'hidden check %s did not run (exit %d)' % (Path(name).stem, code)
        if code != 0:
            try:
                line = (
                    (folder / (name + '.line'))
                    .read_text(errors='replace', encoding='utf-8')
                    .strip()
                    .splitlines()[0][:200]
                )
            except (OSError, IndexError):
                line = 'no description'
            failed.append('%s (%s)' % (Path(name).stem, line))
    return 'hidden check failed: ' + '; '.join(failed) if failed else ''


def covers(old, new):
    """True when the path pattern `new` stays inside one of the `old` patterns (conservative: `src/a/**` is inside
    `src/**`, `**` is not)."""
    return any(
        new == o or o == '**' or (o.endswith('/**') and new.startswith(o[:-2])) or (not o.endswith('**') and new == o)
        for o in old
    )


def wider(new, old, why):
    """[] when every path pattern of `new` lies inside `old`, else the sentence for the first that does not."""
    wide = [p for p in (new if isinstance(new, list) else []) if isinstance(p, str) and not covers(old, p)]
    return ['%s: path %s widens the task beyond %s' % (why, wide[0], ', '.join(old))] if wide else []


def beyond_plan(root, main_sha, cfg, m):
    """[the sentence] when a manifest is wider than the plan task it serves (`wave_task`), else []. The owner approved
    that task's paths, so a spec, a re-cut or a build may not take more; the plan is changed to widen a task. A card
    nobody planned has no task to be held to."""
    old = (
        plan_task(root, main_sha, cfg, m['wave_task']).get('paths') if isinstance(m, dict) and m.get('wave_task') else 0
    )
    say = "the owner approved only the plan task's paths: change the plan to widen it"
    return wider(m.get('paths'), old, say) if old else []


def narrowing_problem(work, main_sha, rules, manifests):
    """Why a re-cut is not only a narrowing, or '': every path of the new manifest lies inside the old manifest's
    paths, and no risk label of the old manifest is dropped."""
    old = manifests.get(rules['target']) or {}
    try:
        new = json.loads(tree_text(work, manifest_path(rules['target'])))
    except (OSError, ValueError):
        return ''  # the manifest check reports it
    if wide := wider(new.get('paths', []), old.get('paths', []), 'a re-cut only narrows'):
        return wide[0]
    dropped = sorted(set(old.get('risk', [])) - set(new.get('risk', [])))
    if dropped:
        return 'a re-cut only narrows: the new manifest drops the risk label %s' % dropped[0]
    return ''


def acceptance_edits(work, main_sha, cfg, target, owners=None):
    """Why a re-cut may not change what it changes among the acceptance tests already on main, or ''. A landed test is
    never edited; it is retired by deleting it and naming its path under "retires" in the new manifest."""
    parts = git(work, 'diff', '--no-renames', '--name-status', '-z', main_sha, 'HEAD').stdout.split('\0')
    try:
        retires = json.loads(tree_text(work, manifest_path(target))).get('retires') or []
    except (OSError, ValueError, AttributeError):
        retires = []
    for status, path in zip(parts[0::2], parts[1::2]):
        if not matches(path, cfg['acceptance_tests']) or status == 'A':
            continue
        if status != 'D':
            return 'a landed acceptance test is never edited: %s' % path
        if owners is not None and not set(owners) & set(Path(path).parts[:-1]):
            return (
                "landed acceptance test %s belongs to another task: a re-cut retires only its own task's tests" % path
            )
        if path not in retires:
            return 'landed acceptance test %s is deleted but not named under "retires" in its manifest' % path
    return ''


def pointer_problems(work, main_sha, cfg):
    """A plan pull request may touch a planning document outside the plan paths only to add the one pointer line at
    its top (the page is where the status lives now). Returns what is wrong, or ''."""
    from . import plan

    names = git(work, 'diff', '--name-only', main_sha, 'HEAD').stdout.split()
    named = list(cfg.get('status_docs') or [])
    for name in names:
        if matches(name, list(cfg['plan_paths'])):
            continue
        old = git(work, 'show', '%s:%s' % (main_sha, name), check=False)
        text = tree_text(work, name) if (Path(work) / name).is_file() else None
        head, _, rest = (text or '').partition('\n\n')
        if (
            not matches(name, named)
            or old.returncode != 0
            or text is None
            or not head.startswith(plan.POINTER)
            or rest != old.stdout
        ):
            return '%s is outside the plan paths and is not just the one pointer line added at its top' % name
    return ''


def own_files_problem(work, main_sha, rules, cfg, log):
    """The grade of a plan (`plan check` on the composed tree: each problem with its file and line) or of a lessons
    change (the cap and the agreed form, `learn.lessons_problems`). '' when it is clean."""
    from . import learn, notes, plan

    if rules['kind'] == 'plan':
        stray = pointer_problems(work, main_sha, cfg)
        if stray:
            return 'plan change: ' + stray
        notes = []
        bad = plan.check_cfg(work, main_sha, cfg, notes, contract=True)  # the gate asks for the goal contract
        log.extend(NOTE + x for x in notes)
        return (
            'plan check: ' + '; '.join(bad[:5]) + (' (and %d more)' % (len(bad) - 5) if len(bad) > 5 else '')
            if bad
            else ''
        )
    changed = changed_files(work, main_sha, 'HEAD')
    touched = set(changed) & {learn.LESSONS_FILE, NOTES_FILE}
    if any(f.startswith(pack.ROOT) for f in changed):  # a pack change holds pack files only, and they read clean
        if touched:
            return 'a pack change holds only pack files: this one also touches %s' % ', '.join(sorted(touched))
        found = pack.problems(*pack.read(work, cfg, 'HEAD'))  # the form only: no command of a pack runs before approval
        return 'pack check: ' + '; '.join(found[:5]) if found else ''
    if len(touched) == 2:  # one file to a change, for the owner to judge each alone
        return 'a lessons change and a notes change are separate: this one touches both files'
    if touched == {NOTES_FILE}:
        bad = notes.file_problems(tree_text(work, NOTES_FILE), work, main_sha)
        return 'notes check: ' + '; '.join(bad[:5]) if bad else ''
    if not (Path(work) / learn.LESSONS_FILE).is_file():
        return 'lessons check: the lessons file is missing (%s)' % learn.LESSONS_FILE
    text = tree_text(work, learn.LESSONS_FILE)
    bad = learn.lessons_problems(text, cfg['lessons_max_lines'])
    return 'lessons check: ' + '; '.join(bad[:5]) if bad else ''


def pack_proof(work, main_sha, cfg):
    """The proof of the servers and profiles a pack change adds or changes, run after the owner's approval, at the
    landing step, where a gate's servers from main run: '' when every one holds, else the plain sentences of the
    first that does not."""
    new = {
        f: tree_text(work, f)
        for f in changed_files(work, main_sha, 'HEAD')
        if f.startswith(pack.ROOT) and (Path(work) / f).is_file()
    }
    found = pack.proofs(work, cfg, new)
    return 'pack proof: ' + '; '.join(found[:5]) if found else ''


def retired_paths(work, rules, manifests, cfg):
    """The acceptance tests some manifest retires that are gone from the tree (named on main or by this pull request's
    manifest); only an acceptance test counts."""
    out = {p for m in manifests.values() for p in (m.get('retires') or []) if isinstance(p, str)}
    mine = manifest_path(rules.get('target') or rules['id'])
    try:
        out |= {p for p in json.loads(tree_text(work, mine)).get('retires') or [] if isinstance(p, str)}
    except (OSError, ValueError, AttributeError):
        pass
    return {p for p in out if matches(p, cfg['acceptance_tests']) and not (Path(work) / p).exists()}


def runs_only(accept, retired):
    """True when the landed `accept` command names a retired case and nothing but the word that runs it (`sh
    tests/x.sh`): the retired case was all it ran."""
    try:
        words = shlex.split(accept)
    except ValueError:
        return False
    named = [w for w in words if w in retired]
    return bool(named) and len([w for w in words if w not in retired]) <= 1


def task_owners(work, rules):
    """The tasks whose acceptance tests this task may retire: itself and the task it changes (its `parent`)."""
    try:
        parent = json.loads(tree_text(work, manifest_path(rules['target']))).get('parent') or ''
    except (OSError, ValueError, AttributeError):
        parent = ''
    return [rules['target']] + ([parent] if isinstance(parent, str) and parent else [])


def retires_problem(work, main_sha, rules, cfg):
    """Why a manifest's `retires` list is refused, or ''. Each entry is the path of an acceptance test that is on main
    now: a word, or a path that never existed or is not an acceptance test, retires nothing."""
    try:
        listed = json.loads(tree_text(work, manifest_path(rules['target']))).get('retires') or []
    except (OSError, ValueError, AttributeError):
        return ''  # the manifest check reports it
    owners = task_owners(work, rules)
    for path in listed:
        if (
            isinstance(path, str)
            and matches(path, cfg['acceptance_tests'])
            and not set(owners) & set(Path(path).parts[:-1])
        ):
            return 'retires %s, which belongs to another task: only a case of %s may be retired' % (
                path,
                ' or '.join(owners),
            )
        if (
            not isinstance(path, str)
            or not matches(path, cfg['acceptance_tests'])
            or git(work, 'cat-file', '-e', '%s:%s' % (main_sha, path), check=False).returncode != 0
        ):
            return 'retires %s, which is not a landed acceptance test' % path
    return ''


# What no map can judge, so a change that touches one runs every landed command: gateprofile.EVERYTHING (build,
# manifest, lock, dependency and test-configuration files, the factory's folder) and these, which it lacks: more build
# and toolchain files, settings, test data, the kit's own folders. Documentation alone is let through when no task owns
# it.
ALSO = (
    '**/Gemfile*  **/composer.*  **/CMakeLists.txt  **/Dockerfile*  **/*.lock  **/.env*  **/*.sql  **/fixtures/**  '
    '**/testdata/**  **/__snapshots__/**  **/config/**  .github/**  docs/tasks/**  docs/plan/**  docs/program/**  '
    'project/**  **/vite.config.*  **/webpack.config.*  **/babel.config.*  **/.babelrc*  '
    '**/rollup.config.*  **/.eslintrc*  **/eslint.config.*  **/*.csproj  **/*.sln  **/src/test/**  **/resources/**  '
    '**/test-data/**'
).split()
DOCUMENTATION = (
    '**/*.md **/*.rst **/*.txt **/*.png **/*.jpg **/*.jpeg **/*.gif **/*.svg LICENSE* CHANGELOG*'.split()
)  # by kind
# a text file in these folders (any case) is data
NOT_DOCUMENTATION = [
    '**/src/**',
    '**/test/**',
    '**/tests/**',
    '**/resources/**',
    '**/spec/**',
    '**/e2e/**',
    '**/__tests__/**',
]
# the languages whose imports the reader resolves: another file inside a task's paths (data, a template, a language not
# read) is reached by nobody's import, so a change to it runs everything
READ_CODE = set(
    'py pyi pyw js jsx mjs cjs ts tsx mts cts vue svelte go java kt kts rs c h cc cpp cxx hpp hh hxx cs rb rake php '
    'swift'.split()
)


def deleted_files(root, base, head):
    """Every path the change removes (a rename is a removal and an addition)."""
    r = git(root, 'diff', '--no-renames', '--diff-filter=D', '--name-only', '-z', base, head)
    return [p for p in r.stdout.split('\0') if p]


def affected_tasks(work, main_sha, manifests, cfg, rules):
    """The ids of the landed tasks this change reaches, or None for every one: `accept_scope: all` (today's promise),
    or the reader cannot tell (unsure means run). A task is reached when a file of the change, or a file that imports
    one, is under the task's own `paths`."""
    if cfg.get('accept_scope') != 'affected' or rules.get('full'):
        return None
    base, head = (
        (main_sha + '^', main_sha) if rules.get('kind') == 'main' else (main_sha, 'HEAD')
    )  # main alone: its landing
    try:
        changed = changed_files(work, base, head)
        files, sure = gateprofile.affected_files(cfg, work, changed, main_sha)
        if not sure or deleted_files(work, base, head):  # unsure, or something removed or renamed: run them all
            return None
    except (AttributeError, FactoryError):  # no map to ask: run them all
        return None
    owned = [g for m in manifests.values() for g in m.get('paths') or []]
    for f in changed:  # what no task owns, or no map can judge, is not "nothing reached"
        read = matches(f, owned) and f.rpartition('.')[2].lower() in READ_CODE  # a file the reader follows imports of
        if (
            gateprofile.EVERYTHING.search(f)
            or matches(f, ALSO + list(cfg.get('acceptance_paths') or []))
            or not (
                read
                or (
                    matches(f, DOCUMENTATION)
                    and not matches(f.lower(), NOT_DOCUMENTATION)
                    and not matches(f, list(cfg.get('acceptance_paths') or []))
                )
            )
        ):
            return None
    return {t for t, m in manifests.items() if any(matches(f, m.get('paths') or []) for f in files)}


def landed_accepts(work, main_sha, rules, manifests, landed, cfg, log):
    """'' when the acceptance command of every landed task that has to run passed, else why not. Every landed task has
    its manifest, run or not: a missing one would silently drop its accept from every later grade."""
    retired = retired_paths(work, rules, manifests, cfg)
    reached = affected_tasks(work, main_sha, manifests, cfg, rules)
    for tid in sorted(landed):
        if tid == rules['id'] or tid.endswith(
            SUFFIXES
        ):  # spec, interface, re-cut, plan and lessons ids have no manifest of their own
            continue
        m = manifests.get(tid)
        if m is None:  # a missing manifest would silently drop that task's accept from every later grade
            return 'landed task %s has no manifest on main: restore %s exactly as main last had it' % (
                tid,
                manifest_path(tid),
            )
        if runs_only(m['accept'], retired) or (reached is not None and tid not in reached):
            continue  # a case that was retired stops running; one the change does not reach is not run
        if run_cmd(m['accept'], work, cfg, log, shell=False) != 0:
            return 'accept of landed task %s failed' % tid
    return ''


def plan_task(root, main_sha, cfg, key):
    """The wave task `key` (`wave-1/export`) as the plan on main has it (`{}` when there is none): its `paths` are what
    the owner approved, its `creates` the files a spec's manifest may name before they exist."""
    base = cfg['wave_dir'].rstrip('/') + '/'
    for f in git(root, 'ls-tree', '-r', '--name-only', main_sha, '--', base, check=False).stdout.splitlines():
        try:
            items = json.loads(tasks.show(root, main_sha, f) or '{}').get('tasks') or []
        except ValueError:
            continue
        for t in items:
            if isinstance(t, dict) and '%s/%s' % (Path(f).stem, t.get('id')) == key:
                return t
    return {}


def spec_code_problems(work, main_sha, tdir, cfg, log):
    """A spec held to the code map of main: the files and names its contract cites under Changes and Follows and, when
    its card is a wave task of the plan (`wave_task`), its manifest's paths as a plan's are, the files its plan task
    creates allowed. A card nobody planned has no list of files it makes, so its paths are not held to the map. The
    notes (what the map cannot tell) go to the log for whoever judges the spec; the problems are returned, every one
    also in the log."""
    try:
        manifest = json.loads(tree_text(tdir, 'task.json'))
        text = tree_text(tdir, 'contract.md') if (tdir / 'contract.md').is_file() else ''
    except (OSError, ValueError):
        return []
    notes, bad = [], []
    wave = manifest.get('wave_task') if isinstance(manifest, dict) else None
    if wave and isinstance(manifest.get('paths'), list) and manifest['paths']:
        new = {x for x in plan_task(work, main_sha, cfg, wave).get('creates') or [] if isinstance(x, str)}
        task = dict(manifest, creates=[p for p in manifest['paths'] if p in new])  # the files its plan task makes
        bad += codemap.plan_problems(
            work, main_sha, cfg, {'task.json': {'tasks': [task]}}, {'task.json': ''}, lambda *_: 1, notes, False
        )
    bad += codemap.design_problems(work, main_sha, cfg, text, notes)
    names = tasks.design_names(text)  # what the design says the build changes or adds is under the manifest's paths
    for part in ('Changes', 'Adds'):
        bad += wider(
            [x.partition('::')[0] for x in names.get(part, [])], manifest.get('paths') or [], "the design's " + part
        )
    log.extend(NOTE + x for x in notes)
    log.extend('code map: ' + b for b in bad)
    return bad


def grade(work, main_sha, rules, manifests, landed, cfg, log):
    """Step 6, with every command from main. Returns '' on a pass, else the reason."""
    # before any command of the project runs in the tree: what the judge (the project's or a gate profile's) will unpack
    if cfg.get('judge_cmd') or any(
        cfg['_profiles'][g['profile']]['settings'].get('judge_cmd')
        for g in gateprofile.gates_of(cfg)
        if g.get('profile') in cfg.get('_profiles', {})
    ):
        cfg = dict(cfg, _tars=judge_tars(work, main_sha, rules['kind'] in ('spec', 'recut')))
    # the scratch worktree is a bare checkout: install what the tests need first, or an acceptance test that cannot
    # even load (a missing test framework) would read as a test that fails before the code exists
    if cfg.get('grade_setup_cmd'):
        code = run_cmd(cfg['grade_setup_cmd'], work, cfg, log)
        if code != 0:
            return 'grade_setup_cmd failed (exit %d)' % code
    if '_tars' in cfg and not cfg.get('_wrapper'):  # a judge and no container: what the judge is compared with
        cfg = dict(cfg, _site=site_listing(cfg))
        if repr(cfg['_site']) in DIRTY:
            return "the judge's interpreter's site-packages hold what a command of an earlier grade left there: undo it"
    if cfg.get('fast_check_cmd') and not rules.get('red_main_spec'):  # the quick check first: told before the gate
        code = run_cmd(cfg['fast_check_cmd'], work, cfg, log)
        if code != 0:
            return 'the fast check failed (exit %d): fix it before the full tests run' % code
    if not rules.get('red_main_spec'):  # main's own red test cannot be this spec's fault
        gone = without_acceptance(work, cfg)
        first = time.monotonic()
        failed = gateprofile.run_set(cfg, work, log, main_sha, all_gates=bool(rules.get('full')))
        first = time.monotonic() - first
        if gone:  # each task's accept may run them
            git(work, 'checkout', '-q', 'HEAD', '--', *gone)
        if failed:
            return failed
        if cfg.get('rerun') == 'all' and (bad := rerun_suite(cfg, work, main_sha, log, first, gone)):
            return bad
    if rules['kind'] in ('spec', 'recut'):  # a landed case is never edited; it is retired by naming it
        bad = retires_problem(work, main_sha, rules, cfg) or acceptance_edits(
            work,
            main_sha,
            cfg,
            rules['target'],
            task_owners(work, rules) if rules['kind'] == 'spec' else [rules['target']],
        )
        if bad:
            return bad
    bad = landed_accepts(work, main_sha, rules, manifests, landed, cfg, log)
    if bad:
        return bad
    if rules['accept'] and run_cmd(rules['accept'], work, cfg, log, shell=False) != 0:
        return 'accept of task %s failed' % rules['id']
    if rules['kind'] in ('behaviour', 'fix'):  # the judging command is extra: each test its spec added must pass alone
        for st in stubs_of(
            manifests.get(rules['id'])
        ):  # the spec's stub is the start of the code: the build replaces it
            f = Path(work) / st
            if f.is_file() and gateprofile.still_stub(cfg, st, tree_text(work, st, errors='replace')):
                return 'the build must replace the stub %s: it still holds the failing statement' % st
        tests = sorted(set(spec_added_tests(work, landed, rules, cfg)) | set(main_tests(work, main_sha, rules, cfg)))
        # a green run of a test-runner `accept` in the tree never lets a build land where a judge exists
        if (
            not tests
            and cfg.get('judge_cmd')
            and (rules['accept'] or '').split()[:3] == cfg['acceptance_test_cmd'].split()[:3]
        ):
            return 'task %s has no acceptance test on main: nothing judges this build' % rules['id']
        # a test judged in isolation (the profile's `judge_cmd`) loads nothing of the change: the lists of what a runner
        # loads by itself are for the runners that run in the tree
        if not (tests and all(gateprofile.settings_of(cfg, t).get('judge_cmd') for t in tests)):
            top = [Path(x.split('*')[0].rsplit('/', 1)[0]) for x in cfg['acceptance_tests'] if '*' in x]
            dirs = {
                str(d) for t in top for d in (t, *t.parents)
            }  # the acceptance folder and every parent up to the top
            words = shlex.split(cfg['acceptance_test_cmd'])
            names = STDLIB | {
                words[words.index('-m') + 1] if '-m' in words else words[0]
            }  # and the runner's own module
            for f in changed_files(work, main_sha, 'HEAD'):
                if Path(f).name in LOADED and str(Path(f).parent) in dirs:  # the runner loads these before any test
                    return 'a build may not add or change %s: the runner loads it before any test' % f
                if runner_settings_changed(work, main_sha, f, cfg):
                    return 'a build may not touch %s: the runner takes its options from it before any test' % f
                for r in base_dirs(task_paths(work, rules)):  # a top-level module named like one a test imports
                    top = f[len(r) :].split('/')
                    if (
                        f.startswith(r)
                        and (top[0][:-3] if len(top) == 1 and top[0].endswith('.py') else top[0]) in names
                    ):
                        return 'a build may not add or change %s: it would shadow a standard module or the runner' % f
        for f in tests:
            start = len(log) + 1
            c = gateprofile.settings_of(cfg, f)
            tool = None if c.get('judge_cmd') else (gateprofile.reader(c, f) or {}).get('canary')  # shares its process
            if tool:
                said = canary_run(f, work, c, cfg, log)
            else:
                code = judge_run(f, work, c, cfg, log)
                said = verdict(log[start:-1], code, c, f)  # the runner's own report and the exit code, together
            if said == 'failed':
                return 'acceptance test %s of task %s failed: the build must make it pass' % (f, rules['id'])
            if said == 'did not judge':
                last = next((x.strip() for x in reversed(log[start:]) if x.strip() and x[:5] != 'exit '), '')
                why = "its report did not show the kit's own failing test as failed and this one as passed"
                return 'acceptance test %s of task %s: the runner did not judge: %s; last line: %s' % (
                    f,
                    rules['id'],
                    why,
                    safe(last, 160),
                )
            if said != 'passed':
                return 'acceptance test %s of task %s showed no test result: it must run' % (f, rules['id'])
            if bad := rerun_check(cfg, work, main_sha, [f], gateprofile.chosen(c).get('rerun'), log):
                return 'acceptance test %s of task %s: %s' % (f, rules['id'], bad)
    hidden = hidden_failures(work, rules, cfg)
    if hidden:
        return hidden
    if rules['kind'] in ('plan', 'lessons'):
        return own_files_problem(work, main_sha, rules, cfg, log)
    if rules['kind'] in ('spec', 'interface', 'recut'):
        tdir = Path(work) / tasks.TASKS_DIR / rules['target']
        if rules['kind'] == 'spec' and not (tdir / 'task.json').is_file():
            return 'spec task %s must land %s/%s/task.json' % (rules['id'], tasks.TASKS_DIR, rules['target'])
        if rules['kind'] == 'recut':
            bad = narrowing_problem(work, main_sha, rules, manifests)
            if bad:
                return bad
        if tdir.is_dir():
            bad = tasks.lint_dir(
                tdir,
                spec_is_risky(tdir, rules, cfg),
                *tasks.design_rules(cfg),
                changes_existing_files(tdir, work, main_sha),
            )
            log.extend('task-lint: ' + b.replace(str(work) + '/', '') for b in bad)
            if bad:
                return 'the manifest or contract of %s fails task-lint' % rules['target']
            if rules['kind'] == 'spec':
                bad = spec_code_problems(work, main_sha, tdir, cfg, log)
                if bad:
                    return 'the spec of %s does not fit the code map: %s' % (rules['target'], bad[0])
        changed = changed_files(work, main_sha, 'HEAD', True)
        added = [f for f in changed if matches(f, cfg['acceptance_tests'])]
        roots = tuple(x.split('*')[0].rsplit('/', 1)[0] + '/' for x in cfg['acceptance_tests'] if '*' in x)
        odd = [  # files the runner or the interpreter loads by itself can set the exit status of the tests
            f
            for f in changed
            if f.startswith(roots)
            and not matches(f, cfg['acceptance_tests'])
            and (Path(work) / f).is_file()
            and (
                Path(f).name in AUTO_LOADED
                or Path(f).suffix == '.pth'
                or 'plugin' in Path(f).name
                or (Path(f).name == '__init__.py' and tree_text(work, f).strip())
            )
        ]
        if rules['kind'] == 'spec' and odd:
            return "a spec adds tests, never %s: it could set the tests' exit status" % ', '.join(odd)
        if rules['kind'] == 'spec' and not added and not rules.get('manifest_only'):
            return 'spec task %s adds no acceptance test' % rules['id']
        paths = task_paths(work, rules)
        stubs = stubs_of(json.loads(tree_text(tdir, 'task.json'))) if (tdir / 'task.json').is_file() else []
        if rules['kind'] == 'spec' and stubs:
            wrong = stub_problems(work, main_sha, rules, cfg, paths, stubs)
            if wrong:
                return wrong
        if rules['kind'] == 'spec':
            misplaced = own_folder_problem(rules, added)
            if misplaced:
                return misplaced
        tree = git(work, 'ls-files', '-z').stdout.split('\0')  # what the paths hold: files, folders and patterns
        held = [f for f in tree if f and (matches(f, paths) or any(f.startswith(p.rstrip('/') + '/') for p in paths))]
        wrong = gateprofile.language_problem(cfg, added, paths, held) if added else ''
        if wrong:
            return 'task %s: %s' % (rules['target'], wrong)
        for f in added:
            own = judges_its_own_build(work, f, rules['target'], paths, cfg, stubs, held)
            own = own or (closure_problem(work, f, paths, cfg) if f.endswith('.py') else '')
            if own:
                return own
            start = len(log) + 1  # this run's output lines, after the `$ command` line
            c = gateprofile.settings_of(cfg, f)  # the profile of the gate this test belongs to judges it
            tied = gateprofile.gates_of_file(cfg, f)
            if len(tied) > 1:  # two gates name it as narrowly: never a silent pick
                return 'new acceptance test %s belongs to gates %s equally: give one of them narrower paths' % (
                    f,
                    ' and '.join(g['name'] for g in tied),
                )
            if not matches(f, gateprofile.own_tests(cfg, f)):  # in scope for another gate's tool: not this gate's
                return (
                    'new acceptance test %s belongs to gate %s, whose test tool is %s: write it as a test of that tool'
                    % (f, gateprofile.gate_of(cfg, f)['name'], c['gate_profile'] or 'python-unittest')
                )
            code = judge_run(f, work, c, cfg, log, spec=True)
            if code == 124:
                return 'new acceptance test %s timed out' % f
            if cannot_run(code):  # a test that did not run to a verdict proves nothing about the missing code
                return 'new acceptance test %s could not run (exit %d): it must run and fail' % (f, code)
            shown = norun_line(log[start:-1], c['acceptance_norun_patterns'])
            if shown:
                hint = STUB_HINT if (gateprofile.reader(c, f) or {}).get('stub') and not stubs else ''
                return 'new acceptance test %s ' % f + NOT_RUN % shown + hint
            said = verdict(log[start:-1], code, c, f)
            if said == 'did not run':
                last = next((x.strip() for x in reversed(log[start:-1]) if x.strip()), '')[:200]
                return (
                    'new acceptance test %s did not run to a verdict: no line of output shows tests ran; last line: %s'
                    % (f, last)
                )
            if said == 'passed':
                return 'new acceptance test %s passes before the code exists: it must fail' % f
        if rules['kind'] == 'spec' and added:
            return judge_problem(work, rules, cfg, added, log)
    return ''


LOADED = ('__init__.py', 'conftest.py')  # a package file and a conftest: loaded before any test, wherever it sits
AUTO_LOADED = 'conftest.py sitecustomize.py usercustomize.py pytest.ini tox.ini setup.cfg pyproject.toml'.split()


def runner_settings_changed(work, main_sha, f, cfg):
    """Whether a build changes what a runner reads from a file it loads by itself: the profiles' `runner_files` (any
    change) and `runner_lines` (a change to the lines that set the runner, in a file that holds more), of the gate
    profile and of every other profile the kit or a pack holds: a build for one language may not plant the files of
    another's runner either."""
    every = [cfg] + [p.get('settings', {}) for p in (cfg.get('_profiles') or {}).values()]
    if matches(f, [g for s in every for g in s.get('runner_files') or []]):
        return True
    new = tree_text(work, f, errors='replace') if (Path(work) / f).is_file() else ''
    old = git(work, 'show', '%s:%s' % (main_sha, f), check=False).stdout
    ours = lambda rx, text: [x.strip() for x in text.splitlines() if re.search(rx, x)]  # noqa: E731
    return any(
        matches(f, [g]) and ours(rx, old) != ours(rx, new)
        for s in every
        for g, rx in (s.get('runner_lines') or {}).items()
    )


def verdict(lines, code, cfg, rel=''):
    """'failed', 'passed' or 'did not run' from the runner's own report and its exit code together. A report that
    says failed is a failure whatever the exit code says; a pass is exit 0 with the profile's pass line and none of
    its failure lines; a run with no line that shows tests ran did not run, and so does one with a crash, a compile
    error or a missing class (`acceptance_norun_patterns`, which decide first), or with only a line that says nothing
    ran in one module (`acceptance_empty_patterns`); a runner with no report to read, `sh`, has no such patterns: the
    exit code is all there is."""
    mine = (gateprofile.reader(cfg, rel) or {}).get('settings', {}) if rel else {}
    pick = lambda key: mine.get(key, cfg[key])  # noqa: E731
    seen = lambda pats: any(re.search(p, line) for p in pats for line in lines)  # noqa: E731
    ran = pick(
        'acceptance_ran_patterns'
    )  # a crash, an import error, no tests, no line that shows tests ran: nothing ran
    bad, good = pick('acceptance_failed_patterns'), pick('acceptance_passed_patterns')
    empty = seen(pick('acceptance_empty_patterns')) and not seen(bad + good)  # an empty module beside a real result
    if norun_line(lines, cfg['acceptance_norun_patterns']) or (ran and not seen(ran)) or empty:
        return 'did not run'
    if seen(bad):
        return 'failed'
    if code == 0:
        return 'passed' if not good or seen(good) else 'did not run'
    return 'failed' if code in cfg['acceptance_fail_codes'] else 'did not run'


CODE_OPTION = re.compile(
    r'-[ceE]\S*|--(eval|command|config|rootdir|confcutdir)\S*'
)  # code, or a config, for the program


def judge_runner_problem(accept, cfg):
    """'' when a judging command is the project's own test command (every word of `acceptance_test_cmd` as the setting
    has it, only `{class}`, `{path}` and `{module}` filled by a class, a path and a module, no word more: the tool's
    other tasks and options run code instead of tests), or starts with `python3 -m unittest` or `pytest`, and no word
    of it is an option that gives code to run (-c, -e, -E, --eval, --command, -exec); else the word at fault."""
    try:
        words = shlex.split(accept)
    except ValueError:
        return ''  # the manifest's own lint says what is wrong with it
    launchers = {gateprofile.chosen(cfg).get('launcher', '')} | {
        g.get('launcher', '') for g in gateprofile.gates_of(cfg)
    }
    own = judging.template(
        cfg.get('acceptance_test_cmd', ''), launchers, gateprofile.chosen(cfg).get('module_form', '{}')
    )
    if own is None:
        return ''  # the settings check refuses a command that cannot be read; this is never a crash
    runs = bool(own.fullmatch(judging.WORD.join(words))) or any(
        words[: len(r)] == r for r in (['python3', '-m', 'unittest'], ['python3', '-m', 'pytest'], ['pytest'])
    )
    bad = next((w for w in words if CODE_OPTION.fullmatch(w)), '')
    return bad if bad or runs or not words else words[0]


def judge_problem(work, rules, cfg, added, log):
    """The reason the spec's judging command (the `accept` of its manifest) does not judge, or ''. It is run: it must
    fail now, and for each added test, with every other added test replaced by one that passes, still fail."""
    try:
        accept = json.loads(tree_text(work, manifest_path(rules['target'])))['accept']
    except (OSError, ValueError, KeyError, TypeError):
        return ''  # the manifest's own lint says what is wrong with it
    if not isinstance(accept, str) or not accept.strip():
        return ''
    me = 'the judging command (accept) of task %s' % rules['target']
    tools = {gateprofile.settings_of(cfg, f)['gate_profile'] for f in added}
    if len(tools) > 1:  # one judging command, one runner: the tests of two test tools are two tasks
        return '%s: its tests belong to gates that use different test tools (%s): cut the task by gate' % (
            me,
            ', '.join(sorted(tools)),
        )
    cfg = gateprofile.settings_of(cfg, added[0]) if added else cfg  # the profile of the gate its tests belong to
    other = judge_runner_problem(accept, cfg)
    if other:
        return (
            me
            + " uses %s, which is not the project's test runner or is an option that runs code instead of the tests: "
            "give the test runner's own command, such as `python3 -m unittest tests/x.py`" % other
        )
    roots = tuple(x.split('*')[0].rsplit('/', 1)[0] + '/' for x in cfg['acceptance_tests'] if '*' in x)
    elsewhere = [
        'a path outside the tree' if tasks.path_problem(w) else w  # (never the host path: it is not echoed)
        for w in shlex.split(accept)[1:]
        if tasks.path_problem(w) or ((Path(work) / w).exists() and not (os.path.normpath(w) + '/').startswith(roots))
    ]
    if elsewhere:  # a second place to collect tests from (`src`, `.`) runs what the build writes
        return me + ' reaches %s: a judging command runs the tests of an acceptance folder only' % ', '.join(elsewhere)
    start = len(log) + 1  # this run's output lines, after the `$ command` line
    code = run_cmd(accept, work, cfg, log, shell=False)
    if code == 0:
        return me + ' passes before the code exists: it must run the tests and fail'
    if code == 124 or cannot_run(code):
        return me + ' could not run (exit %d)' % code
    shown = norun_line(log[start:-1], cfg['acceptance_norun_patterns'])
    if shown:  # a runner the interpreter has not got, a syntax or import error: the same words as for an added test
        return me + ' ' + NOT_RUN % shown
    ran = cfg['acceptance_ran_patterns']
    if ran and not any(re.search(p, line) for p in ran for line in log[start:-1]):  # each test's own result line
        return me + ' ran no test: its output shows no test result, so it only checks something else'
    keep = {f: tree_text(work, f, errors='replace') for f in added}

    def run_stubbed(stubbed):  # the judging command with these added tests replaced by one that passes
        for g in stubbed:
            tree_write(work, g, stubs[g])
        try:
            return run_cmd(accept, work, cfg, log, shell=False)
        finally:
            for g in stubbed:
                with suppress(TreeLink):  # never through a link a test made of it; a Refusal in flight is not masked
                    tree_write(work, g, keep[g])

    stubs = {f: gateprofile.passing_test(gateprofile.settings_of(cfg, f), f) for f in added}
    unknown = next((f for f, t in stubs.items() if t is None), '')
    if unknown:  # a check the kit cannot make is said, never skipped
        return (
            me
            + ' cannot be checked against %s: the profile that reads it has no passing_test for that kind of file'
            % unknown
        )
    # with every added test passing, the judge must pass too
    if run_stubbed(added) != 0:
        return me + ' still fails when every test it should run passes: it judges something else than the added tests'
    for f in added:
        if len(added) > 1:  # with every other test passing, `f` alone must still fail it
            if run_stubbed([g for g in added if g != f]) == 0:
                return me + ' does not run %s: it must run every added test' % f
    return ''


FAILING_LINE = re.compile(r'\b(FAIL|FAILED|ERROR|Error|AssertionError|Traceback)\b')


def failing_line(lines):
    """The first failing line of a log; where it opens a traceback, the line that names the exception (the one that
    says what happened), the first that is not indented after it."""
    for i, x in enumerate(lines):
        if FAILING_LINE.search(x) and not x.startswith('$'):
            more = lines[i + 1 :] if x.startswith('Traceback') else []
            return next((y.strip() for y in more if y.strip() and not y.startswith((' ', '\t'))), x.strip())
    return ''


def line_tag(line):
    """`[fl:<8 hex>]`: a short hash of the whole failing line. A status is cut at 140 characters, so the line itself may
    be cut; the hash is what two failures are compared by (flow.grade_fail_line reads it back)."""
    return '[fl:%s]' % hashlib.sha256(line.encode()).hexdigest()[:8]


def failure_text(reason, line):
    """The reason of a failed grade with its first failing line: the tag first, so a cut never takes it."""
    return '%s %s: %s' % (line_tag(line), reason, line) if line else reason


def grade_run(root, main_sha, head, args, to_merge, log, graded=False):
    """One grade of `head` against `main_sha` in a clean checkout, with the project's test servers up around it
    (`gateprofile.serving`): (reason, closes, fails). The first look and the second look are this one function, so a
    second look can never run without what the first had. A head already graded passes only its parent closes."""
    closes, fails, reason = [], [], ''
    with graded_tree(root, main_sha, head, args[3]) as work:
        if not graded:
            reason = grade(work, main_sha, *args, log)
        if not reason and to_merge:
            closes, fails = parent_closes(work, *args[:4], log)
    return reason, closes, fails


def second_look(root, main_sha, head, args, to_merge, first, log):
    """A grade failed: run it once more on the same version in a clean checkout before anything counts. Returns (reason,
    closes, fails, unstable): a second pass goes on, marked unstable; a second failure names its first failing line."""
    again = []
    reason, closes, fails = grade_run(root, main_sha, head, args, to_merge, again)
    if not reason:
        return '', closes, fails, 'unstable: failed once (%s), passed once' % first[:70]
    log[:] = again
    return (
        failure_text(reason, failing_line(again)),
        [],
        [],
        '',
    )


@kept
def grade_head(root, local_cfg, main_sha, head, tid, log=None, card_risk=()):
    """Steps 2-6 for one head against exactly `main_sha`: '' on a pass, else the reason (the runner's gate calls it)."""
    log = [] if log is None else log
    try:
        cfg = rules_config(root, main_sha, local_cfg)
        mb = check_history(root, main_sha, head, None)
        manifests, landed = tasks.manifests_at(root, main_sha), tasks.landed(root, main_sha)
        rules = dict(task_rules(tid, manifests, landed, cfg), card_risk=list(card_risk))
        manifests = in_scope(root, main_sha, head, changed_files(root, mb, head), manifests, landed, rules, cfg)
        with graded_tree(root, main_sha, head, cfg) as work:
            return grade(work, main_sha, rules, manifests, landed, cfg, log)
    except gateprofile.NotRun:
        raise  # nobody's change is to blame: the caller says "not run", it is no failure
    except (Refusal, FactoryError) as e:
        return str(e)


# --- GitHub writes (skipped in a dry run)


ACTIVITY = []  # what a pass wrote to GitHub (statuses, comments, merges, labels): the machine loop's idle rule reads it


class Pass(list):
    """The lines of one machine pass (`#n passed`, `#n failed`, `#n not run: ...`) and what it did: `acted` is whether
    it
    wrote to GitHub, opened a card or ran a release step; `errors` are never activity."""

    acted = False
    errors = ()


def not_halted(gh, cfg, root, dry):
    """Just before a write that lands something: the halts as GitHub has them, read once (see `halts.checked`)."""
    if not dry:
        halts.checked(gh, cfg, root)


class Writer:
    """Every outward write of the merge job goes through `do`, which reads the halts again just before it writes:
    grading takes minutes, and a halt typed meanwhile stops this write too. Two writes may go out (`halted_note`): the
    comment that says the factory is halted, and the old queue label coming off, which takes a landing away."""

    def __init__(self, gh, dry, out, root=None):
        self.gh, self.dry, self.out, self.root = gh, dry, out, root

    def do(self, what, fn, *args, halted_note=False):
        if not self.dry and self.root and not halted_note and (why := landing_stop(self.root)):
            self.out('halted before: %s (%s)' % (what, why))
            raise HaltedBefore(why)
        self.out(('would ' if self.dry else '') + what)
        if not self.dry:
            ACTIVITY.append(what)
        return None if self.dry else fn(*args)

    def status(self, sha, ctx, state, desc):
        """The one way a status is posted: only when it differs from what this account already holds on that commit, so
        a change that keeps waiting is not written again and is not activity."""
        if status_held(self.gh, sha, ctx, state, desc):
            return None
        return self.do(
            'post %s %s on %s: %s' % (ctx, state, sha[:12], desc), self.gh.post_status, sha, ctx, state, desc
        )

    def comment(self, n, body, halted_note=False):
        return self.do('comment on #%d' % n, self.gh.comment, n, body, halted_note=halted_note)


NOTE = 'plan note: '  # a line of the grade's log that is a note of the plan check, for whoever judges the plan
NOTES_MARK = 'factory-plan-notes'
CODE_NOTES_MARK = (
    'factory-code-notes'  # the `Notes:` lines of a build or spec body that the grade checked, for its head
)
NOTES_SHOWN = 20


def post_notes(gh, w, n, head, notes, mark=NOTES_MARK, plain=False):
    """What the plan check found in a plan (the folders it makes, the code it covers), said on the change itself, pass
    or fail: the plan's checker and the owner judge from it. At most NOTES_SHOWN lines, each one line of safe words
    (a name from the plan can carry no link, mention or secret); once for each head. It decides nothing."""
    mark = '<!-- %s %s -->' % (mark, head)
    if not notes or any(mark in (c.get('body') or '') for c in gh.comments(n)):
        return
    more = ['and %d more' % (len(notes) - NOTES_SHOWN)] * (len(notes) > NOTES_SHOWN)
    lines = ['- ' + (x if plain else safe(x, 200)) for x in notes[:NOTES_SHOWN]] + more
    said = (
        'what the grade recorded of the Notes: lines of this pull request'
        if plain
        else 'what the plan check found in this plan'
    )
    w.comment(n, 'Factory: %s (it decides nothing)\n%s\n\n%s' % (said, '\n'.join(lines), mark))


def is_own_change(pr):
    """A plan or lessons change: the factory's own, graded under factory/grader even while a project is observed."""
    return bool(re.fullmatch(r'task/[^/]+\.[pl]', (pr.get('head') or {}).get('ref') or ''))


def graded_under(cfg, pr):
    """The status context a change's grade is written under: the observation while a project is only observed (the
    factory's own plan and lessons changes are graded as ever), else the grader. Every 'not run' reads it too, so
    what it writes is replaced by the real result."""
    return OBSERVE if cfg.get('adoption') == 'observe' and not is_own_change(pr) else GRADER


def observed(gh, w, n, head, main_sha, me, reason):
    """Observe mode: what the grade of this change would have said, posted under its own context with a true
    description. Nothing goes under factory/grader (but for clearing a 'not run' an earlier version left there, which
    then carries the observation's own state) and nothing is merged: landing belongs to the old process."""
    tail = ' (main %s)' % main_sha[:12]
    text = ('would have failed: %s' % reason) if reason else 'would have passed'
    desc = text[: 140 - len(tail)] + tail
    stale = my_status(
        gh, head, GRADER, me
    )  # a 'not run' this machine wrote there before the grade moved to the observation
    if stale and stale.get('state') == 'pending' and (stale.get('description') or '').startswith('not run:'):
        w.status(head, GRADER, 'failure' if reason else 'success', 'observed only: see factory/observe')
    prev = my_status(gh, head, OBSERVE, me)
    state = 'failure' if reason else 'success'
    said = bool(prev and prev.get('state') == state and (prev.get('description') or '').startswith(desc[: -len(tail)]))
    if not (prev and prev.get('description') == desc):
        w.status(head, OBSERVE, state, desc)  # the status carries main: it says this head was seen on this main
        if reason and not said:  # a main that moved does not say the same words again
            w.comment(
                n, 'Factory (observing: it blocks nothing) would have failed %s: %s' % (head[:12], safe(reason, 400))
            )
    return '#%d observed: %s' % (n, text)


def bound(n, main_sha, text):
    """A failed grade's description names its PR and its full main SHA, so it holds only for that pair (a status is
    on a commit, and the same commit can be the head of another PR or be graded again on a newer main)."""
    return '#%d main %s: %s' % (n, main_sha, text)


def passed(n, main_sha):
    """The start of a passing grade's description: the full main SHA it passed on and the PR it was graded for."""
    return 'passed on main %s for #%d' % (main_sha, n)


FAILED_ID = re.compile(r'^#(\d+) main ([0-9a-f]{40}): ')
PASSED_ID = re.compile(r'^passed on main ([0-9a-f]{40}) for #(\d+)(?= |$)')


def grade_for(status, state, n, main_sha):
    """True only when `status` is a grade in `state` for exactly PR `n` on exactly `main_sha`: the identity is parsed
    from the description and compared whole, never as a prefix (#1 is not #10, and a short SHA is not a main)."""
    if not status or status.get('state') not in state:
        return False
    desc = status.get('description') or ''
    m = PASSED_ID.match(desc) if 'success' in state else FAILED_ID.match(desc)
    if not m:
        return False
    pr, sha = (m.group(2), m.group(1)) if 'success' in state else (m.group(1), m.group(2))
    return (int(pr), sha) == (n, main_sha)


def my_status(gh, sha, ctx, me):
    """The latest status `ctx` on `sha` posted by this job's own account; anyone else's is ignored."""
    return next(made_by(gh, sha, ctx, {me.lower()}), None)


def fetch(root, main, pr, strict=True):
    """Refresh main and get the PR head. The merge job needs a fresh main (strict); the one caller that does not
    ask for it may rely on the checkout's history."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main), check=strict)
    head = pr['head']['sha']
    for ref in ('refs/pull/%d/head' % pr['number'], 'refs/heads/' + pr['head'].get('ref', '')):
        if git(root, 'cat-file', '-e', head + '^{commit}', check=False).returncode == 0:
            break
        git(root, 'fetch', '-q', 'origin', ref, check=False)
    if git(root, 'cat-file', '-e', head + '^{commit}', check=False).returncode != 0:
        raise FactoryError('cannot fetch the head %s of PR #%d' % (head[:12], pr['number']))
    return git(root, 'rev-parse', 'refs/remotes/origin/' + main).stdout.strip()


def parent_closes(work, rules, manifests, landed, cfg, log):
    """Walk up from the task. Returns (parents that land with it, parents whose accept failed)."""
    done, failed = [], []
    have = set(landed) | {rules['id']}
    pid = rules['parent']
    while pid and pid not in have and pid in manifests:
        kids = [t for t, m in manifests.items() if m.get('parent') == pid]
        if any(k not in have for k in kids):
            break
        if run_cmd(manifests[pid]['accept'], work, cfg, log, shell=False) != 0:
            failed.append(pid)
            break
        done.append(pid)
        have.add(pid)
        pid = manifests[pid].get('parent', '')
    return done, failed


def refusal(gh, w, cfg, root, n, head, main_sha, me, e):
    """The line for a change the job refuses: observed while adopting, else a failed grade and a comment."""
    if cfg.get('adoption') == 'observe':
        return observed(gh, w, n, head, main_sha, me, scan_reason(cfg, root, head, str(e)))
    w.status(head, GRADER, 'failure', bound(n, main_sha, str(e)))
    w.comment(n, 'Factory merge job refused %s: %s' % (head[:12], safe(e, 400)))
    return '#%d refused: %s' % (n, e)


GUARDED = re.compile(
    r'^Factory: guarded review (\d+) by (\S+) on ([0-9a-f]{40})(?: family=([\w.-]+))?( by the owner\'s record)?$', re.M
)


def guarded_reviews(gh, cfg, n, reviews, root='.', head=''):
    """The reviews that may count: an agent account's review counts only when a line on the pull request, written by a
    kit account (the runner's, the merge job's), names its id, its account and the head it was made on (the
    runner has said the run that made it ended guarded; no line, no count). Any other account's review, an
    owner's own among them, is not touched; an owner's login that is also an agent's account is an agent's."""
    from .agents import hookcanary

    accounts = cfg['accounts']
    agents = {str(accounts.get(k) or '').lower() for k in ('builder', 'reviewer', 'reviewer2')} - {
        ''
    }  # even an owner's
    writers = {str(accounts.get('runner') or '').lower(), gh.login().lower()} - {''}  # the kit's own two accounts
    found = [
        (int(i), who.lower(), at, rec, fam.lower())
        for c in gh.comments(n)
        if ((c.get('user') or {}).get('login') or '').lower() in writers
        and (c.get('updated_at') or c.get('created_at')) == c.get('created_at')  # an edited comment's line is ignored
        for i, who, at, fam, rec in GUARDED.findall(c.get('body') or '')
    ]
    ok = not any(f[3] for f in found) or hookcanary.record_holds(gh, cfg, root, head)  # a line by the record
    said = {}  # the family: the relay's stamp, as the runner wrote it; two lines that disagree stamp none
    for f in found:
        if ok or not f[3]:
            said[f[:3]] = f[4] if said.get(f[:3], f[4]) == f[4] else ''
    out = []
    for r in reviews:
        who = ((r.get('user') or {}).get('login') or '').lower()
        if not who:  # a deleted account's review counts as nothing and stops nothing
            continue
        if who in agents and r.get('state') == 'APPROVED' and (r['id'], who, r['commit_id']) not in said:
            r = dict(r, state='DISMISSED')  # kept in its place, so it still supersedes the account's older approval
        elif who in agents and r.get('state') == 'APPROVED':  # the family it counts for is the line's, not its text's
            r = dict(r, body=restamped(r.get('body'), said[(r['id'], who, r['commit_id'])]))
        out.append(r)  # a request for changes stays as it is, guarded or not: a no never needs a line
    return out


def restamped(body, family):
    """The review's text with its first line rebuilt from the stamp alone: every `family=` the text brings is dropped
    and `family` (none when the line names none) is added: what a review claims of itself is not what counts."""
    first, sep, rest = (body or '').partition('\n')
    return re.sub(r'\s+family=\S*', '', first).rstrip() + (' family=' + family) * bool(family) + sep + rest


def lacking(gh, n, head, author, skip, by_records, short, labels, cfg, every, accepted, seen, root='.'):
    """What the risk table still lacks, from the reviews as they are now (`seen`: heads whose approvals carry)."""
    now = gh.reviews(n)
    reviews = counted(guarded_reviews(gh, cfg, n, now, root, head), head, author, seen, skip, by_records)
    return [] if short else missing_approvals(labels, reviews, cfg, every, accepted)


def withdraw_label(gh, cfg, pr, out, root=None):
    """The old queue's label is for one exact approved version, handed over by this machine: on a new head or a lost
    approval it comes off in the same pass, and the machine says so."""
    from adoption import adopt

    label, me, head, n = cfg.get('old_queue_label'), gh.login(), pr['head']['sha'], pr['number']
    handed, said = (my_status(gh, head, ctx, me) or {} for ctx in (MERGE, REVIEW))
    if label in {x.get('name') for x in pr.get('labels') or []} and adopt.created_by_factory(pr, cfg, me, gh):
        if not (handed.get('description', '').startswith('handed to the old queue') and said.get('state') == 'success'):
            what = 'took the old queue label %s off #%d: its version is not approved now' % (label, n)
            Writer(gh, False, out, root).do(what, gh.remove_label, n, label, halted_note=True)  # takes a landing away


def land_settings(gh, cfg, root, pr, dry=False, out=print):
    """The kit's own settings change (`factory/setup`, `-2`...) once the factory is the lander: before that its owner
    merges it. It lands like a plan: only the settings file, only the values the cut-over moves, and on the owner's
    record (with approval by GitHub review: review) for exactly this head (item `settings/<n>`). The factory's own
    checks are said for it, the merge job approves and merges: what the kit opens after the cut-over, the kit can land,
    main protected the factory's way."""
    from .common import config_path

    n, head, me = pr['number'], pr['head']['sha'], gh.login()
    if cfg.get('lander') != 'factory' or cfg['merge_mode'] != 'job':
        return '#%d settings change: its owner merges it (the factory does not land yet)' % n
    w, main_sha, rel, bad = Writer(gh, dry, out, root), fetch(root, cfg['main'], pr), '', ''
    seen = settingsrules.seen(root, cfg, pr)
    try:
        base = check_history(root, main_sha, head)
        rel = os.path.relpath(str(config_path(root)), str(root))
        if changed_files(root, base, head) != [rel]:
            bad = 'it changes files other than the settings'
        elif not seen:
            bad = 'it cannot be read as a settings change'
        elif problems := settingschange.check(seen[1], root, head, seen[0], seen[2]):
            bad = 'the settings do not pass the rule check (%s)' % '; '.join(problems[:3])
    except (Refusal, FactoryError, ValueError, AttributeError) as e:
        bad = 'it cannot be read as a settings change (%s)' % e
    if bad:
        w.status(head, GRADER, 'failure', 'not landed: ' + bad)
        return '#%d settings change refused: %s' % (n, bad)
    by_records, given, ledger = owner_records(
        cfg, root, str(n), head, (n, settingschange.stamp(seen[1], seen[2])), 'settings'
    )
    owners = {o.lower() for o in list(cfg['owners']) + list(cfg.get('approval_accounts') or [])}
    if not (by_records or (not ledger and owners & set(flow.review_state(gh.reviews(n), head, kind='')))):
        w.status(head, REVIEW, 'pending', 'settings change: waits for the owner to approve this version')
        return '#%d settings change waits for the owner' % n
    for ctx in [c for c in flow.own_checks(cfg) if c.startswith('factory/')]:
        w.status(head, ctx, 'success', "the kit's own settings change, approved by the owner")
    if not any(
        r.get('commit_id') == head and (r.get('user') or {}).get('login', '').lower() == me.lower()
        for r in gh.reviews(n)
    ):
        not_halted(gh, cfg, root, dry)
        w.do(
            "approve #%d at %s: the kit's own settings change" % (n, head[:12]),
            gh.approve_pr,
            n,
            head,
            'Factory merge job: the owner approved this settings change.',
        )
    not_halted(gh, cfg, root, dry)
    try:
        w.do(
            'squash-merge #%d at %s as a settings change' % (n, head[:12]),
            gh.merge_pr,
            n,
            head,
            '%s (#%d)' % (pr.get('title') or 'Settings', n),
            "Landed by the factory merge job on the owner's approval.",
        )
    except FactoryError as e:
        landed = merged_at_head(gh, n, head)
        if not landed:  # a lost reply: it landed
            return '#%d settings change: %s' % (
                n,
                ('landing outcome unknown: %s' if landed is None else 'merge refused by GitHub: %s') % e,
            )
    for rec in given:
        if ledger and not dry:
            ledger.mark(rec)
    return '#%d merged: the settings change' % n


def hand_over(gh, cfg, root, w, pr, head, me):
    """An approved, passing change while the old process lands: it waits ('ready; lands after the cut-over'), or with
    `old_queue_handover` it is held while the old queue is frozen, else handed over by its label. Said while the project
    is only observed too: the question set-up asks promises it. Returns the line for the change."""
    n = pr['number']
    if not cfg.get('old_queue_handover'):  # and the factory lands none of it: it is ready, and waits
        post_once(gh, w, head, MERGE, 'pending', 'ready; lands after the cut-over', me)
        return '#%d ready; lands after the cut-over (the old process still lands work)' % n
    from adoption import cutover

    held = cutover.hold_reason(gh, cfg, root)
    if held:  # the old queue is frozen, or the record cannot be read: nothing is handed to it
        post_once(gh, w, head, MERGE, 'pending', 'held: ' + held, me)
        return '#%d ready; held: %s' % (n, held)
    label = cfg.get('old_queue_label')
    if not label:
        return '#%d ready; lander is old but old_queue_label is not set, so nothing hands it over' % n
    if cfg.get('adoption') == 'observe':  # nothing else says the approval is met while observing: the label stays on it
        post_once(gh, w, head, REVIEW, 'success', 'approved (observed)', me)
    post_once(gh, w, head, MERGE, 'pending', 'handed to the old queue', me)  # said first, once; replaces a 'held' mark
    if label not in {x.get('name') for x in pr.get('labels') or []}:
        w.do('label #%d %s for the old queue' % (n, label), gh.add_labels, n, [label])
    return '#%d ready; handed to the old queue (label %s), the machine does not merge while lander is old' % (n, label)


@kept
def process(gh, cfg, root, pr, dry=False, out=print, attempts=3):
    """Run steps 1-10 for one PR. Returns a one-line outcome."""
    from adoption import adopt

    from . import queue

    n, head = pr['number'], pr['head']['sha']
    if (pr.get('base') or {}).get('ref') != cfg['main'] or pr.get('draft') or pr.get('state', 'open') != 'open':
        return '#%d skipped: draft, closed or not based on %s' % (n, cfg['main'])
    if flow.is_settings_branch((pr.get('head') or {}).get('ref')):  # the kit's or a person's: it lands on a record only
        return land_settings(gh, cfg, root, pr, dry, out)
    if not adopt.created_by_factory(pr, cfg, gh.login(), gh):  # nothing is written on a change the factory did not make
        return '#%d not run: %s' % (n, not_run_words(pr))
    repos = {str(((pr.get(k) or {}).get('repo') or {}).get('full_name') or '').lower() for k in ('head', 'base')}
    if len(repos) > 1:  # the head is in a repository other than the one it asks to change
        return '#%d not run: opened from another repository, not this one' % n  # a fork is never landed
    own = is_own_change(pr)
    cfg = dict(cfg, _wrapper=wrapper_from_env())  # never from any config file
    if own and cfg.get('adoption') == 'observe':  # the factory lands changes to its own files even while observing
        cfg['adoption'] = ''
    if why := wrapper_missing(cfg):
        return '#%d not graded: %s' % (n, why)
    me = gh.login()
    w = Writer(gh, dry, out, root)
    prev = my_status(gh, head, GRADER, me)
    # the PR's metadata (its Task: line and branch) can be fixed without a new commit, so it is read every pass
    try:
        check_branch(pr, identify(pr))
    except Refusal as e:
        if cfg.get('adoption') == 'observe':
            main_sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
            return observed(gh, w, n, head, main_sha, me, scan_reason(cfg, root, head, str(e)))
        why = flow.GRADE_META + str(e)
        if not (prev and prev.get('state') == 'failure' and prev.get('description') == why[:140]):
            w.status(head, GRADER, 'failure', why)
            w.comment(n, 'Factory merge job refused %s: %s' % (head[:12], safe(e, 400)))
        return '#%d refused: %s' % (n, e)
    if (
        prev
        and prev.get('state') in ('failure', 'error')
        and (prev.get('description') or '').startswith(flow.GRADE_META)
    ):
        prev = None  # the metadata was fixed: grade this head now
    for _ in range(attempts):
        main_sha = fetch(root, cfg['main'], pr)
        seen = my_status(gh, head, OBSERVE, me) if cfg.get('adoption') == 'observe' else None
        seen_now = bool(
            seen
            and seen.get('state') != 'pending'
            and (seen.get('description') or '').endswith(' (main %s)' % main_sha[:12])
        )  # (a pending one is "not run: main red": nothing was observed yet)
        said = my_status(gh, head, MERGE, me) or {}
        handed = (said.get('description') or '').startswith('handed to the old queue')
        unsaid = (
            (  # a passing observed change of the project's, while the old process lands, not yet said to be waiting
                seen_now and seen['state'] == 'success' and not own and cfg.get('lander') == 'old'
            )
            and not (handed if cfg.get('old_queue_handover') else said)
        )
        recheck = seen_now and (said.get('description') or '').startswith(READY_MARKS + (RETRACTED, WOULD_FAIL))
        if seen_now and not (unsaid or recheck):
            return '#%d observed: %s' % (
                n,
                seen['description'],
            )  # observed on this head and this main: not graded again
        if prev and prev.get('state') in ('failure', 'error'):
            # a grade is of this PR, this head and this main: a failure on another main (or another PR with the
            # same head) is graded again, else one bad main would hold the head until the builder pushes again
            if grade_for(prev, ('failure', 'error'), n, main_sha):
                return '#%d %s already failed on %s; waiting for a new head' % (n, GRADER, head[:12])
            prev = None
        cfg = rules_config(root, main_sha, cfg)  # the rules of exactly the main being graded against
        if own and cfg.get('adoption') == 'observe':
            cfg['adoption'] = ''  # (read again from main, so said again)

        refused = partial(refusal, gh, w, cfg, root, n, head, main_sha, me)
        try:
            tid = identify(pr)
            if found := leaks.scan_text(pr.get('title') or '', leaks.terms(root), leaks.engine(cfg)):
                raise Refusal(
                    'privacy scan: the PR title holds %s: it becomes the subject of the commit on main'
                    % leaks.redact(found[0])
                )
            check_branch(pr, tid)
            if why := accounts.not_builders(pr, cfg):  # two accounts: the lander never lands what it wrote itself
                raise Refusal(why)
            mb = check_history(root, main_sha, head, (pr.get('base') or {}).get('sha'))
            from . import notes

            if bad := notes.body_problem(root, pr.get('body'), head):
                raise Refusal(bad)
            manifests = tasks.manifests_at(root, main_sha)
            landed = adopt.landed(gh, cfg, root, main_sha)
            rules = dict(task_rules(tid, manifests, landed, cfg), card_risk=card_risk(gh, cfg, tid, w.comment))
            red = (my_status(gh, main_sha, MAIN, me) or {}).get('state') == 'failure'
            rules['red_main_spec'] = rules['kind'] == 'spec' and red and repairs_main(gh, cfg, pr)  # see grade()
            files = changed_files(root, mb, head)
            manifests = in_scope(root, main_sha, head, files, manifests, landed, rules, cfg)
            over = wave_limit_problems(gh, cfg, root, main_sha, mb, head, tid, rules, files)
            if over:
                raise Refusal("out of its wave's limits: " + '; '.join(over))
            if why := brief_problem(gh, cfg, root, main_sha, tid):
                raise Refusal(why)
            wave = queue.MARK.search(card_of(gh, tid).get('body') or '') if rules['kind'] in ('spec', 'recut') else None
            extra = spec_risk(root, head, rules, wave and wave.group(1)) if rules['kind'] in ('spec', 'recut') else []
            # the card's own risk labels count for the spec too, whatever the spec's manifest lists
            labels = risk_labels(rules, files, cfg, extra + rules['card_risk'])
            short = short_spec(gh, cfg, root, tid, head, files, rules)  # a small or urgent manifest alone
            rules = dict(rules, manifest_only=short)
        except Refusal as e:
            return refused(e)
        author = (pr.get('user') or {}).get('login')
        every = rules['kind'] in ('plan', 'lessons') or (
            cfg['owner_approval'] == 'every' and rules['kind'] in ('behaviour', 'fix')
        )
        voided = voided_on_card(gh, cfg, tid)  # the heads whose owner's records a changed requirement voided

        def carry_to(
            versions, cfg=cfg, head=head, me=me
        ):  # an earlier version the owner read, reached by clean merges of main (as for reviews)
            if flow.carry_refused(gh.statuses(head), me):
                return set()
            return carry.carried_from(root, gh, head, cfg['main'], versions)

        by_records, given, ledger = owner_records(cfg, root, tid, head, n, rules['kind'], carry_to, voided)
        if by_records and head in voided:  # a requirement the card serves changed on main
            by_records, given = set(), []
        accepted = rules['kind'] == 'plan' and any(r['value'] == 'accept' for r in given)
        owner_logins = {o.lower() for o in list(cfg['owners']) + list(cfg.get('approval_accounts') or [])}

        skip = owner_logins if ledger else ()  # the owners' reviews are not read when their approval is a record

        # P5: an approval of an earlier head carries over clean merges of main that leave the PR's diff as it was.
        # Approvals count toward factory/review and the merge only once the grade (the CI) passed on this exact head,
        # so a carried approval needs a green head too. Once GitHub refused to merge this head on carried approvals
        # (its own protection dismissed them, say), nothing carries to it again: it needs approvals of its own
        carried = set()
        if not flow.carry_refused(gh.statuses(head), me):
            carried = carry.carried_from(root, gh, head, cfg['main'], carry.reviewed_heads(gh.reviews(n), head))

        need = partial(lacking, gh, n, head, author, skip, by_records, short, labels, cfg, every, accepted, root=root)
        missing = need(carried)
        if unsaid or recheck:  # observed before or since the owner approved: say it as it is now, grade nothing again
            if (
                not missing and seen['state'] == 'success'
            ):  # an approved change that would have failed is not handed over
                hand_over(gh, cfg, root, w, pr, head, me)
            else:
                retract_ready(gh, w, head, me, RETRACTED if missing else WOULD_FAIL)
            return '#%d observed: %s' % (n, seen['description'])
        try:
            prot = gh.protection(cfg['main']) if cfg['merge_mode'] == 'job' else None
            no_plan = False
        except FactoryError as e:  # GitHub's plan for this repository offers no protection: the job can never merge
            if not getattr(e, 'no_protection', False):
                raise
            prot, no_plan = None, True
        prot_bad = protection_problems(prot, cfg) if cfg['merge_mode'] == 'job' else []
        if no_plan:
            prot_bad = [NO_PLAN_LINE]
        # with GitHub's up-to-date setting off, a branch behind main is not updated: the job graded it composed on
        # main's tip and merges the head as approved, so no approval is voided by a push the job made (K1)
        must_update = bool(((prot or {}).get('required_status_checks') or {}).get('strict'))
        protected = cfg['merge_mode'] == 'job' and not missing and not prot_bad
        to_merge = cfg['merge_mode'] == 'job' and not missing and protected
        graded = grade_for(prev, ('success',), n, main_sha)
        log, closes, fails, unstable = [], [], [], ''
        try:
            if not graded or to_merge:
                args = (rules, manifests, landed, cfg)
                reason, closes, fails = grade_run(root, main_sha, head, args, to_merge, log, graded)
                if reason:  # a failure is checked once before it counts
                    reason, closes, fails, unstable = second_look(root, main_sha, head, args, to_merge, reason, log)
            else:
                reason = ''
        except gateprofile.NotRun as e:  # nobody's change is to blame: it is not run, and not a failure
            w.status(head, graded_under(cfg, pr), 'pending', ('not run: %s' % e)[:140])
            return '#%d not run: %s' % (n, e)
        except (Refusal, TreeLink) as e:  # a link found by the kit's own no-follow read or write is a refusal
            return refused(e)
        if rules['kind'] in ('plan', 'spec'):
            post_notes(gh, w, n, head, [x[len(NOTE) :] for x in log if x.startswith(NOTE)])
        if (
            rules['kind'] != 'plan'
        ):  # the lines checked at this head are the ones that count: an edit of the body after it changes nothing
            post_notes(
                gh, w, n, head, re.findall(r'(?m)^Notes: .*$', pr.get('body') or ''), CODE_NOTES_MARK, plain=True
            )
        if cfg.get('checks_on') == 'machine':
            reason = machine_gates(gh, cfg, root, w, head, main_sha, reason, me)
        if unstable:
            w.status(head, UNSTABLE, 'success', unstable)
        if cfg.get('adoption') == 'observe':
            reason = scan_reason(cfg, root, head, reason)  # the scan is the machine's own, whoever posts the checks
            if not (reason or missing or rules['kind'] in ('plan', 'lessons')) and cfg.get('lander') == 'old':
                hand_over(gh, cfg, root, w, pr, head, me)  # said, and handed over, while observing too
            elif reason and cfg.get('lander') == 'old':
                retract_ready(gh, w, head, me, WOULD_FAIL)  # what said it was ready no longer holds
            return observed(gh, w, n, head, main_sha, me, reason)
        if reason:
            w.status(head, GRADER, 'failure', bound(n, main_sha, reason))
            tail = '\n'.join(safe(x, 200) for x in log[-LOG_LINES:] if not x.startswith(NOTE))  # the notes: apart
            said = safe(reason, 400)  # none can close the fence, mention anyone or make a link
            w.comment(n, 'Factory grader failed on %s: %s\n\n```\n%s\n```' % (head[:12], said, tail))
            return '#%d grade failed: %s' % (n, reason)
        if not graded:
            from . import gates

            note = '; tests not proven to catch a fault' * gates.unproven_only(files, cfg)  # accepted by the owner
            w.status(
                head, GRADER, 'success', '%s (risk: %s%s)' % (passed(n, main_sha), ', '.join(sorted(labels)), note)
            )
        # approvals can be dismissed while grading runs: read them again before saying the table is met
        missing = missing or need(carried)
        if missing:
            retract_ready(gh, w, head, me)
            w.status(head, REVIEW, 'pending', '%s needs %s' % (flow.need_code(missing), '; '.join(missing)))
            return '#%d graded; waiting for approvals: %s' % (n, '; '.join(missing))
        said = 'risk table met: ' + ', '.join(sorted(labels))
        if accepted:  # the owner waived the checker's questions: the pull request and the status say so
            asked = flow.question_count(gh.reviews(n), head)
            said = 'accepted by the owner with %d checker questions open' % asked
            if not dry:
                w.comment(n, 'Factory: ' + said + ' (record accept on this exact version).')
        from .agents import hookcanary

        said += hookcanary.on_record_said(gh, n, head)  # how many counted on the owner's record alone
        w.status(head, REVIEW, 'success', said[:140])
        if cfg.get('lander') == 'old' and not own:  # the old process lands the project's work
            return hand_over(gh, cfg, root, w, pr, head, me)
        if cfg['merge_mode'] != 'job':
            w.status(head, MERGE, 'pending', 'waiting for a person to merge (merge_mode person)')
            return '#%d ready; waiting for a person to merge' % n
        if not protected and not (
            rules['kind'] in ('plan', 'lessons') and cfg.get('lander') == 'old'
        ):  # own files only
            w.status(head, MERGE, 'pending', ('main protection: ' + '; '.join(prot_bad))[:140])
            return '#%d ready; main protection is incomplete (%s), so the job does not merge' % (n, '; '.join(prot_bad))
        if fetch(root, cfg['main'], pr) != main_sha:  # main moved after grading: compose and grade again
            prev = None
            continue
        if must_update and git(root, 'merge-base', '--is-ancestor', main_sha, head, check=False).returncode != 0:
            # protection requires an up-to-date branch: bring main into it; the new head is gated and graded again,
            # and the approvals of this head carry to it only when the merge was clean and left the PR's diff as it
            # was (carry.carried_from). Turn the setting off to merge as approved.
            not_halted(gh, cfg, root, dry)
            w.do('update #%d from main %s' % (n, main_sha[:12]), gh.update_branch, n, head)
            return '#%d is behind main %s: updated the branch; its new head is graded again' % (n, main_sha[:12])
        # approvals can be dismissed while grading runs: read them again right before merging
        missing = need(carried)
        if missing:
            retract_ready(gh, w, head, me)
            w.status(head, REVIEW, 'pending', '%s needs %s' % (flow.need_code(missing), '; '.join(missing)))
            return '#%d graded; an approval went away: %s' % (n, '; '.join(missing))
        if rules['kind'] == 'lessons' and any(f.startswith(pack.ROOT) for f in files):
            try:
                with composed(root, main_sha, head) as work:  # a pack's servers and profiles are proved only now
                    bad = pack_proof(work, main_sha, cfg)
            except gateprofile.NotRun as e:  # no room now: the same pending state as the grade's own
                w.status(head, graded_under(cfg, pr), 'pending', ('not run: %s' % e)[:140])
                return '#%d not run: %s' % (n, e)
            if bad:  # it does not land, and the owner is told which and why
                w.status(head, GRADER, 'failure', bound(n, main_sha, bad))
                w.comment(n, 'Factory: this pack change did not pass its proof on %s: %s' % (head[:12], safe(bad, 400)))
                return '#%d not landed: %s' % (n, bad)
        if short and not any(
            r.get('commit_id') == head and (r.get('user') or {}).get('login', '').lower() == me.lower()
            for r in gh.reviews(n)
        ):  # GitHub's own protection wants one approving review: the machine gives it for a manifest alone
            not_halted(gh, cfg, root, dry)
            w.do(
                'approve #%d at %s: a small or urgent manifest alone' % (n, head[:12]),
                gh.approve_pr,
                n,
                head,
                'Factory merge job: this pull request holds only the manifest of a small or urgent card.',
            )
        try:
            with composed(root, main_sha, head) as work:  # the tree the job graded, read back after the merge (K1-3)
                # (a fresh composition no command ran in: what binds it to what was graded is `run_cmd`'s check)
                graded_tree = git(work, 'rev-parse', 'HEAD^{tree}').stdout.strip()
        except gateprofile.NotRun as e:  # no room now: nobody's fault, the same pending state as the grade's own
            w.status(head, graded_under(cfg, pr), 'pending', ('not run: %s' % e)[:140])
            return '#%d not run: %s' % (n, e)
        trailers = ['Task: %s' % p for p in closes] + ['Task: %s' % tid]
        title = '%s (#%d)' % (pr.get('title') or tid, n)
        msg = 'Graded on main %s by the factory merge job.\n\n%s' % (main_sha[:12], '\n'.join(trailers))
        not_halted(gh, cfg, root, dry)  # a halt pressed on the page or raised elsewhere is read here
        if not dry:  # written before the merge is asked for: a stop after it landed still owes the tree check
            note_unchecked(root, n, head, graded_tree)
        try:
            done = w.do(
                'squash-merge #%d at %s as %s' % (n, head[:12], ', '.join(trailers)), gh.merge_pr, n, head, title, msg
            )
        except FactoryError as e:
            done = merged_at_head(gh, n, head)  # the reply may have been lost after the merge was made
            if not done:
                if refused_for_sure(e):  # a 4xx: the merge was not made, whatever the read says
                    clear_unchecked(root, n)
                elif done is None:  # GitHub did not say: neither refused nor landed
                    return '#%d landing outcome unknown: %s; the next pass looks again' % (n, e)
                else:  # an error with no answer to it, and the pull request shown open: it may be a read behind
                    return (
                        '#%d merge not confirmed: GitHub answered the merge with an error (%s) and shows the pull '
                        'request open; the next pass looks again' % (n, e)
                    )
                own = need(())
                if carried and own:  # it relied on carried approvals: back to review for approvals of this head
                    w.status(head, MERGE, 'failure', (flow.CARRY_REFUSED + 'GitHub refused the merge: %s' % e)[:140])
                    w.status(head, REVIEW, 'pending', '%s needs %s' % (flow.need_code(own), '; '.join(own)))
                    return '#%d merge refused by GitHub with approvals of an earlier head; this head needs %s' % (
                        n,
                        '; '.join(own),
                    )
                return '#%d merge refused by GitHub: %s' % (n, e)
        if not dry:
            bad = tree_problem(root, cfg['main'], (done or {}).get('sha'), graded_tree)
            clear_unchecked(root, n)  # made, whatever it found
            if bad:
                return halt_for_tree(gh, cfg, root, w, n, bad)
        for rec in given:  # the owner's decision is acted on: marked once, so it acts once
            if ledger and not dry:
                ledger.mark(rec)
        for pid in fails:  # a parent task complete by its children whose accept fails on main: one card to fix it
            title = 'Fix: parent task %s does not pass its accept' % pid
            if not any(i.get('title') == title for i in gh.issues(cfg['label'])):
                body = (
                    '## Goal\nTask %s is complete (its last child %s landed) but its accept fails on main.\n\n'
                    '## Acceptance\n- `%s` passes on main\n\nParent: %s\n' % (pid, tid, manifests[pid]['accept'], pid)
                )
                w.do('open fix task for %s' % pid, gh.create_issue, title, body, [cfg['label']])
        return '#%d merged: %s' % (n, ', '.join(trailers))
    return '#%d main kept moving; trying again next pass' % n


def merged_at_head(gh, n, head):
    """What a merge of #n at `head` made when GitHub says it landed, whatever the reply to the request said (a lost
    reply: the change is on main and the job was told it failed). Three answers: the merge (it landed), False (GitHub
    says it did not) and None (GitHub could not be asked: unknown, never "refused")."""
    try:
        pr = gh.pr(n)
    except FactoryError:
        return None
    ok = pr.get('merged_at') and (pr.get('head') or {}).get('sha') == head
    return {'merged': True, 'sha': pr.get('merge_commit_sha')} if ok else False


def halt_for_tree(gh, cfg, root, w, n, bad):
    """Stop every merge after a landing whose tree was not the graded one, say so on GitHub, and the pass's line."""
    why = '#%d: %s' % (n, bad)
    merge_halt_file(root).parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(merge_halt_file(root), why + '\n')
    halts.sync(gh, cfg, root)  # and the mark on GitHub, at once
    w.comment(
        n,
        'Factory: '
        + say(
            'A change landed and what reached main was not what had been checked',
            'The merge job stopped itself and nothing else lands',
            'Start landing again from the page once someone has looked at main',
        ),
        halted_note=True,  # the one write a halt lets out: it says the factory is halted
    )
    return '#%d merged, then HALTED: %s' % (n, bad)


UNCHECKED = '.factory/landing-unchecked'
OWED_PASSES = 10  # passes an owed check is kept while GitHub does not say, before it is given up and said


def unchecked_dir(root):
    return Path(root) / UNCHECKED


def note_unchecked(root, n, head, tree, passes=0):
    """The tree check owed for a merge about to be asked for (what reached main against what was graded) is written
    down first, never through a link, and removed once it is made: a stop or a lost reply in between leaves it for the
    next pass. It is on this computer only; a second computer running the job does not see it."""
    unchecked_dir(root).mkdir(parents=True, exist_ok=True)
    tree_write(root, '%s/%d.json' % (UNCHECKED, n), json.dumps({'head': head, 'tree': tree, 'passes': passes}))


def clear_unchecked(root, n):
    (unchecked_dir(root) / ('%d.json' % n)).unlink(missing_ok=True)


def refused_for_sure(error):
    """True when the answer to a merge is a 4xx: GitHub refused it, whatever a later read says. A 5xx, a timeout or no
    status says nothing of whether it was made."""
    raw = str(getattr(error, 'detail', '') or error).strip()  # the tool's own text, kept on the error
    got = re.match(r'HTTP (\d{3})\b', raw) or re.search(
        r'\(HTTP (\d{3})\)\s*\Z', raw
    )  # the one it starts with, else ends with
    return bool(got) and got.group(1)[0] == '4'


def owed_tree_checks(gh, cfg, root, w):
    """The pass's lines for the tree checks owed (`note_unchecked`). A pull request that landed is checked, once. One
    GitHub shows still open is graded again, so its note is dropped. One GitHub could not be asked about stays owed, for
    any length of outage. One it answers "not merged" and does not show open (a read behind the write) stays owed for
    up to OWED_PASSES such answers, then is given up, said on the pull request with what to check. A note that cannot be
    read is kept and said."""
    out, open_now = [], None
    for f in sorted(unchecked_dir(root).glob('*.json')):
        try:
            n, rec = int(f.stem), json.loads(tree_read(root, '%s/%s' % (UNCHECKED, f.name)))
        except (OSError, ValueError, FactoryError):
            out.append('%s: an owed tree check could not be read; it stays until a person looks' % f.name)
            continue
        done = merged_at_head(gh, n, rec.get('head'))
        if done:
            bad = tree_problem(root, cfg['main'], done.get('sha'), rec.get('tree'))
            clear_unchecked(root, n)
            out.append(halt_for_tree(gh, cfg, root, w, n, bad) if bad else '#%d landed; its tree is the graded one' % n)
            continue
        if done is None:  # GitHub could not be asked: that is no evidence, in any number of passes
            continue
        open_now = {p['number'] for p in gh.open_prs()} if open_now is None else open_now
        if n in open_now:  # it did not land: it is graded again
            clear_unchecked(root, n)
        elif rec.get('passes', 0) + 1 >= OWED_PASSES:
            said = (
                '#%d may have landed, and GitHub did not say in %d passes: check that the tree of main is the '
                'graded one (`git rev-parse origin/main^{tree}` against %s); if they differ, stop landing with '
                '`factory halt`; the kit gave up its own check' % (n, OWED_PASSES, rec.get('tree'))
            )
            try:
                w.comment(n, 'Factory: ' + said)
            except FactoryError:  # not said where the owner reads: the note stays, and the next pass says it again
                out.append(said + ' (it could not be posted on the pull request; the note stays)')
                continue
            clear_unchecked(root, n)
            out.append(said)
        else:
            note_unchecked(root, n, rec.get('head'), rec.get('tree'), rec.get('passes', 0) + 1)
    return out


def tree_problem(root, main, sha, graded_tree):
    """Why the commit a merge made on main is not the composed tree the job graded, or '' when it is."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main), check=False)
    sha = sha or git(root, 'rev-parse', 'refs/remotes/origin/' + main).stdout.strip()
    r = git(root, 'rev-parse', '--verify', '-q', sha + '^{tree}', check=False)
    if r.returncode != 0:
        return 'cannot read the merge commit %s to compare its tree with the graded one' % sha[:12]
    if r.stdout.strip() != graded_tree:
        return (
            'main %s has tree %s, but the job graded tree %s; a person checks main, then runs `factory merge-job '
            '--clear`' % (sha[:12], r.stdout.strip()[:12], graded_tree[:12])
        )
    return ''


@one_pass
def pass_once(gh, cfg, root, dry=False, out=print, only=None):
    why = merge_halted(root)
    if why:  # K1-3: a merge whose tree differed from the graded one stops every merge until a person clears it
        return ['merge job HALTED, nothing merged: %s' % why]
    lines = [] if dry else owed_tree_checks(gh, cfg, root, Writer(gh, dry, out, root))
    if lines and (why := merge_halted(root)):  # a landing owed its check was not the graded tree
        return lines + ['merge job HALTED, nothing merged: %s' % why]
    for pr in sorted(gh.open_prs(), key=lambda p: p['number']):
        if only is not None and pr['number'] not in only:
            continue
        HERE.update(say=out, n=pr['number'])  # a long step of this change tells the owner where it is
        try:
            lines.append(process(gh, cfg, root, pr, dry=dry, out=out))
        except HaltedBefore as e:  # typed while it was graded: nothing was written for it, and it is as it was
            lines.append(
                '#%d halted before landing: %s; it lands in the pass after the halt is lifted' % (pr['number'], e)
            )
        except Exception as e:  # one PR's unexpected error never stops the pass over the others
            lines.append('#%d error: %s: %s' % (pr['number'], type(e).__name__, e))
        finally:
            HERE.update(say=None, n='')
            why = merge_halted(root)
            if not dry:
                withdraw_label(gh, cfg, pr, out, root)
        why = why or landing_stop(root)
        if why:  # a halt set by this PR (or by anyone meanwhile) stops this pass too, not only the next one
            lines.append('merge job HALTED, the rest of this pass is not processed: %s' % why)
            break
    return lines


LANDER_LOCK = 'lander.lock'  # one lock for everything that grades or lands: two machine passes never overlap


def deploy_check(gh, root, main, sha):
    """A deploy may run only for a commit on protected main. Notes, files and flags grant nothing."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main))
    r = git(root, 'rev-parse', '--verify', '-q', sha + '^{commit}', check=False)
    if r.returncode != 0:
        raise FactoryError('%s is not a commit here' % sha)
    full = r.stdout.strip()
    if git(root, 'merge-base', '--is-ancestor', full, 'refs/remotes/origin/' + main, check=False).returncode != 0:
        raise FactoryError('%s is not on origin/%s: deploy only from main' % (full[:12], main))
    if gh is None or gh.protection(main) is None:
        raise FactoryError('%s is not protected (or protection cannot be read): deploy only from protected main' % main)
    return full


# --- one pass of the checks machine (`factory machine --once`)

MAIN = 'factory/main'


def result_of(line):
    """passed, failed, or not run (with the reason): what one change's line from `process` comes to. Landed is `passed:
    landed on main`; graded and needing an approval is `passed: waiting for approvals`; a merge GitHub refused is `not
    run`."""
    if ' not run: ' in line:
        return 'not run: ' + line.split(' not run: ', 1)[1]
    if 'merged, then HALTED' in line:
        return 'passed: landed, then halted (%s)' % line.split('HALTED:', 1)[-1].strip()
    if ' merged:' in line:
        return 'passed: landed on main'
    if 'graded; waiting for approvals' in line or 'an approval went away' in line:
        return 'passed: waiting for approvals'
    if ' ready; ' in line:
        return 'passed: ready, ' + line.split(' ready; ', 1)[1]
    if 'merge refused by GitHub' in line:
        return 'not run: ' + line.split(' ', 1)[-1]
    if any(x in line for x in (' grade failed', ' refused', ' already failed')):
        return 'failed'
    return 'not run: ' + line.split(' ', 1)[-1]


READY_MARKS = ('ready; lands after the cut-over', 'held: ', 'handed to the old queue')  # of an approved change
RETRACTED = 'waiting for approvals: an approval was withdrawn'
WOULD_FAIL = 'waiting: it would fail now (see factory/observe)'  # the approvals stand


def retract_ready(gh, w, head, me, why=RETRACTED):
    """What said the change was ready (or held, approved) says why it waits: an approval went, or it would fail."""
    mark = my_status(gh, head, MERGE, me)
    if mark and (mark.get('description') or '').startswith(READY_MARKS):
        w.status(head, MERGE, 'pending', why)
        if why == RETRACTED and (my_status(gh, head, REVIEW, me) or {}).get('state') == 'success':
            w.status(head, REVIEW, 'pending', why)  # the approval mark goes with the approval, not with a failure


def post_once(gh, w, sha, ctx, state, text, me):
    """Post a status unless this account already holds exactly it on that commit."""
    prev = my_status(gh, sha, ctx, me)
    if not (prev and prev.get('state') == state and prev.get('description') == text[:140]):
        w.status(sha, ctx, state, text[:140])


def scan_found(cfg, root, head):
    """What the privacy scan finds in the lines this head adds to main, redacted: '' when it finds nothing."""
    hits = leaks.scan_diff('refs/remotes/origin/' + cfg['main'], head, root)[1]
    return '; '.join('%s %s' % (k, leaks.redact((k, v))) for k, v in hits)


def scan_reason(cfg, root, head, reason):
    """What an observation says: a secret in the change first (a refusal too), else `reason`."""
    try:
        found = scan_found(cfg, root, head)
    except FactoryError:
        return reason  # the change cannot be read here: the failure it already has stands
    return 'privacy scan: ' + found if found else reason


def machine_gates(gh, cfg, root, w, head, main_sha, reason, me):
    """`checks_on: machine`: the scan of the change and the tests, posted under the machine's identity on the exact
    head. The tests are the grade just made (never run twice); a scan hit fails the change. Returns the reason."""
    scan = scan_found(cfg, root, head)
    post_once(gh, w, head, 'factory/scan', 'failure' if scan else 'success', scan or 'no leaks in the change', me)
    why = reason or ('privacy scan: ' + scan if scan else '')
    post_once(
        gh, w, head, 'factory/test', 'failure' if why else 'success', why or 'passed on main %s' % main_sha[:12], me
    )
    return why


def main_is_red(gh, cfg, root, main_sha, me, w):
    """'' when main alone passes its tests, else why not. A failing version is tested once more on a later pass; a
    second failure keeps it red until main moves. The results are statuses on that commit."""
    prev = my_status(gh, main_sha, MAIN, me)
    desc = (prev or {}).get('description') or ''
    if prev and prev.get('state') == 'success':
        return '', desc if desc.startswith('main is unstable') else ''
    if prev and prev.get('state') == 'failure' and 'attempt 2' in desc:
        return desc, ''
    attempt = 2 if prev and prev.get('state') == 'failure' else 1
    log = []
    try:
        with graded_tree(root, main_sha, main_sha, cfg) as work:
            why = grade(
                work,
                main_sha,
                {'id': 'main', 'kind': 'main', 'target': 'main', 'accept': ''},
                tasks.manifests_at(root, main_sha),
                tasks.landed(root, main_sha),
                cfg,
                log,
            )
    except gateprofile.NotRun as e:  # the servers did not start: main was not tested, which is not the same as red
        w.status(main_sha, MAIN, 'pending', ('main %s not tested: %s' % (main_sha[:12], e))[:140])
        return '', ''
    except Refusal as e:  # a command of main's own test moved the tree or git's settings: main is red, with the words
        why = str(e)
    if why:
        w.status(main_sha, MAIN, 'failure', ('main %s attempt %d failed: %s' % (main_sha[:12], attempt, why))[:140])
        return 'main red (%s)' % why, ''
    text = 'main passes' if attempt == 1 else 'main is unstable: failed once, passed once at %s' % main_sha[:12]
    w.status(main_sha, MAIN, 'success', text)
    return '', text if attempt == 2 else ''


def repairs_main(gh, cfg, pr):
    """True when this pull request is for the card the machine itself opened to make a red main green (`Fixes: main`,
    written by the machine's account), its spec (`<n>.s`) or its build (`<n>`): the changes graded and landed while
    main is red."""
    ids = tasks.TASK_LINE.findall(pr.get('body') or '')
    card = re.fullmatch(r'(\d+)(\.s)?', ids[0]) if len(ids) == 1 else None
    if not card:
        return False
    try:
        issue = gh.issue(int(card.group(1)))
    except (FactoryError, KeyError):
        return False
    return selfreport.is_machine_card(gh, issue, cfg, gh.comments(issue['number'])) and bool(
        flow.MAIN_FIX.search(issue.get('body') or '')
    )


def machine_once(gh, cfg, root, dry=False, out=print):
    """One pass of the checks machine (below); a halt that stands when it is about to write ends it quietly."""
    try:
        return _machine_pass(gh, cfg, root, dry, out)
    except HaltedBefore as e:  # nothing more was written: not an error, and the loop idles till the halt is lifted
        out('halted, nothing written (%s)' % e)
        return Pass()


@one_pass
@kept
def _machine_pass(gh, cfg, root, dry=False, out=print):
    """One pass (`_machine_once`), in which the owner's approval_sync runs once: its first call, for every card."""
    approvals.PASS = {}
    try:
        if not dry and root and (why := halts.hold_lander(cfg, root)):  # one lander at a time, on any computer
            out('merge job: ' + why)
            return [why]
        return _machine_once(halts.fenced(gh, cfg, root, halts.LANDER) if not dry else gh, cfg, root, dry, out)
    finally:
        approvals.PASS = None
        if not dry and root:
            with contextlib.suppress(Exception):
                halts.release_claim(root, cfg, '', halts.LANDER)


def _machine_once(gh, cfg, root, dry=False, out=print):
    """One pass: fetch; test main alone once per version (a red main fails no change: each is "not run: main red");
    grade each open change on its exact head in a clean checkout, land what is approved, refresh the page."""
    from adoption import adopt
    from inbox import propose as inbox_propose
    from infra import run as infra_run
    from reporting import heartbeat, summary

    from . import decisions, fullrun, page, queue, release
    from .runner import Lock

    with Lock(root, LANDER_LOCK):
        del ACTIVITY[:]
        errors, opened, released = [], False, []
        git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2))
        try:
            ruled = rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)
        except FactoryError as e:  # the settings on main are refused: the page says so before the pass stops
            for pr in [] if dry else gh.open_prs():  # a stopped pass hands no stale head to the old queue either
                withdraw_label(gh, cfg, pr, out, root)
            if not dry:
                page.post_stopped(root, cfg, gh, str(e), out=out)
            raise
        cfg = dict(ruled, _wrapper=wrapper_from_env())
        if not dry and (
            why := accounts.start(cfg, root, True)
        ):  # two accounts: the landing key is tried before it lands
            raise SettingsRefused(why)
        from adoption import cutover

        if not dry and cutover.under_way(gh, cfg, root):
            cutover.own_label_off(gh, cfg, root)  # the factory holds its own changes while the cut-over goes on
        for line in [] if dry else cutover.regressions(gh, cfg, root):  # every pass until the cut-over ends
            out(line)
        everyone = sorted(gh.open_prs(), key=lambda p: p['number'])
        w, me = Writer(gh, dry, out, root), gh.login()
        asked = [p for p in everyone if adopt.created_by_factory(p, cfg, me, gh)]  # only what the factory created
        for pr in [] if dry else asked:  # a halted, stopped or red pass hands no stale head to the old queue either
            withdraw_label(gh, cfg, pr, out, root)
        main_sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
        try:
            halts.sync(gh, cfg, root)  # a halt GitHub knows is a halt here, whatever the files say
        except FactoryError as e:
            stop = 'the halts on GitHub cannot be read (%s)' % e
        else:
            stop = merge_halted(root) and 'the merge job is halted'
        stop = stop or wrapper_missing(cfg)
        orphans = hidden_orphans(cfg, tasks.manifests_at(root, main_sha), tasks.landed(root, main_sha))
        for name in orphans:
            out('hidden checks: the folder %s matches no task' % name)
        held = release.paused(gh, cfg, root)  # a failed staging pauses landings until a version verifies;
        # main is still tested while paused, so a version that fails its own tests is never the one staged to end it
        if not dry:  # the owner's choices: on parked cards (written to them for the runner) and on a halt
            try:
                decided = decisions.apply(gh, cfg, root, out=out)
            except (FactoryError, OSError) as e:
                out('decisions: %s' % e)
                errors.append('decisions: %s' % e)
            else:
                ACTIVITY.extend(decided)
        red, unstable = ('', '') if stop else main_is_red(gh, cfg, root, main_sha, me, w)
        repair = (red or held) and not stop  # a red main or a failed staging: only the machine's own card lands
        stop = stop or held
        if red and not dry and 'attempt 2' in ((my_status(gh, main_sha, MAIN, me) or {}).get('description') or ''):
            selfreport.main_red(gh, cfg, root, main_sha, red)  # red twice: the machine opens its own urgent card
        results = {}
        if red or repair:
            fixers = {pr['number'] for pr in asked if repairs_main(gh, cfg, pr)}
            for pr in [p for p in asked if p['number'] not in fixers and red]:
                head, text = pr['head']['sha'], 'not run: main red (main %s)' % main_sha[:12]
                where = graded_under(cfg, pr)
                prev = my_status(gh, head, where, me)
                if not (prev and prev.get('state') == 'pending' and prev.get('description') == text):
                    w.status(head, where, 'pending', text)
                results[pr['number']] = 'not run: main red'
            if fixers and repair:  # the machine's own card for the red main is graded and landed: nothing else is
                for line in pass_once(gh, cfg, root, dry=dry, out=out, only=fixers):
                    m = re.match(r'#(\d+) ', line)
                    if m:
                        results[int(m.group(1))] = result_of(line)
        elif not stop:
            if not dry:
                try:
                    fullrun.keep(gh, cfg, root, main_sha, w)  # when it is due: everything on main's tip
                except (FactoryError, OSError, Refusal) as e:
                    out('full run: %s' % e)
                try:  # once per wave, with main green: does the gate catch one planted fault?
                    hidden.prove_waves(root, cfg, main_sha, out=out)
                except (FactoryError, OSError, Refusal) as e:
                    out('hidden checks: planted fault not run: %s' % e)
            for line in pass_once(gh, cfg, root, dry=dry, out=out):
                m = re.match(r'#(\d+) ', line)
                if m:
                    results[int(m.group(1))] = result_of(line)
        lines = [
            '#%d %s' % (pr['number'], results.get(pr['number']) or 'not run: ' + (stop or 'not reached'))
            for pr in asked
        ] + ['#%d not run: %s' % (p['number'], not_run_words(p)) for p in everyone if p not in asked]
        if not stop and not dry:
            try:
                made = queue.run(root, cfg, gh, out=out)  # after landing: what just landed may free the next task
                opened = any('opened card' in x for x in made or [])
            except FactoryError as e:
                out('queue: %s' % e)
                errors.append('queue: %s' % e)
        if not dry and not halts.agents_held(cfg, root):  # a pause or a halt starts no model run, this one included
            inbox_propose.pass_once(gh, cfg, root, out=out)
        held = not dry and not merge_halted(root) and infra_run.pass_once(gh, cfg, root, out=out)  # an owner's hold
        # a halt, or a wrapper the one rule asks for and lacks, stops staging and promotion too (as for grading)
        why = wrapper_missing(cfg)
        if not dry and not merge_halted(root) and not why and not held:
            try:
                released = release.pass_once(gh, cfg, root, out=out)  # stage the newest version, act on records
            except (FactoryError, OSError) as e:
                out('release: %s' % e)
                errors.append('release: %s' % e)
        elif why and not dry:
            out('release: not run: %s' % why)
        if not dry and not merge_halted(root):  # a wave's goal checked on what was delivered: never in the queue's pass
            try:
                goal_pass.pass_once(gh, cfg, root, out=out)
            except (FactoryError, OSError) as e:
                out('goal check: %s' % e)
        if not dry:
            heartbeat.beat(gh, cfg, root, 'machine')
        try:
            page.post(
                root,
                cfg,
                gh,
                out=out,
                notes=([unstable] if unstable else [])
                + hidden.notes(root)
                + ['hidden checks: the folder %s matches no task' % n for n in orphans]
                + [
                    pagewords.RECORDS_NOTE % x.split('approval_sync failed', 1)[1][:200]
                    for x in lines
                    if 'approval_sync failed' in x
                ][:1]
                + approvals.NOTES[:1],
            )
        except (FactoryError, OSError) as e:  # the results above still stand
            lines.append('page not written: %s' % e)
            errors.append('page not written: %s' % e)
        if cfg.get('summary_cmd') and not dry:  # the daily message: once a day, only when something changed
            try:
                summary.run(root, cfg, gh, out=out)
            except FactoryError as e:
                out('summary: %s' % e)
                errors.append('summary: %s' % e)
        result = Pass(lines)
        result.acted, result.errors = bool(ACTIVITY or opened or released), tuple(errors)
        return result
