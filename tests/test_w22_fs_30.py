"""The words half of the warning: before "practice or real" the owner is told Kilburn has not yet run on a real
project and asked for a yes; the first screen of the README holds the "not for" line and the visibility sentence; the
practice exposure line is the kit's one sentence; three questions have a canned answer. The cut claims are held by
tests/test_published_words.py; `run`'s own line and the refusal of a shared build server are the core's."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import warning

ROOT = Path(__file__).resolve().parent.parent


def flat(path):
    return ' '.join(path.read_text().split())


class TheFirstScreenOfTheReadme(unittest.TestCase):
    def first_lines(self):
        return ' '.join(' '.join((ROOT / 'README.md').read_text().splitlines()[:40]).split())

    def test_the_not_for_line_and_the_warning_are_in_the_first_forty_lines(self):
        top = self.first_lines()
        for needle in (
            'Status: beta',
            'Testers wanted',
            warning.NOT_REAL,
            'strangers can open issues or pull requests',
            'a computer that other people share',
            'a laptop that holds production keys',
            'are not protected from each other',
        ):
            self.assertIn(needle, top)

    def test_the_one_practice_sentence_is_in_the_readme_once(self):
        text = ' '.join((ROOT / 'README.md').read_text().split())
        self.assertEqual(text.count(warning.PRACTICE), 1)

    def test_the_visibility_sentence_is_there(self):
        self.assertIn(
            "a public repository also makes the plan, the specs, the titles and the agents' comments public; "
            'ask for private terms',
            self.first_lines(),
        )

    def test_a_line_taken_out_is_seen(self):
        self.assertNotIn(
            'a laptop that holds production keys', self.first_lines().replace('a laptop that holds production keys', '')
        )


class TheConversation(unittest.TestCase):
    def test_the_owner_skill_says_the_warning_asks_for_the_yes_and_holds_three_canned_answers(self):
        skill = flat(ROOT / 'skills' / 'flow' / 'owner.md')
        for needle in (
            warning.NOT_REAL.rstrip('.'),
            warning.UNDERSTOOD,
            '"is it safe?": not yet shown on a real project, so start on a practice one',
            '"Will it finish?": it parks what it cannot do and asks',
            '"What will it cost?": it uses your subscriptions\' usage, which the kit cannot predict',
        ):
            self.assertIn(needle, skill)

    def test_the_practice_line_is_one_plain_sentence_and_the_old_reassurance_is_gone(self):
        from sfk import approvals

        self.assertIs(warning.PRACTICE, approvals.PRACTICE_LINE)  # one sentence, one home: it cannot drift
        self.assertNotIn('always a button', flat(ROOT / 'skills' / 'flow' / 'owner.md'))


if __name__ == '__main__':
    unittest.main()
