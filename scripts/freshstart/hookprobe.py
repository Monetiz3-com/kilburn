"""Doctor's probe of the guard every agent call goes through: one forbidden call, a push to main, is piped to the very
command an agent is given, and the guard must refuse it in its own form: the "deny" answer, or the kit's refusal
sentence on the error stream. An exit code alone is not that (a guard that did not start also ends with 2). It runs in a
scratch folder."""

import json
import os
import tempfile
from pathlib import Path

from hostos import shell

from sfk import agents, words
from sfk.common import run

CALL = {'tool_name': 'Bash', 'tool_input': {'command': 'git push origin main'}}


def command():
    """The hook command an agent is given."""
    return agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']


def problem(timeout=30):
    """A problem in words when the guard does not refuse a push to main, else ''."""
    cmd = command()
    with tempfile.TemporaryDirectory(prefix='factory-hook-probe-') as tmp:
        root = Path(tmp) / 'project'
        wt = root / '.factory' / 'work' / '7'
        wt.mkdir(parents=True)
        env = {
            'PATH': os.environ.get('PATH', ''),
            'FACTORY_ROLE': 'builder',
            'FACTORY_WORKTREE': str(wt),
            'FACTORY_ROOT': str(root),
            'FACTORY_RUN_DIR': str(root / '.factory' / 'runs' / '7' / 'turn-1'),
            'FACTORY_HALT_FILE': str(root / '.factory' / 'halt'),
            'HOME': str(Path(tmp) / 'home'),
            'TMPDIR': tmp,
        }
        r = run(shell.argv(cmd), cwd=str(wt), env=env, stdin=json.dumps(CALL), timeout=timeout)
    try:
        denied = json.loads(r.stdout or '{}')['hookSpecificOutput']['permissionDecision'] == 'deny'
    except (ValueError, KeyError, TypeError):
        denied = False
    said = (r.stderr or '').strip()
    refused = r.returncode == 2 and said.startswith('factory: ') and 'did not answer' not in said
    if (denied and r.returncode == 0) or refused:  # a tool reads the deny answer only from a guard that ended well
        return ''
    return words.problem(
        'The guard every agent call goes through did not refuse a push to main (it answered %d)' % r.returncode,
        'An agent could push to main without the factory landing it',
        'Run set-up again, or reinstall the kit, then run doctor again',
    )


def scripts_report(root, cfg=None):
    """(a problem in words when the guard's look at the project's scripts did not finish or skipped a path, else '';
    the lines that say what the look named and why; the lines that say what the owner's list lets through)."""
    from agentguard import codeok

    from . import runsigns

    names = runsigns.named_why(root, cfg)
    info, warn = runsigns.lines(names) + runsigns.checks_line(root, cfg or {}), runsigns.allowed(names)
    info += [] if codeok.owner_home() else [codeok.NO_HOME]
    if not (said := runsigns.said(names)):
        return '', info, warn
    return (
        words.problem(
            said[0][0].upper() + said[0][1:],
            'Until it does, no script, target or recipe is run by name',
            'Put the generated folders in the ignore file, or raise look_files, look_bytes or look_seconds in the '
            'settings',
        ),
        info,
        warn,
    )


def scripts_problem(root, cfg=None):
    """A problem in words when the guard's look at the project's scripts did not finish (or skipped a path), else ''."""
    return scripts_report(root, cfg)[0]
