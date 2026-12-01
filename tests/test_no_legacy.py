"""The v0.2 kit is gone: no `extras/` tree, nothing in the kit imports its package (`factorykit`) or points
at its paths, every kit module still imports, and its history docs moved to docs/history with working links."""

import importlib
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import fake  # noqa: F401  (puts scripts/ on the path)

KIT = Path(__file__).resolve().parent.parent
SCAN = (
    'scripts',
    'tests',
    'examples',
    'docs',
    '.github',
    'README.md',
    'CONTRIBUTING.md',
    'SECURITY.md',
    'pyproject.toml',
)


def files():
    for top in SCAN:
        p = KIT / top
        for f in [p] if p.is_file() else sorted(p.rglob('*')):
            if (
                f.is_file()
                and f.suffix in ('.py', '.md', '.yml', '.yaml', '.json', '.sh', '.toml', '')
                and f != Path(__file__)
            ):
                if '__pycache__' not in f.parts and 'history' not in f.parts:
                    yield f


class NoLegacy(unittest.TestCase):
    def test_the_legacy_tree_is_gone(self):
        self.assertFalse((KIT / 'extras').exists())

    def test_nothing_imports_or_points_at_removed_code(self):
        bad = []
        for f in files():
            text = f.read_text(encoding='utf-8', errors='replace')
            # code and config may not name the removed package or paths; prose may tell the history but not link it
            pats = (
                (r'\]\([^)]*extras/',) if f.suffix == '.md' else (r'\bfactorykit\b', r'extras/legacy')
            )  # a `.toml` too: the lint's list of first-party packages
            for pat in pats:
                if re.search(pat, text):
                    bad.append('%s: %s' % (f.relative_to(KIT), pat))
        self.assertEqual(bad, [])

    def test_every_kit_module_imports(self):
        for package in _paths.CODE_FOLDERS:
            for f in sorted((KIT / 'scripts' / package).glob('*.py')):
                importlib.import_module(package if f.stem == '__init__' else '%s.%s' % (package, f.stem))

    def test_history_docs_are_kept_and_their_links_resolve(self):
        hist = KIT / 'docs' / 'history'
        for name in ('README.md', 'LEARNINGS-v0.2.md', 'REGISTER-v0.2.md', 'CYCLE-v0.2.md', 'PHASE0-v0.2.md'):
            self.assertTrue((hist / name).is_file(), name)
        for f in hist.glob('*.md'):
            for target in re.findall(r'\]\(([^)#\s]+)\)', f.read_text(encoding='utf-8')):
                if not re.match(r'[a-z]+://', target):
                    self.assertTrue((f.parent / target).exists(), '%s links to missing %s' % (f.name, target))


if __name__ == '__main__':
    unittest.main()
