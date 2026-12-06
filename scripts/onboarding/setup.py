"""init (config, card template, ignore lines, labels), doctor (is every role able to act as its account?) and
protect (branch protection so only a person merges, after checks and an approving review of the last push)."""

import json
import os
import re
import shutil
import sys  # noqa: F401  (tests patch `setup.sys.platform`)
import time
from pathlib import Path

from adoption import oldfiles, toolprofile
from chatstart import credwords, filesafe
from chatstart.setuplines import (  # noqa: F401  (their home: the sentences `doctor` says of a tool and a job)
    docker_on_a_mac_line,
    hook_blocks_seen,
    hookless_sign_in_lines,
    job_lines,
    protect_refused,
    runtime_line,
    scanner_line,
)
from freshstart import account as accounts_table
from freshstart import hookprobe
from freshstart import repo as repo_words
from freshstart.account import signed_in
from freshstart.repo import detect_repo, repo_address_problems
from freshstart.signscan import waiting
from infra import steps
from management import copyroom, hookcanary
from modelchoice import words as modelwords
from projectasks import personal, projectqs
from protection.steps import PROPOSAL, existing_protection, owners_file_proposal, push_note  # noqa: F401
from readers.workflows import (  # noqa: F401
    CRON,
    cron_runs_per_month,
    push_workflows,
    scheduled_workflows,
    timed_mergers,
)
from reporting import accessline, placement
from rerun import doctor as rerundoctor
from setupguard import guard
from teampack import profilesays

from sfk import accounts, adapters, agents, flow, gateprofile, relay, sandbox, services, words
from sfk.common import (
    DEFAULTS,
    ROLES,
    FactoryError,
    config_path,
    config_problems,
    git,
    kind_problems,
    maker,
    origin_head,
    project_root,
    run,
)
from sfk.github import NO_PROTECTION, GitHub
from sfk.mergejob import MAIN_LINK, lander_on_main, protection, protection_blocks, protection_problems
from sfk.plan import IGNORE, case_note

from . import hiddenwords, install, steady
from .publish import BRANCH, LABELS

KIT = Path(__file__).resolve().parent.parent.parent


def origin_is_folder(root):
    """True for a project whose origin is a folder on this computer (a trial): its settings say so (`local_origin`)."""
    return os.path.isdir(run(['git', '-C', str(root), 'remote', 'get-url', 'origin']).stdout.strip())


def require_main_branch(root, cfg):
    """Say, once and in plain words, that the branch the settings call main does not exist in this repository: the
    kit reads main everywhere, and without this each command blamed something else (the map, the plan). A repository
    with no `origin` is left alone."""
    ref = 'refs/remotes/origin/' + cfg['main']
    found = lambda: git(root, 'rev-parse', '--verify', '-q', ref, check=False).returncode == 0  # noqa: E731
    if found() or not git(root, 'remote', check=False).stdout.strip():
        return
    reached = git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (cfg['main'], ref), check=False).returncode == 0
    if not found():
        own = origin_head(root)
        raise FactoryError(
            words.say(
                'The settings name "%s" as the branch your team merges into, and this repository has no branch of that '
                'name%s%s'
                % (
                    cfg['main'],
                    ' (its default branch is "%s")' % own if own else '',
                    '' if reached else ', or origin could not be reached just now',
                ),
                'The factory reads that branch for the plan and every check, so nothing can be judged without it',
                'Run set-up again: it finds the branch your repository uses as its default and records it',
            )
        )


def detect_main(root):
    """The branch origin calls its default ('' when it does not say): what set-up writes as `main` when it is not the
    kit's own default."""
    return origin_head(root)


CARD_TEMPLATE = '.github/ISSUE_TEMPLATE/factory-card.md'


def card_template(label=''):
    """The issue template for a card, applying `label` (the one set-up chose) in place of the kit's own."""
    tpl = KIT / 'templates' / 'card.md'
    if not tpl.is_file():
        raise FactoryError('the kit is incomplete: %s is missing; reinstall the kit' % tpl.relative_to(KIT))
    text = tpl.read_text(encoding='utf-8')
    return text.replace('labels: factory\n', 'labels: %s\n' % label, 1) if label else text


def plan_init(root):
    root = Path(root)
    steps = []
    cfg = config_path(root)
    if not cfg.exists():
        body = {'repo': detect_repo(root), 'accounts': DEFAULTS['accounts'], 'models': DEFAULTS['models']}
        steps.append((cfg, json.dumps(body, indent=2) + '\n'))
    if not (root / CARD_TEMPLATE).exists():
        try:
            label = json.loads(cfg.read_text(encoding='utf-8')).get('label', '')
        except (OSError, ValueError, AttributeError):
            label = ''
        steps.append((root / CARD_TEMPLATE, card_template(label)))
    gi = ignore_text(root)
    if gi:
        steps.append((root / '.gitignore', gi[0]))
    return steps


def ignore_text(root):
    """(new text, old text) of the .gitignore with the factory's own lines added; () when they are all there."""
    gi = Path(root) / '.gitignore'
    text = gi.read_text(encoding='utf-8') if gi.exists() else ''
    missing = [x for x in IGNORE if x not in text.splitlines()]
    return (
        (text + ('' if not text or text.endswith('\n') else '\n') + '\n'.join(missing) + '\n', text) if missing else ()
    )


def init(root, apply=False, labels=False, out=print):
    repo_words.init_stop(root, apply or labels, out)
    steps = plan_init(root)
    for path, _ in steps:
        out('%s %s' % ('write' if apply else 'would write', os.path.relpath(str(path), str(root))))
    if apply:
        [filesafe.check(root, path) for path, _ in steps]  # every file is looked at before the first is written
        for path, text in steps:
            filesafe.put(root, path, text)
    if labels:
        from sfk.common import load_config

        cfg = load_config(root)
        gh = GitHub(cfg['repo'], cfg['tokens'].get('runner', ''))
        for name, color, desc in LABELS + [(r, 'd93f0b', 'needs a second reviewer') for r in cfg['risk_labels']]:
            out('%s label %s' % ('create' if apply else 'would create', name))
            if apply:
                gh.create_label(name, color, desc)
    if not apply:
        out('dry run: add --apply to write')
    return steps


def risky_review_rule(cfg):
    """One line for `doctor`: which rule gives a risky card its two looks, or that it would be refused."""
    if (cfg['accounts'].get('reviewer2') or '').strip():
        return "ok      risky cards: two reviewer accounts (the second is the planning side's review)"
    if flow.two_families(cfg):
        return 'ok      risky cards: one reviewer account, a check and a review from two different model families'
    return 'NOTE    risky cards are refused: ' + flow.ONE_ACCOUNT_REFUSED


def hidden_checks_warnings(cfg):
    """Hidden checks are only hidden from agents that cannot reach the folder: on the checks machine."""
    if cfg.get('hidden_checks_dir') and cfg.get('checks_on') != 'machine':
        return [
            'WARNING hidden checks are only hidden when the checks run on the machine '
            '(run set-up again and choose the cloud for the checks); '
            'on this computer anyone who can run commands as this user can read the folder'
        ]
    return []


TIMERS_SHOWN = 5


def timer_problems(root, out, adopted=False):
    """One problem for each timer in the repository's workflows, said in words with its monthly cost. In a project
    being adopted the timers are its own: told once as information with their count (the first few with their cost),
    and no problem of the factory's. Returns the number of problems."""
    found = scheduled_workflows(root) if root else []
    if adopted and found:
        n = len(found)
        out(
            'info    '
            + words.say(
                'The project has %d workflow%s that run%s on a timer of its own' % (n, 's'[: n != 1], 's'[: n == 1]),
                'They are billed whether or not there is anything to do, and they can run beside the one merge job',
                'Nothing to do to run the factory; its cut-over waits until each is removed or listed (timers_checked)',
            )
        )
    for name, cron, runs in found[: TIMERS_SHOWN if adopted else None]:
        cost = (
            'about {:,} runs a month, at least {:,} Actions minutes'.format(runs, runs)
            if runs is not None
            else 'what it costs a month cannot be worked out'
        )
        if adopted:
            out('info    the workflow %s may run on a timer (%s): %s' % (name, cron, cost))
            continue
        out(
            words.problem(
                'The workflow %s may run on a timer (%s): %s' % (name, cron, cost),
                'It is billed whether or not there is anything to do, and it can run beside the one merge job',
                'Take the schedule out of the workflow, or run it by hand when needed',
            )
        )
    if adopted and len(found) > TIMERS_SHOWN:
        out('info    and %d more workflows run on timers' % (len(found) - TIMERS_SHOWN))
    return 0 if adopted else len(found)


# What a correct set-up has not done yet when `doctor` runs at its end: each is a step it printed, not a problem the
# owner should act on this minute. The same lines are problems in every later run.
NOT_YET = (
    'The token for the ',
    'The token of the account that lands work',
    'Branch protection on ',
    'Branch protection is not as the factory needs it',  # the settings pull request is merged first
    'The owners file is not as the factory needs it',
    'Outside services are named but no command',  # the secrets are stored by the owner, as set-up said
)


OLD_FILE_ON_MAIN = (
    'PROBLEM the settings on main cannot be read'  # an older file, which the settings pull request replaces
)
MERGE_REPLACES = (
    'Merge the settings pull request set-up names above, which replaces that file, then pull main (if you did not send '
    'it, run set-up again and say yes)'
)
PROTECT_AFTER = 'merge the settings pull request and pull main, then run protect --apply'  # protect reads main's own


def summary_lines(lines, count):
    """Three plain sentences that open what doctor prints: how many problems, the first of them, and how to read the
    rest."""
    return [
        'Doctor found %s.' % ('nothing that needs you' if not count else '%d problem%s' % (count, 's' * (count != 1))),
        'Deal with them in the order they are listed: the first line that begins with PROBLEM comes first.'
        if count
        else 'Nothing here is waiting for you.',
        'A line that begins with PROBLEM says what to do; the other lines only say what is so.',
    ]


def doctor(cfg, out=print, root=None, just_set_up=False):
    """What a person runs: the summary first, then every line (a caller that gives its own `out` gets the lines only).
    Returns the number of problems."""
    if out is not print:
        return doctor_lines(cfg, out, root, just_set_up)
    got = []
    count = doctor_lines(cfg, got.append, root, just_set_up)
    for line in (summary_lines(got, count) if len(got) > 6 else []) + got:  # a short answer needs no summary
        print(line)
    return count


def doctor_lines(cfg, out=print, root=None, just_set_up=False):
    """`_doctor_lines`, with a line of progress on stderr when a step takes long: what doctor is doing is said."""
    with steady.working('doctor', 'still reading the project', root) as step:
        return _doctor_lines(cfg, out, root, just_set_up, step)


def _doctor_lines(cfg, out, root, just_set_up, step):
    """Returns the number of problems: the timers in the workflows, and what `check_setup` finds. At the end of
    set-up (`just_set_up`) a line for a step set-up has just told the owner to take is a note, not a problem. The source
    files no test gate guards are listed as notes (information: they count for nothing here)."""
    from chatstart import endings, setupsays
    from freshstart import duties
    from freshstart import repo as repo_words
    from reporting import gitfolder, pagesays

    from sfk import gates

    if hazard := setupsays.hazard(cfg.get('deploy_goes_live'), []):  # the first line: what a merge here may set off
        out('note    ' + hazard)
    step.now('looking through the files for what could put the project live (still going)')
    for line in repo_words.partly_read(cfg, root):  # a "no" that stands as the owner's own check (scan cut)
        out('note    ' + line)
    for line in duties.page_lines(root, cfg):  # what staying in place with the old way still asks of the owner
        out('note    ' + line)
    list(
        map(out, ('note    ' + x for x in pagesays.older_records(root, cfg) if root is not None))
    )  # labels not checked
    list(map(out, endings.accepted_notes(cfg.get('gates_unproven_ok'))))  # a gate the owner accepted as not proven
    step.now('listing the source files no test gate guards (still going)')
    for f in gates.uncovered(root, cfg) if root is not None else ():
        out('note    not covered by any test gate: %s' % f)
    if root is not None and (note := case_note(root)):  # the project's own names that clash by case
        out('note    ' + note)
    wide = 0
    for line in gitfolder.notes(root, cfg=cfg) if root is not None else ():  # what could run code or redirect git
        out(line)
        wide += line.startswith('PROBLEM ')
    step.now('weighing the disk against the project (still going)')
    list(map(out, copyroom.doctor_lines(cfg, root) if root is not None else ()))  # the disk, against the project
    wide += oldfiles.say(cfg, root, out) + credwords.records_gone(cfg, root, out)  # old files; a lost records folder
    if root is not None and (why := guard.unfinished(root)):  # a set-up that was killed part way
        out('PROBLEM ' + why)
        wide += 1
    step.now('checking the set-up itself, with a map of the code (still going)')
    if not just_set_up:
        return wide + timer_problems(root, out, cfg.get('project') == 'existing') + check_setup(cfg, out, root)
    waiting = []

    def say(line):
        old_file = line.startswith(OLD_FILE_ON_MAIN) and ' is not a setting the kit knows' in line
        if (
            line.startswith('PROBLEM ' + NOT_YET[0])
            or any(line.startswith('PROBLEM ' + x) for x in NOT_YET[1:])
            or old_file
        ):
            waiting.append(line)
            out(
                'to do   '
                + line[len('PROBLEM ') :]
                .replace('run protect --apply', PROTECT_AFTER)
                .replace('Fix the file on main', MERGE_REPLACES)
            )
        else:
            out(line)

    count = timer_problems(root, say, cfg.get('project') == 'existing') + check_setup(cfg, say, root, short=True)
    return count + wide - len(waiting)


NAMED_SHOWN = 5  # files named as not run by an agent that the end of set-up shows by name

OLDEST_GIT, MERGE_GIT = (
    (2, 31),
    (2, 38),
)  # `git rev-parse --path-format=absolute`; `git merge-tree --write-tree` (an approval's carry-over)


def git_line():
    """The doctor line for a git that is too old: a problem under 2.31 (`rev-parse --path-format` fails: a judge's
    snapshot, an agent's start, the code map), a note under 2.38 (a merge of main cannot be shown to have changed
    nothing, so reviews are asked again), else '' (also when the version cannot be told)."""
    said = run(['git', '--version']).stdout
    m = re.search(r'(\d+)\.(\d+)', said)
    have = (int(m.group(1)), int(m.group(2))) if m else None
    if have is None or have >= MERGE_GIT:
        return ''
    if have >= OLDEST_GIT:
        return (
            'info    git is older than %d.%d (%s): an approval is not kept across a merge of main, so a review is '
            'asked again after every merge, and before 2.32 git cannot be kept from reading your own global settings; '
            '`brew install git` or an update fixes it' % (MERGE_GIT + (said.strip(),))
        )
    return words.problem(
        'git is too old for the kit: it needs version %d.%d or newer, and this computer has %s'
        % (OLDEST_GIT + (said.strip(),)),
        'a grade with a judge, the start of an agent and the code map would fail in the middle of a run',
        'Update git (on a Mac: `xcode-select --install` or `brew install git`), then run doctor again',
    )


def outward_links(root):
    """The links (git mode 120000) that main holds whose target leaves the project, by path."""
    found = (x.split(None, 3) for x in git(root, 'ls-files', '-s', check=False).stdout.splitlines())
    return [
        x[3] for x in found if x[0] == '120000' and not Path(root, x[3]).resolve().is_relative_to(Path(root).resolve())
    ]


@waiting
def check_setup(cfg, out=print, root=None, short=False):
    """Every role's token must log in as the account the config names; the rest of what doctor checks."""
    bad = config_problems(cfg, root)
    if kind_problems(cfg, False):  # a setting of the wrong kind: said, and nothing else is run on it
        for line in dict.fromkeys(words.settings_unusable(b) for b in bad):  # one sentence for keys it names together
            out('PROBLEM ' + line)
        return len(bad)
    if cfg.get('approve_url') and not cfg.get('approval_sync'):
        bad.append(
            "the page posts to approve_url, but approval_sync is not set: the owner's presses stay in the cloud and "
            'the machine never reads them'
        )
    if not cfg['accounts'].get('runner'):
        bad.append(
            "the runner's account is not named: the page cannot read what each card waits for, so "
            'it shows nothing about them; run set-up again and name the login the runner acts as'
        )
    for line in dict.fromkeys(words.settings_unusable(b) for b in bad):
        out('PROBLEM ' + line)
    from freshstart import unknown  # at the call: it reads the settings through the core

    for line in unknown.nested(cfg):
        out('info    ' + line)
    if cfg.get('accept_scope') == 'affected':
        out(
            'info    each change runs only the landed tests it reaches (accept_scope: affected); everything runs '
            'on main every %s hours and before a release' % cfg.get('full_run_hours', 24)
        )
    if cfg.get('approval_source') == 'records' and not cfg.get('approval_sync') and cfg.get('checks_on') != 'machine':
        out(
            'info    approval records: kept on this computer only (%s), and lost with it; '
            'run set-up again and turn on the cloud copy of them' % cfg.get('approval_store')
        )
    from sfk import pack

    for sentence in pack.main_problems(root or project_root(), cfg):  # a pack file left out, with its name and why
        out('PROBLEM a file of a pack is not used: ' + sentence)
        bad.append(sentence)
    old_git = git_line()
    if old_git:
        out(old_git)
        bad += [old_git] * old_git.startswith('PROBLEM')
    if not shutil.which('gh'):
        out(
            words.problem(
                'The GitHub command line tool (gh) is not installed on this computer',
                'Nothing here can reach GitHub without it',
                'Install it, then run doctor again',
            )
        )
        return len(bad) + 1
    bad += repo_address_problems(cfg, root or project_root(), out)
    out(risky_review_rule(cfg))
    for warning in hidden_checks_warnings(cfg):
        out(warning)
    folder = hiddenwords.folder_report(cfg)  # the machine's folder of hidden checks: there, and how many it holds
    if folder:
        out(('ok      ' if folder[0] else 'NOTE    ') + folder[1])
    from reporting import codewords

    if code := codewords.one_line(root or project_root(), cfg):
        out(code)
    for m in toolprofile.profile_mismatches(cfg, root or project_root()):
        out('warn    %s, so its acceptance tests would be run the wrong way: ask an engineer which one is right' % m)
    for m in toolprofile.assumptions(cfg, root or project_root()):
        out('warn    %s' % m)
    for link in outward_links(root or project_root()):
        out('PROBLEM ' + MAIN_LINK % link)  # the grade refuses every change of a project whose main holds one
    for sentence in filter(None, (gateprofile.judge_writable(cfg), gateprofile.judge_cannot_import(cfg))):
        out('warn    %s' % sentence)
    if cfg.get('rerun', 'report') != 'off':  # the kit's own run of the tests: tried on a stub of each layout
        for sentence in rerundoctor.problems():
            out('warn    %s' % sentence)
    for name, tools in profilesays.undecided(cfg, root or project_root()):
        out('warn    %s' % profilesays.sentence(name, tools))
    for name, ids in profilesays.unnamed_modules(cfg, root or project_root()):
        out('warn    %s' % profilesays.module_sentence(name, ids))
    from onboarding import wizard

    if unlisted := wizard.unlisted_builds(root or project_root(), cfg):  # a nested build the root build does not list
        out('warn    %s' % wizard.unlisted_sentence(unlisted))
    seen, seen_repo = set(), False
    for _role, (_side, account) in sorted(ROLES.items()):
        want, var = cfg['accounts'].get(account), cfg['tokens'].get(account)
        if not isinstance(want, str) or not want or account in seen:
            continue
        seen.add(account)
        line, got = credwords.check(cfg, account, want, var)  # each cause of a token's failure in its own sentence
        if line:
            bad.append(account)
            out(line)
        else:
            out('ok      %s %s' % (account, got))
            bad += too_much_power(cfg, account, want, var, out)
            if not seen_repo:
                seen_repo = True
                visibility_line(cfg, var, out)
    if line := runner_sign_in(cfg):  # the runner acts with gh's active sign-in when no token is named for it
        out(line)
        bad.append('runner sign-in')
    if why := accounts.start(cfg, root or project_root(), True):  # two accounts: each key's powers are tried here
        out('PROBLEM ' + why)
        bad.append('probes')
    leaks = {}
    for role in sorted(ROLES):
        for found in agents.sign_in_leaks(cfg, role):
            leaks.setdefault(found, []).append(role)
    for found, roles in sorted(leaks.items()):
        bad.append('agent sign-in')
        out(
            words.problem(
                'An agent (%s) could read a GitHub sign-in that is not its own: %s' % (roles[0], found),
                'It could act as another account, and so land or approve work it should not',
                'Remove that sign-in from the folders the agent is given and from its environment, then run '
                'doctor again',
            )
        )
    for side in ('primary', 'secondary'):
        m = cfg['models'].get(side)
        cmd = m.get('command') if isinstance(m, dict) else None
        if not isinstance(cmd, list) or not cmd or not isinstance(cmd[0], str) or not shutil.which(cmd[0]):
            bad.append(side)
            out(
                words.problem(
                    'The %s model tool (%s) is not installed on this computer'
                    % (side, cmd[0] if isinstance(cmd, list) and cmd else cmd),
                    'No agent can work on that side',
                    'Install it or change its command in set-up, then run doctor again',
                )
            )
        else:
            out('ok      %s model (%s) runs %s' % (side, m.get('family'), cmd[0]))
            try:
                adapters.for_model(m)
            except FactoryError as e:  # an unknown runtime or a missing prompt placeholder fails at launch: say so now
                bad.append(side + ' runtime')
                out(
                    words.problem(
                        'The %s model tool cannot be started: %s' % (side, e),
                        'No agent can work on that side',
                        'Run set-up again and answer for that model tool, then run doctor again',
                    )
                )
            else:
                out(
                    'info    '
                    + runtime_line(
                        side,
                        m,
                        hook_blocks_seen(root or project_root()),
                        hookcanary.silent_runs(root or project_root()),
                        hookcanary.in_box(cfg),
                    )
                )
                if not signed_in(cfg, side, m, out):
                    bad.append(side + ' sign-in')
    from chatstart import arrangement, family, precheck  # at the call: chatstart reads this module

    if any(isinstance(m, dict) and m.get('family') == 'claude' for m in cfg['models'].values()):
        if why := hookprobe.problem():  # the guard's own answer to one forbidden call
            bad.append('guard')
            out(why)
    why, named, allowed = hookprobe.scripts_report(root or project_root(), cfg)  # the guard's look at the scripts
    if why:
        bad.append('scripts')
        out(why)
    for line in named[:NAMED_SHOWN] if short else named:  # the end of set-up shows a few; doctor lists them all
        out('info    ' + line)
    if short and len(named) > NAMED_SHOWN:
        out(
            'info    and %d more files are not run by an agent for the same reason; `factory doctor` lists every one'
            % (len(named) - NAMED_SHOWN)
        )
    for line in allowed:
        out('warn    ' + line)
    shown, broken = precheck.doctor_lines(root or project_root())  # what a chat reported the owner agreed to
    bad += ['record'] * broken
    for line in shown:
        out(line)
    if line := arrangement.problem(cfg, root or project_root()):  # a job of the day that no tool may run
        bad.append('arrangement')
        out(line)
    if family.missing(cfg):  # the tool the chat says it is, which the plan check needs
        bad.append('chat tool')
        out(
            words.problem(
                'The settings do not say which tool this chat is',
                'With two model families required, every plan check is refused until it is said',
                'Run set-up again and answer the question about the tool, or allow one family on both sides',
            )
        )
    # a skill of the owner's own that clashes with the kit's; the kit's own copies are judged whole, in install's doctor
    for line in precheck.clash_lines(Path.home(), strict=False):
        bad.append('own skill')
        out(line)
    for line in accounts_table.lines(cfg):  # which account runs what, in one table
        out(line)
    for line in ignored_status_creators(cfg):
        out('warn    ' + line)
    out(scanner_line(cfg))
    problem, line = sandbox.level(cfg)
    if problem:
        bad.append('sandbox')
        out(
            words.problem(
                'Agent isolation cannot be used (%s)' % line.replace('isolation: ', ''),
                'Agents would run without the protection you chose',
                'Install the runtime or run set-up again and choose the sandbox there, then run doctor again',
            )
        )
    else:
        out(line)
    out(relay.status_line(cfg))
    bad += ['model access'] * accessline.doctor_lines(cfg, out)
    modelwords.doctor(cfg, out)
    bad += merge_checks(cfg, out, root=root)
    bad += ['skill'] * install.doctor(project_root(), cfg, out)
    bad += ['service'] * services.doctor(cfg, out)
    bad += ['job'] * job_lines(cfg, out)
    bad += ['mode'] * mode_lines(cfg, out)
    bad += ['approval'] * approval_lines(cfg, out, project_root())
    return len(bad)


def too_much_power(cfg, account, login, var, out):
    """An agent's token needs write access to the repository and no more: an administrator can change the
    protection the whole flow stands on."""
    if account not in ('builder', 'reviewer', 'reviewer2'):
        return []
    try:
        power = GitHub(cfg['repo'], var).permission(login)
    except FactoryError:
        return []  # not readable here: the protection checks say what they can
    if power != 'admin':
        return []
    out(
        words.problem(
            'The %s account can do more than its job needs: it is an administrator of the repository' % account,
            'An agent using it could change the protection that holds the whole flow together',
            'Give that account write access only, then run doctor again',
        )
    )
    return [account + ' power']


def visibility_line(cfg, var, out):
    """Whether the repository is public or private, and what that means for the cost of GitHub's hosted checks."""
    try:
        info = GitHub(cfg['repo'], var).api('repos/%s' % cfg['repo'])
    except FactoryError:
        return
    if not isinstance(info, dict) or 'private' not in info:
        return
    if info['private']:
        out(
            "info    the repository is private: GitHub's hosted checks use your plan's included minutes and cost "
            'money beyond them'
        )
    else:
        out(
            "info    the repository is public: GitHub's own terms say what its hosted checks cost; read them before "
            'you rely on them costing nothing'
        )


def mode_lines(cfg, out):
    """What kind of project this is and exactly what is and is not protected, for `doctor`; returns the problems."""
    if cfg.get('mode') not in ('practice', 'real'):  # a blank mode (a hand-edited file) is neither: said, not guessed
        out(
            words.problem(
                'The settings leave `mode` %s' % ('as %r' % str(cfg.get('mode')) if cfg.get('mode') else 'blank'),
                'Nothing says whether this is practice or real work, so the kit cannot say what protects approvals',
                'Run set-up again and answer `practice` or `real`, then run doctor again',
            )
        )
        return 1
    if cfg.get('mode') == 'real':
        why = sandbox.real_work_problem(cfg)
        if why:
            out('PROBLEM ' + why)
            return 1
        from sfk import mergejob

        gap = mergejob.wrapper_missing(dict(cfg, _wrapper=mergejob.wrapper_from_env()))
        if gap:
            out('PROBLEM ' + gap)
            return 1
        wrapper = mergejob.wrapper_from_env()
        if wrapper and cfg.get('checks_on') == 'machine':  # this is the checks machine: what its start-up script does
            lacks = steps.missing(os.environ, Path(__file__).resolve().parents[2], wrapper)
            for sentence in lacks:
                out('PROBLEM ' + sentence)
            if lacks:
                return 1
        if sandbox.on_this_computer(cfg):
            out('ok      real work: agents run on this computer, by your recorded choice')
            for line in placement.sentences(cfg):
                out('NOTE    ' + line)
            return 0
        docker_on_a_mac_line(cfg, out)
        out('ok      real work: every agent runs in the sandbox')
        return 0
    hookless_sign_in_lines(cfg, out)
    from sfk import approvals

    out(
        'NOTE    This is a practice project: the guard stops the common mistakes of an agent, and your approvals '
        'are only as safe as that guard. ' + approvals.PRACTICE_LINE
    )
    return 0


def approval_lines(cfg, out=print, root=None):
    """Which strength of the owner's approval is in force, in words. A problem: an unusable key (or none, with the
    checks on the machine), a key inside the repository, or practice strength without `mode: practice`."""
    from pathlib import Path

    from sfk import approvals, sandbox

    why = approvals.key_problem(cfg)
    if not why and cfg.get('approval_public_key') and not shutil.which('openssl'):
        why = approvals.NO_OPENSSL  # the machine checks every signed approval with it
    if not why and root and cfg.get('approval_public_key'):
        try:
            Path(cfg['approval_public_key']).resolve().relative_to(Path(root).resolve())
            why = 'approval_public_key is inside the repository: keep it outside, where the machine reads it'
        except ValueError:
            pass
    if why:
        out('PROBLEM %s' % why)
        return 1
    strength = approvals.strength(cfg)
    if strength == 'signed':
        out("approvals: signed by the approval function; the machine checks them with the owner's public key")
    elif strength == 'sandboxed':
        out('approvals: local, kept from the agents because the approval folder is outside what the sandbox mounts')
    elif cfg.get('mode') != 'real' or sandbox.on_this_computer(cfg):  # the recorded choice is no problem: notes follow
        out('approvals: ' + (approvals.PRACTICE_SUMMARY if cfg.get('mode') != 'real' else approvals.RECORDED_LINE))
    else:
        out(
            words.problem(
                'Your approvals are only of practice strength, because on this computer the agents run as you',
                'Nothing keeps them away from your approvals',
                'Run the agents in a sandbox (sandbox.runtime), or mark this a practice project (mode: practice)',
            )
        )
        return 1
    return 0


def runner_sign_in(cfg, gh=None):
    """'' or the problem line when the runner has no token of its own and `gh` is signed in as another account than
    the one the settings name for it: with two accounts signed in, `gh auth switch` would make it act as the builder."""
    want = cfg['accounts'].get('runner')
    if not isinstance(want, str) or not want or cfg['tokens'].get('runner'):
        return ''
    try:
        got = (gh or GitHub(cfg['repo'], '')).login()
    except (FactoryError, KeyError, TypeError):  # no answer: the per-role lines and set-up say why
        return ''
    if got.lower() == want.lower():
        return ''
    return words.problem(
        "The GitHub command line tool is signed in as %s, but the runner's account is %s" % (got, want),
        'The runner would read the cards and post its marks as %s' % got,
        'Switch the GitHub command line tool back to %s, then run doctor again' % want,
    )


def ignored_status_creators(cfg, gh=None):
    """Commit statuses on main's head whose creator the flow ignores: CI that posts statuses must be listed in
    `status_creators`, or its failures stop counting (an empty `required_checks` then passes on the gates alone)."""
    try:
        gh = gh or GitHub(cfg['repo'], cfg['tokens'].get('runner', ''))
        head = (gh.api(gh.r('commits/%s' % cfg['main'])) or {}).get('sha')
        rows = gh.statuses(head) if head else []
    except FactoryError as e:
        return ['could not read the statuses on %s: %s' % (cfg['main'], str(e)[:120])]
    trusted = {x.lower() for x in [cfg['accounts'].get('runner')] + list(cfg.get('status_creators') or []) if x}
    seen = {}
    for s in rows:
        who = ((s.get('creator') or {}).get('login') or '').lower()
        own = (
            who == maker(cfg) and s['context'].startswith('factory/') and cfg.get('merge_mode') == 'job'
        )  # the kit's own
        if who and who not in trusted and s['context'] not in flow.RUNNER_CONTEXTS and not own:
            seen.setdefault(who, set()).add(s['context'])
    soon = '; no account that lands work is in the settings yet, so one set-up named counts once they land'
    return [
        'statuses from %s (%s) are ignored: that account is not one the kit trusts%s'
        % (who, ', '.join(sorted(c)), '' if maker(cfg) or not any(x.startswith('factory/') for x in c) else soon)
        for who, c in sorted(seen.items())
    ]


def merge_checks(cfg, out, gh=None, root=None):
    """The merge mode, the merge credential, and every missing branch-protection setting by name."""
    bad, mode = [], cfg.get('merge_mode', 'person')
    out('info    merge mode: %s (%s)' % (mode, 'the merge job merges' if mode == 'job' else 'a person merges'))
    if mode != 'job':
        out(
            'NOTE    a person merges on GitHub and the owner approves with a GitHub review, so an agent account that '
            'holds write access is not stopped from merging or approving; run set-up again: it sets the '
            'merge job and the approval records, which close that'
        )
    if mode == 'job':
        want, var = cfg['accounts'].get('merger') or '', cfg['tokens'].get('merger', '')
        if not want:
            bad.append('merger')
            out(
                words.problem(
                    'The machine is set to land work but no account is named for it (accounts.merger)',
                    'Nothing could be merged',
                    "Answer the question about the machine's own identity in set-up",
                )
            )
        else:
            try:
                got = GitHub(cfg['repo'], var).login()
            except FactoryError as e:
                got = None
                out(
                    words.problem(
                        'The token of the account that lands work does not work: %s (%s)' % (e, var),
                        'Nothing could be merged',
                        'Put the right token in that variable on the machine, then run doctor again',
                    )
                )
            if got is None or got.lower() != want.lower():
                bad.append('merger')
                if got:
                    out(
                        words.problem(
                            'The token of the account that lands work logs in as %s, not %s (%s)' % (got, want, var),
                            'Work would be landed by the wrong account',
                            'Put the right token in that variable on the machine, then run doctor again',
                        )
                    )
            else:
                out('ok      merger acts as %s' % got)
            if want.lower() == (cfg['accounts'].get('runner') or '').lower():  # the owner's own login lands the work
                bad += ['merger'] * (cfg.get('mode') == 'real')
                out(
                    words.problem(
                        'Landing is under your own login', 'The machine would hold it', 'Give the lander its own login'
                    )
                    if cfg.get('mode') == 'real'
                    else 'NOTE    work is landed under your own login: practice only'
                )
    try:
        lander = lander_on_main(cfg, root)
    except FactoryError as e:
        out(words.problem(str(e), 'Nothing can say who lands work or what protects main', 'Fix the file on main'))
        return bad + ['settings on main']
    if lander == 'old':  # the old process still lands: protecting main now would lock it out
        out(
            'ok      branch protection and the owners file are left as they are while the old process lands work; '
            '`factory cutover` sets them at the hand-over'
        )
        return bad
    gh = gh or GitHub(cfg['repo'], cfg['tokens'].get('runner', ''))
    try:
        prot = gh.protection(cfg['main'])
    except FactoryError as e:
        if getattr(e, 'no_protection', False):  # GitHub's plan for this repository has none: the way out is not rights
            out(
                words.problem(
                    'Branch protection on %s is not available: %s' % (cfg['main'], NO_PROTECTION[1]),
                    "Nothing on GitHub stops anyone merging or pushing to %s without the factory's checks"
                    % cfg['main'],
                    NO_PROTECTION[2],
                )
            )
            return bad + ['protection']
        out(
            words.problem(
                'Branch protection on %s cannot be read (%s)' % (cfg['main'], e),
                'Nobody can tell whether a change could land without its checks',
                'Check the account that reads it has admin rights, then run doctor again',
            )
        )
        return bad + ['protection']
    missing = protection_problems(prot, cfg) + protection_blocks(prot, cfg, gh)
    rev = (prot or {}).get('required_pull_request_reviews') or {}
    if prot and rev and cfg.get('owners') and not rev.get('require_code_owner_reviews'):
        # a doctor check, not a merge gate: the merge job's protection gate stays what the merge mode needs
        missing.append('code owner reviews are not required (CODEOWNERS is advisory without them)')
    for m in missing:
        out(
            words.problem(
                'Branch protection is not as the factory needs it: %s' % m,
                'A change could land without its checks or approvals',
                'Run protect to apply it, or set it on GitHub, then run doctor again',
            )
        )
    if not missing:
        out('ok      %s is protected as %s mode needs' % (cfg['main'], mode))
    owners, kept = [], cfg.get('owners')
    if cfg.get('owners'):
        try:
            text, _ = gh.file_on(cfg['main'], CODEOWNERS)
            kept, said = projectqs.reading(  # the file names only a login GitHub vouches for, as `protect` writes it
                lambda: personal.codeowners_owners(gh, cfg), (cfg['owners'], '')
            )
            said and out('warn    ' + said)
            owners = codeowners_problems(text, dict(cfg, owners=kept)) if kept else []
        except FactoryError as e:
            owners = ['%s on %s cannot be read: %s' % (CODEOWNERS, cfg['main'], e)]
        proposed = (
            next((p for p in gh.open_prs() if (p.get('head') or {}).get('ref') == PROPOSAL), None) if owners else None
        )
        for (
            m
        ) in owners:  # when protect already proposed the file, the next step is to merge it, not to run protect again
            out(
                words.problem(
                    'The owners file is not as the factory needs it: %s' % m,
                    "Changes to the factory's own files would not need an owner",
                    'Merge pull request #%s, which protect opened, then run doctor again' % proposed['number']
                    if proposed
                    else 'Run protect to write it, or edit it on GitHub, then run doctor again',
                )
            )
        if not owners and kept:
            out('ok      %s gives %s to the owners' % (CODEOWNERS, ', '.join(owned_paths(cfg))))
    else:
        out('warn    ' + codeowners_problems(None, cfg)[0])
    return bad + missing + owners


CODEOWNERS = '.github/CODEOWNERS'
BEGIN, END = '# factory protect: begin', '# factory protect: end'


def owned_paths(cfg):
    """What CODEOWNERS gives to the owners: workflows and settings, the factory config, and the kit."""
    return ['/.github/', '/.factory/'] + ['/' + p.lstrip('/') for p in cfg.get('kit_paths') or []]


def codeowners(cfg, current=''):
    """`current` with the kit's block (re)written at the end, where GitHub's last-match rule makes it win; lines
    outside the block are kept as they are, in their order."""
    owners = ' '.join(re.sub(r'^@?(?=[^@]*$)', '@', o) for o in cfg.get('owners') or [])  # an e-mail: as it is
    block = [BEGIN] + ['%s %s' % (p, owners) for p in owned_paths(cfg)] + [END]
    lines = [BEGIN if x.startswith(BEGIN) else x for x in (current or '').splitlines()]  # the old marker had a ticket
    if BEGIN in lines and END in lines[lines.index(BEGIN) :]:
        i = lines.index(BEGIN)
        del lines[i : lines.index(END, i) + 1]
    while lines and not lines[-1].strip():
        lines.pop()
    lines += ([''] if lines else []) + block
    return '\n'.join(lines) + '\n'


def _rules(lines):
    for ln in lines:
        parts = ln.split('#', 1)[0].split()
        if parts:
            yield parts[0], {p.lstrip('@').lower() for p in parts[1:]}


def codeowners_problems(text, cfg):
    """Each owned path whose effective CODEOWNERS rule does not name every owner. GitHub applies the last matching
    rule, so any rule after the kit's block (a `*`, a `*.yml` or one file under an owned path) may override it:
    the block must be last and give every owned path to every owner."""
    owners = {o.lstrip('@').lower() for o in cfg.get('owners') or []}
    if not owners:
        return [
            'owners is empty: nobody owns .github/, .factory/ or the kit '
            '(run set-up again and name the owners, then protect --apply)'
        ]
    if text is None:
        return ['%s is missing on %s (run protect --apply)' % (CODEOWNERS, cfg['main'])]
    lines = text.splitlines()
    end = lines.index(END) if END in lines else len(lines)
    rules = list(_rules(lines[:end]))
    out = []
    for path in owned_paths(cfg):
        got = [who for pat, who in rules if pat.rstrip('/') == path.rstrip('/')]
        if not got or not owners <= got[-1]:
            out.append('%s does not give %s to %s' % (CODEOWNERS, path, ', '.join(sorted(owners))))
    block = codeowners(cfg, '').splitlines()
    tail = [ln for ln in lines if ln.strip()][-len(block) :]
    if tail != block:  # anything else in or after the block may override it under GitHub's last-match rule
        after = [pat for pat, _ in _rules(lines[end + 1 :])]
        out.append(
            '%s does not end with the kit block exactly as protect writes it%s (run protect --apply)'
            % (CODEOWNERS, ' (rules after it: %s)' % ', '.join(after[:5]) if after else '')
        )
    return out


def protection_in_words(cfg, body):
    """The protection the factory sets on main, said in plain lines (JSON is printed only on request)."""
    review, checks = body['required_pull_request_reviews'], body['required_status_checks']
    who = (body.get('restrictions') or {}).get('users') or []
    count = review['required_approving_review_count']
    lines = [
        'a change reaches %s only by a pull request with %d approving review%s; a new push cancels earlier approvals%s'
        % (
            cfg['main'],
            count,
            's' * (count != 1),
            ', and the owners of .github/, .factory/ and the kit must approve their own paths'
            if review['require_code_owner_reviews']
            else '',
        ),
        'these checks must pass%s: %s'
        % (' on the current tip of main' if checks['strict'] else '', ', '.join(checks['contexts']) or 'none'),
        'nobody pushes to %s directly%s; no force pushes, and %s cannot be deleted'
        % (cfg['main'], ' but ' + ', '.join(u for u in who if u) if who else '', cfg['main']),
        'administrators %s these rules' % ('are held to' if body['enforce_admins'] else 'may skip'),
    ]
    return '\n'.join('  - ' + x for x in lines)


def protect(cfg, apply=False, out=print, gh=None, root=None, replace=False, knowing=False, as_json=False):
    """One command: the owners file by pull request (never onto main), then branch protection, so `doctor` reads both
    back clean once the pull request is merged. Without `apply` it only looks. Existing protection is read first: it is
    set only with `replace`, and then with the owner's required checks kept."""
    if lander_on_main(cfg, root) == 'old':  # main's word, not the local file's
        raise FactoryError(
            'lander is old: the old queue still lands changes, so branch protection is left as it is for now. It comes '
            'at the last step (step 8) of the cut-over, `factory cutover`; finish the cut-over first, it opens the '
            'settings change that makes the factory the lander. Until then there is nothing to run here'
        )
    gh = gh or GitHub(cfg['repo'], cfg['tokens'].get('runner', ''))
    push_note(root, cfg['main'], out)
    body = protection(cfg)
    have = gh.protection(cfg['main'])
    out(
        'this protection is what the factory sets on %s:\n%s'
        % (cfg['main'], json.dumps(body, indent=2) if as_json else protection_in_words(cfg, body))
    )
    kept, warning = (
        projectqs.reading(  # only a login GitHub vouches for is written; a client that cannot say vouches for none
            lambda: personal.codeowners_owners(gh, cfg),
            ([], personal.UNREAD + ': run protect again when GitHub answers'),
        )
        if cfg.get('owners')
        else ([], '')
    )
    if apply and not kept:
        raise FactoryError(protect_refused(cfg, warning))  # nobody named, or none vouched for: nothing is written
    body = existing_protection(cfg, have, replace, apply, out, gh, knowing)
    if cfg.get('owners') and kept:
        text = gh.file_on(cfg['main'], CODEOWNERS)[0]
        warning and out('warn    ' + warning)
        want = codeowners(dict(cfg, owners=kept), text or '')
        if want == text:
            out('ok      %s already gives the owned paths to the owners' % CODEOWNERS)
        else:
            owners_file_proposal(cfg, gh, want, apply, out, CODEOWNERS, BRANCH)
    elif cfg.get('owners'):  # none of them vouched for: an owners file that names nobody is never opened
        out('warn    ' + warning)
    else:
        out(
            'warn    owners is empty: no CODEOWNERS is written '
            '(run set-up again and name the owners to protect .github/, .factory/ and the kit)'
        )
    if apply and body:
        gh.protect(cfg['main'], body)
        from freshstart import madeby

        madeby.note_made(root, 'protection', {'branch': cfg['main'], 'date': time.strftime('%Y-%m-%d')})
        out('protected %s on %s%s' % (cfg['main'], cfg['repo'], ' (what you had is kept)' if have else ''))
    elif not apply:
        out(
            'looked only: nothing was changed. `protect --apply` does what is said above%s'
            % (' (with --replace-existing)' if have and body else '')
        )
    return body
