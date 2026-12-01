"""docs/RUNNER.md says what the owner's standing orders do to a pass, and holds that to the code that reads them."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from management import controls
from test_commands_doc import commands

from sfk import controlled, runner

TEXT = ' '.join((Path(__file__).resolve().parent.parent / 'docs' / 'RUNNER.md').read_text().split())
SECTION = TEXT.split('## What the owner asks for while it runs', 1)[1].split('## The machine and the page', 1)[0]


class TheOwnersStandingOrders(unittest.TestCase):
    def test_every_command_it_names_exists_and_the_pass_reads_the_orders(self):
        for name in ('pause', 'first', 'other', 'pace', 'takeover', 'resume', 'roster'):
            self.assertIn('`factory %s`' % name, SECTION)
            self.assertIn(name, commands())
        self.assertEqual((controlled.PAUSE, controlled.FIRST, controlled.OTHER), ('pause', 'first', 'other'))
        source = Path(runner.__file__).read_text()
        self.assertIn('controls.in_force(cfg, root)', source)  # the pass reads what the owner asked for
        self.assertIn('choice.asked(cfg, root, held)', source)  # and the pace
        self.assertIn('with every record gone the tick behaves as if none had been made', controls.__doc__)
        self.assertIn('With every record gone the pass behaves as if none had been made', SECTION)
        self.assertIn("never reaches a gate, a check, an approval or a card's own rule", SECTION)


if __name__ == '__main__':
    unittest.main()
