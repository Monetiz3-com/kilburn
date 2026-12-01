"""Two accounts at the very first set-up: a "y" ends in a written setting, and the summary says in one sentence that a
review from the owner's own login is never their approval (only when the pool is two)."""

import _paths  # noqa: F401  (puts scripts/ on the import path)

from projectasks import projectqs
from test_chat_words_in_setup import Setup

SENTENCE = (
    'When account two is your own login, a GitHub review from it never counts as your approval as the owner: you '
    'approve through the records (the press on the status page, or the typed command), never by a review.'
)


class TwoAccountsAtTheFirstSetUp(Setup):
    def test_a_y_at_the_first_set_up_is_written_and_the_sentence_is_printed(self):
        self.by_hand([('Use two GitHub accounts', 'y'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['accounts_pool'], 'two')
        self.assertIn(SENTENCE, self.said())
        self.assertNotIn('PROBLEM', self.said())  # no refusal of the two accounts at the first set-up

    def test_three_accounts_never_print_it(self):
        self.by_hand([('Use two GitHub accounts', 'n'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertNotIn(SENTENCE, self.said())
        self.assertNotIn('accounts_pool', self.written())

    def test_the_words_are_one_constant_beside_the_other_two_accounts_words(self):
        self.assertEqual(projectqs.OWN_LOGIN_SAYS, SENTENCE)
        self.assertIn(projectqs.OWN_LOGIN_SAYS, projectqs.POOL_SAYS)
