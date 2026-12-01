"""What the owner is told when the project's own tests do not pass in set-up's proof: one of five causes, in the same
words as ever (the text of each is held here, character for character), and a secret in the output of the tests is
withheld. Through the function set-up's proof calls (`onboarding.redwords.why_red`)."""

import unittest

import _paths  # noqa: F401

from onboarding import redwords

CFG = {'test_timeout_minutes': 10, 'test_cmd': 'make test-all-the-things'}
TOKEN = 'ghp_' + 'a1B2c3D4e5' * 3 + 'a1B2c3'  # built at run time: never a token in the file
CASES = {
    'slow': (
        (124, 601.4, ''),
        (
            'Your tests took longer than the time limit: the limit is 10 minutes and they were stopped after '
            '601 seconds (the command run was `make test-all-the-things`). The proof of the gate was not '
            'finished, so nothing is shown proved; a change could not be judged if its tests never finish. '
            'Make them faster or raise the time limit (test_timeout_minutes), then run set-up again.'
        ),
    ),
    'missing_named': (
        (127, 1, 'sh: 1: turbo: not found\n'),
        (
            'The test command could not be run: the command was not found (turbo). So nothing was tested. '
            'Install what it needs or give set-up a different test command, then run set-up again.'
        ),
    ),
    'missing_unnamed': (
        (2, 1, 'Command Not Found'),
        (
            'The test command could not be run: the command was not found (make test-all-the-things). So '
            'nothing was tested. Install what it needs or give set-up a different test command, then run '
            'set-up again.'
        ),
    ),
    'no_service': (
        (1, 3, 'dial tcp 127.0.0.1:5432: Connection refused'),
        (
            'Your tests could not reach the services they need: the connection was refused. The servers did '
            'not start, so this says nothing about your code. Start the services (or change the test command '
            'so it starts them), then run set-up again.'
        ),
    ),
    'fails': (
        (1, 3, 'one\ntwo\nthree\nfour FAIL: test_x\n'),
        (
            'Your tests fail on your project as it is (two | three | four FAIL: test_x). A new change could '
            'not be told apart from this failure. Fix them or give set-up a different test command, then run '
            'set-up again.'
        ),
    ),
    'secret': (
        (1, 3, 'token %s leaked\n' % TOKEN),
        (
            'Your tests fail on your project as it is (token (withheld: looks like a secret) leaked). A new '
            'change could not be told apart from this failure. Fix them or give set-up a different test '
            'command, then run set-up again.'
        ),
    ),
}


class TheWordsOfARedProof(unittest.TestCase):
    def test_each_cause_is_said_in_the_same_words_as_ever(self):
        for name, (args, said) in CASES.items():
            self.assertEqual(redwords.why_red(CFG, *args), said, name)

    def test_a_secret_in_the_output_of_the_tests_is_withheld(self):
        self.assertNotIn(TOKEN, redwords.why_red(CFG, 1, 3, 'token %s leaked' % TOKEN))


if __name__ == '__main__':
    unittest.main()
