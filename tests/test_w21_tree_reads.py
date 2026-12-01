"""Every read of a file of the graded tree in the merge job goes through `tree_text` (which reads through the no-follow
`tree_read`): a link that leads out of the tree is refused, and nothing of the host file is read. A raw `.read_text()`
of a tree path added to `mergejob.py` fails this test until it is converted, or named here with the reason it is not a
tree read."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

SOURCE = Path(__file__).resolve().parent.parent / 'scripts' / 'sfk' / 'mergejob.py'
# the judge's interpreter's folder, a list of names a test file may call, and the hidden checks' folder
NOT_THE_TREE = (
    "return [(f.name, f.stat().st_size, f.name.endswith('.pth') and f.read_text(errors='replace')) for f in here]",
    "READERS |= {'open', 'read_text', 'read_bytes', 'find_spec'}",  # names a test file may call, not a call
    "line = (folder / (name + '.line')).read_text(errors='replace').strip().splitlines()[0][:200]",
)


class EveryReadOfTheTreeIsNoFollow(unittest.TestCase):
    def test_no_raw_read_of_a_tree_path_stands_in_the_merge_job(self):
        raw = [x.strip() for x in SOURCE.read_text().splitlines() if re.search(r'\.read_(text|bytes)\(|\bopen\(', x)]
        self.assertEqual([x for x in raw if x not in NOT_THE_TREE], [])

    def test_the_names_that_are_not_the_tree_are_still_there(self):
        text = SOURCE.read_text()
        self.assertTrue(all(any(x == y.strip() for y in text.splitlines()) for x in NOT_THE_TREE))


if __name__ == '__main__':
    unittest.main()
