"""The sentences `doctor` says of the tools and jobs a project runs: what a tool with no guard of its own could read,
Docker on a Mac, the secret scanner, one line for each job, how often the pre-tool hook stopped something, and which
runtime a side uses. It words and decides nothing: each returns text (or prints it through `out`)."""

import json
import os
import shutil
import sys
from pathlib import Path

from management import hookcanary

from sfk import adapters, sandbox, words
from sfk.common import FactoryError

from . import credwords


def protect_refused(cfg, warning):
    """The sentence of `protect --apply` when it would write an owners file that names nobody: no owner is named, or
    GitHub could not say, or did not vouch, for the owners' write access."""
    why = warning or 'owners is empty, so the owners file would name nobody and nobody could merge'
    return (
        'protect --apply was refused, and nothing was changed: %s. Run set-up again and name the owners, or run '
        'protect again when GitHub answers' % why.rstrip('.')
    )


def hookless_sign_in_lines(cfg, out):
    """The note on what a tool with no guard of its own could read in the home folder (`chatstart.credwords`)."""
    return credwords.exposure(cfg, out)


def docker_on_a_mac_line(cfg, out):
    """A note on a Mac whose container runtime is Docker: the relay's socket is mounted into the container, and Docker
    Desktop may not carry a socket through (docs/REAL-RUN.md, item 34)."""
    if sys.platform == 'darwin' and sandbox.runtime(cfg) == 'docker':
        out(
            'NOTE    '
            + words.say(
                'The kit is not verified on Docker Desktop for a Mac: an agent in the container may not reach the '
                "relay's socket",
                'A real run could end every agent with an error from the relay',
                'Run one agent and check it reaches the relay before real work (docs/REAL-RUN.md, item 34); Podman, '
                'Colima and OrbStack also run containers in a virtual machine on a Mac and are not verified either',
            )
        )


def scanner_line(cfg):
    """Which secret scanner is in use, for `doctor`. The built-in patterns catch the common shapes; a stronger outside
    scanner is better, and on the machine that lands work it is recommended."""
    if shutil.which('gitleaks'):
        return 'ok      secret scan: gitleaks, with the built-in patterns as well'
    if cfg.get('checks_on') == 'machine':
        return (
            'NOTE    secret scan: only the built-in patterns, which catch the common shapes and miss the rest; '
            'install gitleaks on the machine that lands work'
        )
    return 'info    secret scan: the built-in patterns (a stronger outside scanner, gitleaks, can be installed)'


def job_lines(cfg, out=print):
    """One line per job (side, model, tool). A job whose tool is not installed is a note: the missing tool is already
    reported once, as the problem it is. Returns the count (0)."""
    bad = 0
    for job, entry in sorted(cfg['jobs'].items()):
        side = entry.get('side')
        model = cfg['models'].get(side)
        cmd = model.get('command') if isinstance(model, dict) else None
        cmd = cmd if isinstance(cmd, list) and cmd else ['']
        tool = os.path.basename(str(cmd[0]))
        what = 'job %s: %s, model %s, runs %s' % (job, side, entry.get('model') or "the tool's own", tool or 'nothing')
        what += ', level %s' % entry['tier'] if entry.get('tier') else ''
        if not tool or not shutil.which(str(cmd[0])):  # the side's missing tool is already a problem, said once above
            out(
                'info    %s: waits for its model tool (%s), which is not installed'
                % (what.split(':')[0], tool or 'none')
            )
        else:
            out('info    ' + what)
    return bad


def hook_blocks_seen(root):
    """How many calls the pre-tool hook is recorded to have stopped in the runs under `root` (each run keeps its
    events). Zero until it has been seen to stop something in a real run."""
    n = 0
    for f in Path(root).glob('.factory/runs/*/*/events.jsonl'):
        try:
            for line in f.read_text(errors='replace', encoding='utf-8').splitlines():
                try:
                    d = (json.loads(line).get('decision') or {}).get('decision')
                except ValueError:
                    continue
                n += d in ('block', 'stop')
        except OSError:
            continue
    return n


def runtime_line(side, model, seen=0, silent=0, in_box=False):
    """Which runtime adapter a side uses and whether the kit's pre-tool hook applies (docs/CODEX.md). A hook is
    "installed, not yet seen working" until a run has been seen to stop something with it: never "supported"."""
    try:
        rt = adapters.for_model(model)
    except FactoryError as e:
        return 'The %s side cannot be run: %s' % (side, e)
    if silent and rt.hook_via == 'folder':
        hook = hookcanary.silent_words(silent)
    elif rt.hook_state() == 'standin':
        hook = hookcanary.standin_words(in_box)
    elif not rt.pretool_hook:
        hook = 'not in place'
    elif seen:
        hook = 'on, and has stopped %d action%s in real runs' % (seen, '' if seen == 1 else 's')
    else:
        hook = 'on, and has not yet been seen to stop anything'
    return "The %s side runs on %s; the kit's check of each action it takes is %s." % (side, rt.name, hook)
