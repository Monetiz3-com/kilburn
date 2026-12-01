"""A real git project built in a temporary folder, and `factory map ...` run on it through the real command entry."""

import io
import os
import subprocess
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory

from helpers import sh


class Repo:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix='map-'))
        sh('git', 'init', '-q', '-b', 'main', str(self.root))
        (self.root / '.git' / 'info' / 'exclude').write_text('.factory/state/\n')  # as a set-up project ignores it
        self.n = 0

    def git(self, *args):
        return sh('git', '-C', str(self.root), *args)

    def write(self, files, binary=False):
        for name, text in files.items():
            p = self.root / name
            if text is None:
                p.unlink()
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text if isinstance(text, bytes) else text.encode())
        return self

    def commit(self, files=None, in_tree=None):
        """`in_tree`: names a Mac's disk cannot hold (bytes that are not text) go into git's own tree, never on disk."""
        self.write(files or {})
        self.n += 1
        self.git('add', '-A')
        for name, text in (in_tree or {}).items():
            blob = (
                subprocess.run(
                    ['git', '-C', str(self.root), 'hash-object', '-w', '--stdin'],
                    input=text.encode(),
                    capture_output=True,
                )
                .stdout.decode()
                .strip()
            )
            self.git('update-index', '--add', '--cacheinfo', '100644,%s,%s' % (blob, name))
        self.git('commit', '-q', '--allow-empty', '-m', 'c%d' % self.n)
        return self.git('rev-parse', 'HEAD')

    def run(self, *args, root=None):
        """(exit code, text printed) of `factory map ARGS` run in this project."""
        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root or self.root)}), redirect_stdout(out):
            code = factory.main(['map'] + list(args))
        return code, out.getvalue()

    def folder(self, sha=None):
        sha = sha or self.git('rev-parse', 'HEAD')
        return self.root / '.factory' / 'state' / 'map' / sha[:12]

    def map(self, sha=None):
        import json

        return json.loads((self.folder(sha) / 'map.json').read_text())

    def area(self, aid, sha=None):
        import json

        return json.loads((self.folder(sha) / 'areas' / (aid + '.json')).read_text())

    def tree_bytes(self, sha=None):
        """Every file of the kept map and what it holds: the map's whole output, to compare two builds byte for byte."""
        base = self.folder(sha)
        return {str(p.relative_to(base)): p.read_bytes() for p in sorted(base.rglob('*')) if p.is_file()}


def many(prefix, count, text='x = 1\n' * 4):
    """`count` Python files, each different (the last line has its number and its folder): none is a copy."""
    return {'%s/f%03d.py' % (prefix, i): text + 'n = %d  # %s\n' % (i, prefix) for i in range(count)}


def git_available():
    return subprocess.run(['git', '--version'], capture_output=True).returncode == 0
