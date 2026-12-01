"""The owner's answers on the way to set-up: the yes parser, the place and the template of the answers file, the order
and the words that keep an owner from being steered into practice mode, and the typed words no file may give. Through
the real command and the pages the chat reads; the wizard's own use of them is a hook that lane P holds."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import answers

from helpers import precheck_online

ROOT = Path(__file__).resolve().parent.parent


def template_run():
    with tempfile.TemporaryDirectory() as t:
        project = Path(t) / 'project'
        project.mkdir()
        r = subprocess.run(
            precheck_online('--template'),
            env=dict(os.environ, HOME=t),
            cwd=str(project),
            capture_output=True,
            text=True,
            check=False,
        )
        return r.returncode, r.stdout + r.stderr, project


class Yes(unittest.TestCase):
    def test_a_leading_word_is_the_answer(self):
        for text in ('yes pls', 'ok', 'Sure!', 'y', 'yep, go', 'YES'):
            self.assertIs(answers.yes(text), True, text)
        for text in ('nope', 'n', 'No thanks', 'nah'):
            self.assertIs(answers.yes(text), False, text)

    def test_what_is_neither_is_asked_again_in_plain_words(self):
        for text in ('', 'maybe', 'write it', '???'):
            self.assertIsNone(answers.yes(text), text)
            self.assertEqual(answers.check(text), answers.ASK_AGAIN)
        self.assertIsNone(answers.check('yes pls'))

    def test_the_write_question_defaults_to_no(self):
        self.assertEqual(json.loads(answers.template())['write'], '')
        self.assertIn('the default is n', answers.KEYS['write'])
        self.assertIsNot(answers.yes(''), True)


class File(unittest.TestCase):
    def test_the_command_names_one_place_outside_the_project_and_every_key(self):
        code, out, project = template_run()
        self.assertEqual(code, 0)
        place = answers.place(project)
        self.assertIn(str(place), out)
        self.assertNotIn(str(project) + os.sep, str(place))
        self.assertEqual(place.parent.parent, project.resolve().parent)
        self.assertIn('never holds a token or a password', out)
        self.assertIn('The owner runs `factory setup --answers', out)
        self.assertIn('set-up deletes the file when it ends', out)
        self.assertIn('The kit decides these from the project', out)
        body = out[out.index('{') :]
        self.assertEqual(sorted(json.loads(body)), sorted(answers.KEYS))

    def test_the_template_holds_every_key_the_wizard_asks_by_name(self):
        src = (ROOT / 'scripts' / 'onboarding' / 'wizard.py').read_text()
        asked = set(re.findall(r"\b(?:a|asker)\(\s*\n?\s*'([a-z_0-9]+)'", src))
        # every key the wizard asks is in the template (a chat can know it), typed by the owner only (refused from a
        # file), or decided by the kit and said so in the template's own words: a new asked key is in none, and fails
        gone = asked - set(answers.KEYS) - set(answers.TYPED) - set(answers.KIT_DECIDES)
        self.assertEqual(sorted(gone), [], 'a key the wizard asks is in none of KEYS, TYPED and KIT_DECIDES')
        self.assertEqual(sorted(set(answers.KIT_DECIDES) & (set(answers.KEYS) | set(answers.TYPED))), [])

    def test_a_name_with_a_space_gets_a_suggestion(self):
        self.assertEqual(answers.suggest_owner('Jo Smith'), 'jo-smith')
        self.assertEqual(answers.suggest_owner('owner, Jo Smith'), 'owner,jo-smith')
        self.assertEqual(answers.suggest_owner('owner'), '')

    def test_the_typed_words_are_never_taken_from_a_file(self):
        self.assertEqual(
            answers.typed_in({'where': 'this computer', 'repo': 'a/b', 'gates_unproven_ok': 'y'}),
            ['gates_unproven_ok', 'where'],
        )
        self.assertEqual(answers.typed_in({'repo': 'a/b'}), [])


class Steering(unittest.TestCase):
    def test_no_landing_account_ends_in_the_offer_to_stop_never_practice(self):
        said = answers.landing_words(False)
        self.assertIn('real work waits', said)
        self.assertIn('or stop here', said)
        self.assertIn('not the safe choice', said)
        self.assertEqual(answers.landing_words(True), '')

    def test_one_account_is_told_at_once_that_practice_needs_two_at_least_and_the_demo_none(self):
        said = ' '.join(answers.opening(1, True))
        self.assertIn('Practice mode needs two GitHub accounts at least; three is the stronger arrangement', said)
        self.assertIn('the demo (`factory demo`) needs none', said)
        self.assertEqual(answers.opening(3, True), [])

    def test_no_terminal_is_told_approving_needs_one(self):
        self.assertIn('Approving needs a terminal window on your computer', ' '.join(answers.opening(3, False)))

    def test_the_mode_line_says_when_the_owner_did_not_choose(self):
        self.assertEqual(answers.mode_line('practice', False), 'mode: practice (you did not choose)')
        self.assertEqual(answers.mode_line('real', True), 'mode: real')

    def test_an_unknown_login_names_the_account_to_create_and_is_never_invented(self):
        self.assertIn('Create the account on GitHub', answers.unknown_login('reviewer'))

    def test_a_no_to_a_deploy_question_needs_the_owners_typed_words_when_signs_were_found(self):
        self.assertIn('in your own typed words', answers.live_no_refused('no', ['a workflow that deploys'], False))
        self.assertTrue(answers.live_no_refused('no', ['a workflow that deploys'], False))
        self.assertEqual(answers.live_no_refused('no', ['a workflow that deploys'], True), '')
        self.assertEqual(answers.live_no_refused('no', [], False), '')
        self.assertEqual(answers.live_no_refused('yes', ['a workflow that deploys'], False), '')


class Pages(unittest.TestCase):
    def skill(self):
        return ' '.join((ROOT / 'skills' / 'flow' / 'setup.md').read_text().split())

    def test_the_skill_asks_the_landing_account_first_and_never_steers_into_practice(self):
        t = self.skill()
        self.assertLess(t.index('the account that lands work, FIRST'), t.index('the builder and reviewer logins'))
        self.assertLess(
            t.index('the builder and reviewer logins'), t.index('then real or practice with where the agents run')
        )
        for said in (
            'real work waits and offer to stop, never practice as the safe choice',
            '"whatever is safe" is never practice on a real project',
            'practice mode needs two accounts at least, three is stronger',
            '`factory demo` is the path that needs none',
            'approving needs a terminal window on your computer',
            '"mode: practice (you did not choose)"',
            'is typed, never a file',
            '"write it" defaults to no',
        ):
            self.assertIn(said, t)

    def test_the_skill_hands_the_setup_line_to_the_owner_and_never_runs_it(self):
        t = self.skill()
        self.assertIn('hand the owner `factory setup --answers FILE` to run', t)
        self.assertNotIn('Run `factory setup --answers', t)


if __name__ == '__main__':
    unittest.main()
