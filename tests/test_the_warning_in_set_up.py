"""Set-up itself says Kilburn has not yet run on a real project where the mode is chosen, and asks real work for the
owner's typed yes; the yes is kept in the settings, an answers file cannot give it, and a no keeps practice. Through
`wizard.run`, for an owner at a terminal and for a chat's answers file."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import warning
from onboarding import choose, wizard
from test_chat_words_in_setup import FILE, Setup

from sfk.common import FactoryError


class TheWarningWhereTheModeIsChosen(Setup):
    def asks_understood(self):
        return [q for q in self.asked if warning.UNDERSTOOD in q]

    def real(self, *typed):
        self.by_hand(
            [
                ('practice or real', 'real'),
                (choose.SAY[:30], choose.CONFIRM),
                typed,
                ('Write it', 'y'),
                ('Send the', 'n'),
            ]
        )

    def test_practice_shows_the_warning_once_and_asks_nothing_more(self):
        before = []  # the lines said when the mode question is asked
        self.by_hand([('practice or real', lambda: before.append(len(self.lines)) or 'practice'), ('Write it', 'y')])
        self.assertEqual('\n'.join(self.lines[: before[0]]).count(warning.NOT_REAL), 1)
        self.assertEqual(self.asks_understood(), [])
        self.assertNotIn('real_understood', self.written())

    def test_real_asks_for_the_typed_yes_and_the_settings_keep_it(self):
        self.real(warning.UNDERSTOOD, 'yes')
        self.assertEqual(len(self.asks_understood()), 1)
        self.assertEqual((self.written()['mode'], self.written()['real_understood']), ('real', True))

    def test_a_no_keeps_practice_and_says_so(self):
        for no in ('no', ''):
            with self.subTest(no=repr(no)):
                self.setUp()
                self.real(warning.UNDERSTOOD, no)
                self.assertEqual(len(self.asks_understood()), 1)
                self.assertIn(warning.KEEP, self.said())
                self.assertEqual(self.written()['mode'], 'practice')
                self.assertNotIn('real_understood', self.written())

    def test_an_answers_file_cannot_give_the_yes_and_the_chat_that_wrote_it_is_refused(self):
        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root,
                out=self.lines.append,
                answers=dict(FILE, understood='yes', write='y'),
                env={},
                file=True,
            )
        self.assertIn('"understood" must be typed by you, the owner', str(caught.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())


if __name__ == '__main__':
    unittest.main()
