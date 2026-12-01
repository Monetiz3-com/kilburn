"""A document the owner froze may not be changed by any change of the factory: the merge job refuses a build and a spec
that touches one, in words that name the document and the owner's answer."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE, manifest

from repo_helpers import Project

SAID = 'is a document you asked the factory never to touch'


class FrozenDocumentsAreOutOfScopeForEveryChange(unittest.TestCase):
    def test_a_build_that_changes_a_frozen_document_is_refused_even_inside_its_paths(self):
        p = Project({'frozen_docs': ['src/legacy/**']}, files=dict(FEATURE, **{'src/legacy/spec.md': 'theirs\n'}))
        p.pr('T1', {'src/feature.txt': 'done\n', 'src/legacy/spec.md': 'ours\n'})
        lines, _ = p.run()
        self.assertIn('out of scope: src/legacy/spec.md ' + SAID, lines[0])
        self.assertEqual(p.gh.merges, [])

    def test_the_same_build_without_the_frozen_document_lands(self):
        p = Project({'frozen_docs': ['src/legacy/**']}, files=dict(FEATURE, **{'src/legacy/spec.md': 'theirs\n'}))
        p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, _ = p.run()
        self.assertIn('merged: Task: T1', lines[0])

    def test_a_spec_that_changes_a_frozen_document_is_refused_too(self):
        p = Project({'frozen_docs': ['docs/legacy/**']}, files={'docs/legacy/notes.md': 'theirs\n'})
        spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh'))
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n', 'docs/legacy/notes.md': 'x\n'}))
        lines, _ = p.run()
        self.assertIn('docs/legacy/notes.md ' + SAID, lines[0])


if __name__ == '__main__':
    unittest.main()
