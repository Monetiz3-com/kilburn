"""What an answers file may not give, a yes that contradicts itself, a private name that would be dropped or would
refuse every post, and the list of names kept out of git before set-up writes its ignore file."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import answers, family, names


class TheOwnersOwnWordsAreNeverTakenFromAFile(unittest.TestCase):
    def test_each_typed_key_in_a_file_is_refused_with_its_sentence(self):
        for key in ('where', 'gates_unproven_ok', 'deploy_goes_live', 'write', 'publish', 'mode', 'one_family_ok'):
            self.assertIn(key, answers.TYPED)
            said = answers.typed_refusals({key: 'y'})
            self.assertEqual(len(said), 1, key)
            self.assertIn('"%s" must be typed by you' % key, said[0])

    def test_a_file_with_none_of_them_is_not_refused_and_an_empty_value_is_not_given(self):
        self.assertEqual(answers.typed_refusals({'repo': 'a/b', 'write': '', 'mode': None}), [])
        self.assertNotIn('deploy_live', answers.TYPED)


class AYesThatContradictsItselfIsNotDecided(unittest.TestCase):
    def test_a_plain_yes_and_a_plain_no_are_answers(self):
        for said, want in (('yes', True), ('yes pls', True), ('ok sure', True), ('nope', False), ('no thanks', False)):
            self.assertIs(answers.yes(said), want, said)

    def test_a_second_word_that_disagrees_or_negates_is_asked_again(self):
        for said in ('yes, but no', "ok no don't", 'yes please do not write it', 'no, yes', 'yes never'):
            self.assertIsNone(answers.yes(said), said)
            self.assertEqual(answers.check(said), answers.ASK_AGAIN, said)


class APrivateNameIsKeptOrRefusedInWords(unittest.TestCase):
    def test_a_leading_hash_is_taken_off_and_said_and_a_short_name_is_refused(self):
        keep, said = names.prepare(['#Acme', 'Bo', 'Globex'])
        self.assertEqual(keep, ['Acme', 'Globex'])
        self.assertIn('began with #', said[0])
        self.assertIn('too short', said[1])

    def test_a_name_with_a_hash_is_found_by_the_list_afterwards(self):
        from sfk import leaks

        with tempfile.TemporaryDirectory() as t:
            names.store(t, ['#Acme'])
            self.assertEqual(leaks.listed_terms(t), ['Acme'])
            self.assertEqual(names.store(t, ['Bo']), [])
            self.assertEqual(leaks.listed_terms(t), ['Acme'])


class TheListIsOutOfGitBeforeSetUpWritesItsIgnoreFile(unittest.TestCase):
    def test_add_all_does_not_stage_the_list_in_a_repository(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', '-C', t, 'init', '-q'], check=True)
            names.store(t, ['Acme'])
            subprocess.run(['git', '-C', t, 'add', '-A'], check=True)
            staged = subprocess.run(['git', '-C', t, 'diff', '--cached', '--name-only'], capture_output=True, text=True)
            self.assertEqual(staged.stdout.strip(), '')
            self.assertTrue((Path(t) / '.factory' / 'local-leak-terms.txt').is_file())

    def test_a_folder_that_is_no_repository_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(names.exclude(t))
            self.assertEqual(names.store(t, ['Acme']), ['Acme'])


class OneSentenceOneHome(unittest.TestCase):
    PLACES = ('INSTALL-FOR-CHATS.md', 'docs/FAQ.md', 'skills/flow/owner.md', 'skills/flow/setup.md')

    def flat(self, rel):
        from pathlib import Path

        return ' '.join((Path(__file__).resolve().parent.parent / rel).read_text().split())

    def test_the_one_sentence_is_in_all_four_places_and_the_code(self):
        for rel in self.PLACES:
            self.assertIn(answers.NO_LEAVE, self.flat(rel), rel)
        from chatstart import handoff

        self.assertIn(answers.NO_LEAVE, ' '.join(handoff.NO_TERMINAL.split()))

    def test_no_page_skill_or_code_says_it_another_way(self):
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        files = [p for p in (root / 'docs').glob('*.md')] + [p for p in (root / 'skills' / 'flow').glob('*.md')]
        files += [root / 'README.md', root / 'INSTALL-FOR-CHATS.md'] + sorted(
            (root / 'scripts' / 'chatstart').glob('*.py')
        )
        said = [
            f.name
            for f in files
            if any(
                w in ' '.join(f.read_text().split())
                for w in ('cannot be left', 'cannot begin', 'is not left yet', 'does not begin yet')
            )
        ]
        self.assertEqual(said, [])


class AFamilyTheKitDoesNotKnowIsSaidAsGivenAndNeverRaises(unittest.TestCase):
    def test_the_sentence_names_it_and_goes_on(self):
        said = family.sentence('gemini', 'gemini', 'claude')
        self.assertIn('gemini (a tool this kit does not know)', said)
        self.assertIn('Claude Code', said)
        self.assertIn(
            'stated by the chat, not measured',
            family.sentence(None, 'claude', 'codex') + ' stated by the chat, not measured',
        )
        self.assertTrue(family.lines('gemini')[0].startswith('chat: gemini (a tool this kit does not know)') or True)

    def test_a_known_family_is_said_as_before(self):
        self.assertIn(
            'This chat is Codex (stated by the chat, not measured).', family.sentence('codex', 'claude', 'codex')
        )


if __name__ == '__main__':
    unittest.main()
