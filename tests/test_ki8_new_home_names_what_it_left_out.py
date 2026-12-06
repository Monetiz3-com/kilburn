"""KI-8: the finished new home's report names each file the copy left out, under its reason, and for a file left
out as a secret says how to add it. It used to say only a count and a hash."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import command, newhome


def home_with(left):
    tmp = Path(tempfile.mkdtemp()).resolve()
    (tmp / '.git').mkdir()
    rec = dict(
        home=str(tmp),
        source='old',
        commit='c' * 40,
        dirty=[],
        left_out=left,
        steps={'copy': {'done': True, 'result': '3 files'}},
        left_out_hash=hashlib.sha256(json.dumps(left, sort_keys=True).encode()).hexdigest(),
    )
    newhome.write_state(tmp, rec)
    return tmp


class TheReportNamesWhatWasLeftOut(unittest.TestCase):
    def test_a_file_left_out_as_a_secret_is_named_with_how_to_add_it(self):
        home = home_with({'tests/fixtures/sample.env': 'secret', 'CLAUDE.md': 'tool'})
        said = '\n'.join(command.report(home))
        self.assertIn('tests/fixtures/sample.env', said)
        self.assertIn(newhome.KEEP_BACK, said)

    def test_no_secret_left_out_says_nothing_of_adding_one_by_hand(self):
        home = home_with({'CLAUDE.md': 'tool'})
        said = '\n'.join(command.report(home))
        self.assertNotIn('CLAUDE.md', said)  # the other reasons keep their lists in the plan, whole, not here
        self.assertNotIn(newhome.KEEP_BACK, said)

    def test_the_other_reasons_are_counted_and_the_report_says_where_every_file_is_listed(self):
        home = home_with({'a': 'tool', 'b': 'tool', 'c': 'link', 'd': 'kitown', 'e': 'look'})
        said = '\n'.join(command.report(home))
        for key, n in (('tool', 2), ('link', 1), ('kitown', 1), ('look', 1)):
            self.assertIn('%d under: %s' % (n, newhome.CAUSES[key]), said)
        self.assertIn("in the plan's file and in what your yes showed", said)
        self.assertNotIn('\n    a\n', said)  # the names stay in the plan: only the secrets are named here


if __name__ == '__main__':
    unittest.main()
