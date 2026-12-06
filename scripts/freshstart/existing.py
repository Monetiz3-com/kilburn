"""What set-up asks about a project that already has a past: its checks, its old queue, its agents and its ids."""

import json
import re
from pathlib import Path

from adoption import timers
from analysis import setup as analysis_setup
from chatstart import endings, lookscan
from onboarding import setup
from projectasks import projectqs

from sfk.common import id_pattern_problem
from sfk.common import run as run_command
from sfk.setupstops import genuine

from . import githooks, newhome, surfaces


def find_old_agents(root):
    """The logins the project's history shows as bots (commit authors named `...[bot]` or `bot-...`), or []."""
    r = run_command(['git', '-C', str(root), 'log', '--format=%an', '-n', '500'])
    names = {x.strip() for x in (r.stdout or '').splitlines() if x.strip()}
    return sorted(n for n in names if n.endswith('[bot]') or n.lower().startswith('bot-') or n.lower().endswith('-bot'))


def _id_pattern(v):
    why = id_pattern_problem(v)
    return 'that %s: try something like PRJ-[0-9]+' % why if why else None


def find_old_queue(root):
    """(label, workflow file name) of an older merge queue, read from the project's workflows: the workflow that reacts
    to a label being put on a pull request. ('', '') when none is found."""
    for wf in sorted((Path(root) / '.github' / 'workflows').glob('*.y*ml')):
        text = wf.read_text(errors='replace', encoding='utf-8')
        m = (
            re.search(r"labels\.\*\.name,\s*'([^']+)'", text)
            or re.search(r"label(?:\.name)?\s*==\s*['\"]([^'\"]+)['\"]", text)
            or re.search(r"['\"]([^'\"]+)['\"]\s*==\s*github\.event\.label\.name", text)
        )
        if m and re.search(r'\blabeled\b', text):
            return m.group(1), wf.name
    return next(iter(setup.timed_mergers(root)), ('', ''))[
        ::-1
    ]  # its own merge process on a timer, which reads a label


def ask_existing(a, cfg, root):
    """What an existing project adds to the answers: its own checks, the old merge queue, the old status documents, and
    what the old process is made of (its agents, its checks, the documents its own checks protect, how its ids look)."""

    from onboarding.wizard import YES_NO, _yes  # at the call: the wizard imports this module

    made, why = newhome.record(root)  # the making's own record: a file anyone can write, so it is checked
    bad = genuine(root, made) if made and not why else ''
    fresh = bool(made.get('source')) and not why and not bad
    kept = bool(cfg.get('new_home'))  # the owner's own settings say it: set-up never lowers the mark
    quiet = fresh and not made.get('workflows')  # no hosted workflow came along
    if bad:
        a.out(
            'This folder has a record of a new home that Kilburn did not make (%s): I treat it as an existing project.'
            % bad
        )
    elif kept and not fresh:
        a.out('The record of the making is gone; the mark stays.')
    elif fresh:
        a.out(
            'This folder carries the record and the mark of a new home made from %s: I record that in the settings, so '
            'the page and doctor say release is not set up until it is connected%s.'
            % (
                newhome.plain(made['source']),
                '; nothing of the old process lands here, so I do not ask about it' * quiet,
            )
        )
    ask = (
        (lambda key, prompt, default, check=None: default) if quiet else a
    )  # what the making already knows is not asked

    def listed(key, prompt, default, sep=',', who=None):
        shown = '; '.join(default) if sep == ';' else sep.join(default)
        return list(dict.fromkeys(x.strip() for x in str((who or ask)(key, prompt, shown)).split(sep) if x.strip()))

    found_label, found_workflow = find_old_queue(root)  # the old queue is found in the workflows, shown, confirmed
    if found_label:
        a.out("I found the old merge queue: it reacts to the label '%s' (workflow %s)." % (found_label, found_workflow))
    for w, _ in setup.timed_mergers(root):  # a merge process of its own that runs by itself, on a timer
        a.out('I found that your project has its own merge process on a timer (the workflow %s merges by itself).' % w)
    if held := timers.on_main(root, cfg):  # a timer that calls a script can merge too: no name is read as harmless
        a.later(
            'Confirm that %s %s not merge or push to main, or stop them: remove each, or its schedule, from main. '
            'They are on this list because nothing shows them harmless: a workflow is shown harmless only when its '
            'file has a permissions block of its own at the top, grants no write, names no secret or token, uses only '
            'read-only actions and runs only commands that check or report. The cut-over '
            'does not end until each is gone from main, shows that, or has been checked and named '
            'in the settings (timers_checked) as %s, which holds only while the file is as you checked it'
            % (', '.join(n for n, _ in held), 'does' if len(held) == 1 else 'do', ', '.join(e for _, e in held))
        )
    hooks = githooks.find(root)  # the project's own git hooks: listed, and offered as checks
    for line in githooks.lines(hooks, root):
        a.out(line)
    a.extra.add('hook_checks')  # asked, not answered for the owner
    if (bots := find_old_agents(root)) and a.answers is not None and 'old_agent_accounts' not in a.answers:
        a.later(  # found in the history, not stated: a proposal the owner confirms, never taken in silence
            'The history shows these accounts as bots: %s (found, not used). Confirm which belong to the old '
            'automation and give them as old_agent_accounts.' % ', '.join(bots)
        )
    offer = bool(hooks) and _yes(
        a('hook_checks', 'Keep these among the checks that must keep passing (y/n)', 'n', YES_NO)
    )
    got = {
        'old_queue_label': ask(
            'old_queue_label',
            "The label the old merge queue reads to land a change here ('-' if there is no old queue)",
            cfg.get('old_queue_label') or found_label,
        ),
        'old_queue_handover': _yes(
            ask(
                'old_queue_handover',
                'While the old process still lands work, should work the factory has built and you have approved be '
                'handed to the old queue to land (y/n; no means it waits for the cut-over)',
                'y' if cfg.get('old_queue_handover') else 'n',
                YES_NO,
            )
        ),
        'old_queue_workflow': ask(
            'old_queue_workflow',
            "The file name of the old merge queue's workflow ('-' if there is none)",
            cfg.get('old_queue_workflow') or found_workflow,
        ),
        'status_docs': listed(
            'status_docs',
            'Old status documents that may get a one-line pointer to the factory page, paths separated by '
            "commas ('-' for none, which is the usual answer; you see the list before anything is changed)",
            cfg.get('status_docs') or [],
        ),
        'status_creators': listed(
            'status_creators',
            "The logins your CI posts its check results as, separated by commas ('-' for none)",
            cfg.get('status_creators') or [],
        ),
        'old_agent_accounts': listed(
            'old_agent_accounts',
            "The GitHub logins the old process's agents use, separated by commas, so the cut-over can wait until "
            "they have no change open ('-' for none; I looked at who commits as a bot)",
            cfg.get('old_agent_accounts') or ([] if a.answers is not None else find_old_agents(root)),  # a proposal
        ),
        'frozen_docs': listed(
            'frozen_docs',
            'Documents your own checks protect, which the factory must never touch, as paths or patterns separated '
            "by commas ('-' for none)",
            cfg.get('frozen_docs') or [],
            who=a,
        ),
        'id_pattern': a(
            'id_pattern',
            "How your own requirement ids look, as a pattern such as 'PRJ-[0-9]+' ('-' keeps the kit's R-1)",
            cfg.get('id_pattern') or '',
            _id_pattern,
        ),
    }
    got.update(new_home=fresh or kept, **({'lander': 'factory', 'adoption': 'enforce'} if quiet else {}))
    got.update(
        projectqs.checks(a, root, cfg, githooks.commands(hooks) * offer + [x for x in [cfg.get('test_cmd')] if x])
    )  # the commands and names that stay green
    projectqs.environment(a, root, dict(cfg, **got))  # who set them up, the services, the database, Docker
    empty = json.loads(
        (setup.KIT / 'templates' / 'setup-empty.json').read_text(encoding='utf-8')
    )  # guards left empty: said once each
    known = ('old_queue_label', 'old_queue_workflow', 'status_creators') if quiet else ()  # the making knows them
    a.later(*lookscan.tracked_said(root, cfg))
    a.guards(*endings.empties({k: s for k, s in empty.items() if not (got.get(k) or cfg.get(k) or k in known)}))
    got.update(surfaces.ask(a, cfg, root))  # the old instruction files, graded: kept in view or proposed to be hidden
    got.update(analysis_setup.question(a, cfg, root))  # a model's description of the code: Enter means no
    return got
