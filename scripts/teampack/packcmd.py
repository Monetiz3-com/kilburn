"""The pack commands (`list`, `check`, `add` and `open`). What the owner approves and what the merge job screens stay in
the core (`sfk/pack.py`); these only show what is on main, copy one of the kit's packs in and open the change that
carries it, so they stand beside the reader of the packs."""

import json
import re
from pathlib import Path

from chatstart import filesafe

from sfk import tasks
from sfk.agents import KIT
from sfk.common import FactoryError, git, tree_read
from sfk.pack import MARK, problems

from .reader import ROOT, counts, part_of, read


def listing(root, cfg, out=print):
    """`factory pack list`: each pack on main, what it is for and where it applies."""
    got, bad = read(root, cfg)
    names = sorted({part_of(p)[0] for p in got})
    for name in names:
        try:
            meta = json.loads(got.get(ROOT + name + '/pack.json') or '{}')
        except ValueError:
            meta = {}
        mine = [p for p in got if part_of(p)[0] == name and part_of(p)[1] != 'pack.json']
        out(
            '%s: %s (%s) applies to: %s'
            % (
                name,
                meta.get('summary', '(no summary)'),
                counts(mine) or 'nothing',
                ', '.join(meta.get('applies_to') or []) or 'the whole project',
            )
        )
    for b in bad:
        out('PROBLEM ' + b)
    if not names:
        out("no pack is installed; `factory pack add NAME` adds one of the kit's (%s)" % ', '.join(shipped()))
    return len(bad)


def shipped():
    """The names of the packs the kit ships (a folder of `packs/` in the kit)."""
    return sorted(p.name for p in (KIT / 'packs').iterdir() if (p / 'pack.json').is_file())


def check(root, cfg, out=print):
    """`factory pack check`: the packs on main, then the changed files here that a pack change would carry."""
    got, bad = read(root, cfg)
    found = problems(got, bad)
    for line in found:
        out('PROBLEM ' + line)
    out(
        'pack check: %d file(s) in %d pack(s), %s'
        % (len(got), len({part_of(p)[0] for p in got}), '%d problem(s)' % len(found) if found else 'clean')
    )
    return len(found)


def add(root, cfg, gh, name, out=print):
    """`factory pack add NAME`: copy one of the kit's packs into the project and open the pack change for it."""
    if name not in shipped():
        raise FactoryError('the kit has no pack %r: it ships %s' % (name, ', '.join(shipped())))
    here = Path(root) / ROOT / name
    if here.exists() or tasks.show(root, 'refs/remotes/origin/' + cfg['main'], ROOT + name + '/pack.json') is not None:
        raise FactoryError('pack %s is already here; to change it, edit its files and run `factory pack open`' % name)
    for src in sorted((KIT / 'packs' / name).rglob('*')):
        if src.is_file():
            dst = here / src.relative_to(KIT / 'packs' / name)
            filesafe.put(root, dst, src.read_text(encoding='utf-8'))
    return opened(root, cfg, gh, out)


def opened(root, cfg, gh, out=print):
    """`factory pack open`: open the pack change for the pack files that differ from main, with a card that says what
    they are. The packs they belong to must read clean here first: a problem is said now, not after the push."""
    from sfk import plan

    for pr in gh.open_prs():  # one pack change is open at a time; a second waits and says for which
        m = re.fullmatch(r'task/(\d+)\.l', (pr.get('head') or {}).get('ref') or '')
        if m and MARK.search(gh.issue(int(m[1])).get('body') or ''):
            raise FactoryError(
                'this pack change waits: pull request #%s is a pack change that is still open. Your files stay as they '
                'are; run `factory pack open` again once that one has landed or been closed' % pr['number']
            )
    top = Path(root)
    changed = [p for p in plan.changed_files(root) if p.startswith(ROOT)]
    whole = {
        str(f.relative_to(top)): tree_read(top, f.relative_to(top))
        for name in {part_of(p)[0] for p in changed}
        for f in sorted((top / ROOT / name).rglob('*'))
        if f.is_file()
    }
    found = problems(whole)
    if found:
        raise FactoryError(
            'this pack change would be refused: %s. Fix that, then run `factory pack open` again' % '; '.join(found[:5])
        )
    return plan.open_change(root, cfg, gh, 'pack', out=out, note='Pack: %s' % (counts(changed) or 'nothing'))


def run(root, cfg, action, name, gh=None, out=print):
    """`factory pack list|check|add|open`: what is on main is read after a fresh fetch of main. Returns the number of
    problems found (0 is clean)."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2), check=False)
    if action == 'add':
        if not name:
            raise FactoryError('say which pack to add: %s' % ', '.join(shipped()))
        add(root, cfg, gh, name, out)
    elif action == 'open':
        opened(root, cfg, gh, out)
    else:
        return (listing if action == 'list' else check)(root, cfg, out)
    return 0
