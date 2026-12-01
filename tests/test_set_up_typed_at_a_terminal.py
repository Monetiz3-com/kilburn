"""`factory setup` typed at a terminal, with no answers file, goes through the kind of project (the kit says what it
found; it asks only when it cannot tell). The command line calls the wizard with its file flag set and no file
(`answers=None, file=True`); this calls it exactly so, with a person's replies, and the in-memory GitHub only where
set-up asks GitHub something."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_chat_words_in_setup import BASE, Setup


class TheKindOfProjectIsAskedAtATerminal(Setup):
    def test_the_command_without_a_file_goes_through_the_kind_of_project_and_says_it(self):
        def ask(prompt):
            self.asked.append(prompt)
            if 'Write it' in prompt:
                return 'n'
            return next((v for k, v in BASE if k in prompt), '')

        wizard.run(self.root, ask=ask, out=self.lines.append, answers=None, file=True, env={}, prove=lambda *a: [])
        self.assertIn('I treat this as an existing project', self.said())  # no file: the kit's own reading, said

    def test_a_file_that_leaves_project_out_is_still_refused(self):
        from test_chat_words_in_setup import FILE

        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root,
                ask=lambda p='': 'practice' if 'practice or real' in p else 'n',
                out=self.lines.append,
                answers=dict(FILE),
                file=True,
                env={},
            )
        self.assertIn('"project"', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
