"""The user's own skills that clash with the kit's: a same-named one (a tool may read it before the kit's) and one whose
description overlaps a kit skill's. It reads and words; the install calls it and offers the rename."""

import re
import shlex
from pathlib import Path

NAME = re.compile(r'(?m)^name:[ \t]*(\S+)[ \t]*$')
DESCRIPTION = re.compile(r'(?m)^description:[ \t]*(.+)$')
SHARED = 4  # words (longer than three letters) two descriptions share before they are said to overlap


def words(text):
    return {w for w in re.findall(r'[a-z]{4,}', (text or '').lower())}


def read_text(text):
    """(name, description) from a skill's front matter; ('', '') when there is none."""
    head = text.split('---')[1] if text.startswith('---') and text.count('---') >= 2 else ''
    n, d = NAME.search(head), DESCRIPTION.search(head)
    return (n.group(1) if n else ''), (d.group(1) if d else '')


def read(path):
    try:
        name, desc = read_text(path.read_text(errors='replace', encoding='utf-8'))
    except OSError:
        return '', ''
    return name or path.parent.name, desc


def report(user_dir, kit_skills, shapes=None, tool='', writes=None, strict=False):
    """Lines for a problem, one per skill under a kit skill's name that is not the kit's current copy, and one per user
    skill that clashes: `kit_skills` is {name: source text}, `shapes` {name: the body install writes} when a formatter
    changes it. Under a kit skill's name: no stamp is the owner's, said with the command that renames it out of the way
    (the owner or the chat runs it; it is not run here); a stamp whose digest does not match its text is an edited copy,
    said with `--force`; a kit copy whose stamp holds but whose text is not the kit's current (older, or a newer
    version) is for `doctor`'s own lines, not a clash. A stamp on a skill that has no kit name proves nothing. An
    overlap is said by name. `tool` is the tool the advice is for and `writes` the folder `install` writes to for it:
    a copy in another folder is not mended by it, and the line says so. `strict` (set-up's check, which knows no
    project's formatter): a stamped copy under a kit name that is not the kit's current text of this version, as far
    as its words go, is said as not the kit's current copy."""
    from onboarding import install  # at the call: install reads this module

    out = []
    kit = {n.lower(): words(read_text(src)[1]) for n, src in kit_skills.items()}  # a disk may fold case
    for path in sorted(Path(user_dir).glob('*/SKILL.md')) if Path(user_dir).is_dir() else ():
        name, desc = read(path)
        folder = path.parent
        src = kit_skills.get(folder.name)
        text = path.read_text(errors='replace', encoding='utf-8')
        made = install.state_of(text, src, (shapes or {}).get(folder.name)) if src else ''

        def fix(flag='', folder=folder):  # the command that mends it, if it is in the folder install writes to
            cmd = '`factory install --tool %s%s`' % (tool or 'NAME', flag)
            if writes is None or Path(folder).parent == Path(writes):
                return 'run ' + cmd
            return 'run %s in a project whose skills go there, or remove this copy by hand (install writes to %s)' % (
                cmd,
                writes,
            )

        if made == 'edited':
            out.append(
                "an edited copy of the kit's skill %s in %s (or a file of someone else's under its name): %s"
                % (folder.name, folder, fix(' --force'))
            )
            continue
        if made in ('older', 'other'):  # doctor says it, in its own lines; set-up's check says what it can know
            stamp = install.STAMP.search(text)
            same = made == 'older' and stamp.group(1) == install.__version__
            if strict and not (same and re.findall(r'\w+', text[: stamp.start()]) == re.findall(r'\w+', src)):
                out.append(
                    "the kit's skill %s in %s is not the kit's current copy: run `factory install --tool %s` for its "
                    'tool, or remove it' % (folder.name, folder, tool or 'NAME')
                )
            continue
        if made == 'current':  # exactly what the kit writes now: never a clash
            continue
        if name.lower() in kit or folder.name.lower() in kit:
            new = shlex.quote(str(folder) + '-old')
            fix = (
                'import pathlib,re;p=pathlib.Path(%r);'
                "p.write_text(re.sub(r'(?m)^name:.*$',lambda m:%r,p.read_text(),count=1))"
                % (str(folder) + '-old/SKILL.md', 'name: %s-old' % folder.name)
            )
            out.append(  # the name inside the file and the folder's name both change: a tool may go by either
                'a skill of your own named %s is in %s and the kit has one of that name: a tool may read yours first. '
                'Rename it: mv %s %s && python3 -c %s' % (name, folder, shlex.quote(str(folder)), new, shlex.quote(fix))
            )
            continue
        near = sorted(k for k, w in kit.items() if len(w & words(desc)) >= SHARED)
        if near:
            out.append(
                "your skill %s does a job the kit's %s also does (%s): check which one the tool reads"
                % (name, near[0], desc[:80])
            )
    return out
