"""Adoption's record of the names a document gives to files: a name that is only the tail of a package-relative path is
found, not "not there", and the count says documents when it says documents."""

import copy
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_page import commit

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from helpers import repo_with_origin


class Names(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg, self.gh = copy.deepcopy(CFG), FakeGitHub()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        for path in ('services/billing/src/pkg/ledger.py', 'services/web/src/pkg/page.py', 'services/a/util/io.py'):
            commit(self.root, path, 'x = 1\n', 1_700_000_000)
        commit(self.root, 'services/b/util/io.py', 'y = 2\n', 1_700_000_001)

    def facts(self, text):
        commit(self.root, 'docs/PLAN.md', text, 1_700_000_005)
        return adopt.as_is(self.root, self.cfg, self.gh)

    def test_names_that_resolve_by_their_tail_to_one_file_are_found_and_not_listed_as_missing(self):
        f = self.facts('See `src/pkg/ledger.py`, `src/pkg/page.py` and `pkg/ledger.py`.\n')
        self.assertEqual(f['disagreements'], [])
        self.assertEqual(f['documents_counted']['found_by_tail'], 3)

    def test_a_name_that_could_be_one_of_several_files_is_not_called_missing_and_is_counted_apart(self):
        f = self.facts('See `util/io.py`.\n')
        self.assertEqual(f['disagreements'], [])
        self.assertEqual(f['documents_counted']['could_be_several'], 1)

    def test_a_name_that_resolves_to_no_file_is_still_not_there(self):
        f = self.facts('See `src/pkg/gone.py`.\n')
        self.assertEqual([(d['doc'], d['names']) for d in f['disagreements']], [('docs/PLAN.md', 'src/pkg/gone.py')])

    def test_one_document_naming_three_missing_files_is_one_document_in_the_count(self):
        f = self.facts('`a/one.py` `a/two.py` `a/three.py`\n')
        (group,) = f['disagreements']  # one row for the area, counted in documents
        self.assertEqual(group['count'], 1)
        self.assertEqual(f['disagreements_counted']['findings'], 3)


if __name__ == '__main__':
    unittest.main()
