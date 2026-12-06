"""Sets the version a release publishes in every place that holds it: `python3 scripts/releasing/setversion.py 0.9.2` in
the working folder. It reads the current version from the code, refuses a version that is not `X.Y.Z` or is lower than
the current one, sets the code, `pyproject.toml` and `uv.lock`, finds every tracked page outside `changes/` that holds
the sentence "Version X.Y.Z." and changes it there, prints each file, and exits 1 when a file was not changed. With
`--ceiling` in place of a version it sets the core's ceiling, as CONTRIBUTING.md states it after `factory ceilings
--write`, in the sentence of README.md that names it. Whether a release may be made is decided in the core; this only
writes the number."""

import importlib.util
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # the import below would cache the code file it rewrites within the same second
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # run by its file: the kit's own way to start git
from sfk.common import run  # noqa: E402

CODE = 'scripts/sfk/__init__.py'


def set_version(root, new, out=print):
    """Sets `new` in every home of the version under `root`; returns how many files were not changed (1: refused)."""
    root = Path(root)
    old = re.search(r"__version__ = '(.+?)'", (root / CODE).read_text(encoding='utf-8')).group(1)
    as_tuple = lambda v: tuple(map(int, v.split('.')))  # noqa: E731
    if not re.fullmatch(r'\d+\.\d+\.\d+', new) or as_tuple(new) < as_tuple(old):
        out('The version to publish is X.Y.Z and not lower than the current one (%s): %s is not.' % (old, new))
        return 1
    edits = [
        ('pyproject.toml', r'(?m)^version = ".*"$', 'version = "%s"' % new),
        (CODE, r"(?m)^__version__ = '.*'$", "__version__ = '%s'" % new),
        ('uv.lock', r'(name = "kilburn"\nversion = )".*"', r'\g<1>"%s"' % new),
    ]
    for name in run(['git', 'ls-files', '*.md'], cwd=str(root)).stdout.split():
        if not name.startswith('changes/') and 'Version %s.' % old in (root / name).read_text(encoding='utf-8'):
            edits.append((name, re.escape('Version %s.' % old), 'Version %s.' % new))
    bad = 0
    for name, pattern, put in edits:
        text, n = re.subn(pattern, put, (root / name).read_text(encoding='utf-8'))
        with open(root / name, 'w', encoding='utf-8', newline='\n') as f:  # run by its file: no `hostos`
            f.write(text)
        if name.endswith('.py'):  # a cache of the old text, made in the same second, would still be taken as valid
            beside = (root / name).parent.glob('__pycache__/%s.*.pyc' % Path(name).stem)
            mine = Path(importlib.util.cache_from_source(str((root / name).resolve())))  # Apple's Python: elsewhere
            for cached in [*beside, mine]:
                if cached.exists():
                    cached.unlink()
        out(name + (' set to ' + new if n else ' NOT CHANGED: look at the file by hand'))
        bad += not n
    return bad


def follow_ceiling(root, out=print):
    """README's sentence "a ceiling of N lines" says the core's ceiling that CONTRIBUTING.md states; returns 1 when it
    could not be set."""
    from maintainers.ceilings import stands

    root = Path(root)
    number = stands((root / 'CONTRIBUTING.md').read_text(encoding='utf-8')).get('core')
    text = (root / 'README.md').read_text(encoding='utf-8')
    new, n = re.subn(r'(ceiling of )[\d,]+( lines)', lambda m: m[1] + format(number or 0, ',') + m[2], text, count=1)
    with open(root / 'README.md', 'w', encoding='utf-8', newline='\n') as f:  # run by its file: no `hostos`
        f.write(new)
    out(
        'README.md core ceiling set to %s' % format(number or 0, ',')
        if n and number
        else 'README.md core ceiling NOT CHANGED: look at it'
    )
    return int(not (n and number))


if __name__ == '__main__':
    args = sys.argv[1:]
    sys.exit(
        follow_ceiling('.')
        if args == ['--ceiling']
        else set_version('.', args[0])
        if len(args) == 1
        else print(__doc__.split('\n')[0]) or 1
    )
