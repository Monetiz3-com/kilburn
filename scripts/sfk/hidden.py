"""Hidden checks: written by the planning side in a folder outside the repository, copied to the checks machine, and
shown to catch something.

`sync` copies them with the command in `hidden_sync_cmd` and refuses (copying nothing) a check whose text is in the
repository, since a builder can read that. Once per wave the machine plants one known fault on a scratch copy of main
and runs the open and hidden checks on it, and reports a wave whose checks all pass on the fault (that proof is
`scripts/hiddenproof/`). Nothing here reads a check's content out loud: messages name a check and a file, never its
text."""

import shlex
from pathlib import Path

from hostos import shell

from . import tasks
from .common import FactoryError, git, run

SIZE_LIMIT = 1_000_000  # a repository file longer than this is not searched for a check's text


def _squash(text):
    return ' '.join(text.split())


def main_ref(cfg):
    return 'refs/remotes/origin/' + cfg['main']


def checks_in(folder):
    """[(task id, check file)] for every check under `folder` (`<task id>/<check>`, never the `.line` files)."""
    out = []
    for task in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
        out += [(task.name, p) for p in sorted(task.iterdir()) if p.is_file() and not p.name.endswith('.line')]
    return out


def make_folder(root, cfg, out=print):
    """On the checks machine: make the folder `hidden_checks_dir` names, empty and closed to other users, so a new
    machine grades with no hidden checks until some are synced. A folder that is already there is left as it is."""
    base = cfg.get('hidden_checks_dir')
    if not base:
        raise FactoryError(
            'hidden_checks_dir is not set: there is no folder to make. Run set-up again and give a folder outside '
            'the project, then run `factory hidden init`'
        )
    if not outside(base, root):
        raise FactoryError('the hidden folder must be outside the repository')
    Path(base).mkdir(parents=True, exist_ok=True)
    Path(base).chmod(0o750)
    out('hidden checks: %s is here and holds %d check(s)' % (base, len(checks_in(base))))


def in_repository(root, cfg, checks):
    """['<task>/<check> (in <file>)'] for each check whose whole text (spaces and line breaks aside) also appears in a
    file on main. Names only. A copy with one word changed is not found: this stops a check being pasted, no more."""
    ref = main_ref(cfg)
    listed = run(['git', '-C', str(root), 'ls-tree', '-r', '--name-only', ref])
    found, wanted = [], {}
    for task, path in checks:
        text = _squash(path.read_text(errors='replace', encoding='utf-8'))
        if not text:
            found.append('%s/%s (it is empty)' % (task, path.name))
        else:
            wanted['%s/%s' % (task, path.name)] = text
    for name in listed.stdout.splitlines() if listed.returncode == 0 else []:
        body = tasks.show(root, ref, name)
        if body is None or len(body) > SIZE_LIMIT:
            continue
        body = _squash(body)
        found += ['%s (in %s)' % (key, name) for key, text in wanted.items() if text in body]
    return found


def outside(path, root):
    p, r = Path(path).resolve(), Path(root).resolve()
    return p != r and r not in p.parents


def sync(root, cfg, source='', out=print):
    """Copy the checks from the planning side's folder to the machine's hidden folder with `hidden_sync_cmd`.
    Refuses, and copies nothing, when a setting is missing, a folder is inside the repository, or a check's text is in
    the repository."""
    src, dst, cmd = source or cfg.get('hidden_source_dir'), cfg.get('hidden_checks_dir'), cfg.get('hidden_sync_cmd')
    for value, name in ((src, 'hidden_source_dir'), (dst, 'hidden_checks_dir'), (cmd, 'hidden_sync_cmd')):
        if not value:
            raise FactoryError(
                '%s is not set: there is nowhere to copy the hidden checks from or to. Run set-up again and give it, '
                'then run `factory hidden sync`' % name
            )
    if not Path(src).is_dir():
        raise FactoryError('the folder of hidden checks to copy does not exist')
    if not (outside(src, root) and outside(dst, root)):
        raise FactoryError('the hidden folders must be outside the repository')
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (cfg['main'], main_ref(cfg)), check=False)
    clash = in_repository(root, cfg, checks_in(src))
    if clash:
        raise FactoryError(
            'refused, nothing copied: these checks are in the repository, where a builder can read them: '
            + '; '.join(clash)
        )
    r = run(shell.argv(cmd.replace('{src}', shlex.quote(str(src))).replace('{dst}', shlex.quote(str(dst)))))
    if r.returncode != 0:
        raise FactoryError('the sync command failed (exit %d)' % r.returncode)
    out('hidden checks: %d check(s) copied' % len(checks_in(src)))
