"""docs/INSTALL.md is held to the code and to the page it points at: the refusal that names the flag, and the item of
the real-run list that says how to check what the page could not confirm."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import firstrun

DOCS = Path(__file__).resolve().parent.parent / 'docs'
INSTALL = ' '.join((DOCS / 'INSTALL.md').read_text().split())
REAL_RUN = (DOCS / 'REAL-RUN.md').read_text()


class InstallSaysWhatItRefusesAndWhatToCheck(unittest.TestCase):
    def test_the_refusal_names_the_flag_and_the_page_does_too(self):
        said = firstrun.install_before_set_up()
        self.assertIn('--before-set-up', said)
        self.assertIn('Set-up has not been run in this folder', said)
        self.assertIn('The refusal names `--before-set-up`, which installs anyway', INSTALL)
        self.assertIn('a folder shared by every project (your home folder)', INSTALL)
        self.assertIn('a folder shared by every project', ' '.join(said.split()))

    def test_what_is_not_confirmed_points_at_the_item_that_checks_it(self):
        self.assertIn('The item "Where each tool keeps its skills" in [REAL-RUN.md](REAL-RUN.md) says', INSTALL)
        head = REAL_RUN.index('## Steps 1 and 2')
        after = REAL_RUN.index('## Steps 3 to 5')
        self.assertIn('2. **Where each tool keeps its skills.**', REAL_RUN[head:after])
        self.assertIn('set `install_targets` and nothing else changes', INSTALL)


if __name__ == '__main__':
    unittest.main()
