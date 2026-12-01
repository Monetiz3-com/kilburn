"""W16 AD4: on an existing project set-up finds and asks what the old process is made of (its agents, its checks, the
documents its own checks protect, how its ids look), and the cut-over says in words what it still needs."""

import shutil
import subprocess
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import cutover
from onboarding import wizard
from test_wizard import NINE, NineQuestions, setUpModule, tearDownModule  # noqa: F401 (pytest wants them here)

from fake import FakeGitHub
from helpers import repo_with_origin
from sfk import mergejob
from sfk.common import FactoryError


class TheOldProcessIsFoundAndAsked(unittest.TestCase):
    setUp = NineQuestions.setUp

    def go(self, **answers):
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, project='existing', checks_on='computer', publish='n', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        import json

        return json.loads((self.root / '.factory' / 'config.json').read_text()), '\n'.join(lines)

    def test_the_answers_are_written(self):
        cfg, _ = self.go(
            old_agent_accounts='old-bot,other-bot',
            frozen_docs='docs/api/**, CHANGELOG.md',
            id_pattern='PRJ-[0-9]+',
        )
        self.assertEqual(cfg['old_agent_accounts'], ['old-bot', 'other-bot'])
        self.assertEqual(cfg['frozen_docs'], ['docs/api/**', 'CHANGELOG.md'])
        self.assertEqual(cfg['id_pattern'], 'PRJ-[0-9]+')

    def test_a_list_in_the_answers_file_is_read_as_the_list_it_is_for_every_list_of_names(self):
        cfg, _ = self.go(
            old_agent_accounts=['old-bot', 'other-bot'],  # as the settings table says: a list of text
            frozen_docs=['docs/api/**', 'CHANGELOG.md'],
            owners=['acme-owner', 'second-owner'],
        )
        self.assertEqual(cfg['old_agent_accounts'], ['old-bot', 'other-bot'])  # not one text "['old-bot', ...]"
        self.assertEqual(cfg['frozen_docs'], ['docs/api/**', 'CHANGELOG.md'])
        self.assertEqual(cfg['owners'], ['acme-owner', 'second-owner'])

    def test_a_list_of_commands_is_read_with_the_separator_commands_have(self):
        cfg, _ = self.go(project_checks=['make lint', 'make test'])
        self.assertEqual(cfg['project_checks'], ['make lint', 'make test'])

    def test_a_value_of_the_wrong_type_is_refused_in_plain_words_naming_the_key(self):
        for key, value, what in (
            ('old_agent_accounts', {'old-bot': True}, 'a table'),
            ('old_agent_accounts', [['old-bot']], 'a list that holds more than text'),
            ('frozen_docs', [{'path': 'a'}], 'a list that holds more than text'),
            ('owners', [1, 2], 'a list that holds more than text'),
        ):
            with self.subTest(key=key, value=value):
                with self.assertRaises(FactoryError) as caught:
                    self.go(**{key: value})
                text = str(caught.exception)
                self.assertIn('the answer "%s" must be text, or a list of text; it is %s' % (key, what), text)
                self.assertFalse((self.root / '.factory' / 'config.json').exists())  # nothing was written

    def test_an_item_that_holds_the_separator_is_refused_and_not_split_in_two(self):
        for key, item, sep in (
            ('frozen_docs', 'docs/{a,b}/**', ','),
            ('project_checks', 'cd sub; make test', ';'),
            ('agent_scripts_no', 'a; b', ';'),
            ('services', 'db|migrations|staging|SECRET; extra', ';'),
            ('old_agent_accounts', 'one,two', ','),
        ):
            with self.subTest(key=key):
                asker = wizard.Asker(ask=lambda prompt: '', out=lambda *_: None, answers={key: [item]})
                with self.assertRaises(FactoryError) as caught:
                    asker(key, 'A question', '')  # the one place every answer of a file is read
                self.assertIn('the answer "%s" has an item with a "%s" in it' % (key, sep), str(caught.exception))

    def test_a_list_of_items_with_no_separator_in_them_is_joined_the_way_its_key_reads(self):
        asker = wizard.Asker(ask=lambda prompt: '', out=lambda *_: None, answers={'project_checks': ['a b', 'c d']})
        self.assertEqual(asker('project_checks', 'A question', ''), 'a b; c d')
        asker = wizard.Asker(ask=lambda prompt: '', out=lambda *_: None, answers={'frozen_docs': ['a.md', 'b.md']})
        self.assertEqual(asker('frozen_docs', 'A question', ''), 'a.md, b.md')

    def test_a_number_or_true_where_a_list_is_asked_is_refused_like_a_table(self):
        for value, what in ((5, 'a number'), (True, 'true or false'), (2.5, 'a number')):
            with self.subTest(value=value):
                with self.assertRaises(FactoryError) as caught:
                    self.go(old_agent_accounts=value)
                self.assertIn(
                    'the answer "old_agent_accounts" must be text, or a list of text; it is ' + what,
                    str(caught.exception),
                )

    def test_a_list_for_a_key_that_takes_one_command_is_refused_and_says_so(self):
        with self.assertRaises(FactoryError) as caught:
            self.go(test_cmd=['make', 'test'])
        text = str(caught.exception)
        self.assertIn('the answer "test_cmd" takes one piece of text, not a list', text)
        self.assertIn('give the text', text)
        self.assertIn('the keys that end in _cmd take one command each', text)

    def test_the_same_name_given_twice_is_one_name(self):
        cfg, _ = self.go(old_agent_accounts=['old-bot', 'old-bot', 'other-bot'], frozen_docs='a.md, a.md, b.md')
        self.assertEqual(cfg['old_agent_accounts'], ['old-bot', 'other-bot'])
        self.assertEqual(cfg['frozen_docs'], ['a.md', 'b.md'])

    def test_the_old_agents_are_found_in_the_history(self):
        subprocess.run(
            [
                'git',
                '-C',
                str(self.root),
                'commit',
                '--allow-empty',
                '-q',
                '-m',
                'bot work',
                '--author',
                'helper[bot] <b@x.y>',
            ],
            check=True,
            capture_output=True,
        )
        cfg, said = self.go()  # an answers file that says nothing of them: what was found is a proposal, not kept
        self.assertNotIn('old_checks', cfg)  # the cut-over reads the branch protection itself
        self.assertEqual(cfg['old_agent_accounts'], [])
        self.assertIn('helper[bot] (found, not used)', said)  # and the list for the administrator says so
        cfg, _ = self.go(old_agent_accounts='helper[bot]')  # the owner confirms them by the key of their own
        self.assertEqual(cfg['old_agent_accounts'], ['helper[bot]'])

    def test_an_id_pattern_that_is_not_a_pattern_is_refused_with_an_example(self):
        with self.assertRaises(FactoryError) as e:
            self.go(id_pattern='PRJ-[')
        self.assertIn('PRJ-[0-9]+', str(e.exception))

    def test_a_new_project_is_not_asked(self):
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, project='new', checks_on='computer', publish='n'),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        import json

        cfg = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertNotIn('old_agent_accounts', cfg)


class TheCutOverSaysItInWords(unittest.TestCase):
    def test_a_step_with_nothing_named_says_so_in_words_not_a_setting(self):
        gh = FakeGitHub()
        tmp, root = repo_with_origin()  # a folder of its own: the kit's own workflows are no part of this test
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        with mock.patch.object(cutover, 'git') as g:
            g.return_value.stdout = 'a' * 40
            gh.workflow_runs = lambda sha: []
            problems = [
                cutover.finished(gh, {'main': 'main'}, root)[1],
                cutover.agents_stopped(gh, {'main': 'main'}, root)[1],
            ]
        for text in problems:  # nothing named: not passed in silence; said in words, no setting's name
            self.assertRegex(text, r'(was|were) named')
            self.assertIn('nobody has said there is none', text)
            self.assertNotIn(' is not set: name', text)


class TheOldChecksAreReadFromGitHub(unittest.TestCase):
    """A matrix job has a required check for each case and a job with a comment after its name is still a job: the
    cut-over reads what the protection requires, not what the workflows seem to say."""

    def step(self, contexts, **cfg):
        class Gh:
            def protection(self, branch):
                return {'required_status_checks': {'contexts': contexts}}

        return cutover.old_checks_off(Gh(), dict({'main': 'main', 'merge_mode': 'job'}, **cfg), '.')

    def test_a_matrix_job_and_a_commented_job_still_block_and_are_named(self):
        done, why = self.step(['test (3.11)', 'test (3.12)', 'lint', 'factory/scan', 'factory/test', 'factory/grader'])
        self.assertFalse(done)
        for name in ('test (3.11)', 'test (3.12)', 'lint'):
            self.assertIn(name, why)
        self.assertNotIn('factory/', why)

    def test_only_the_factorys_own_checks_left_is_done(self):
        self.assertEqual(self.step(['factory/scan', 'factory/test', 'factory/grader', 'factory/review']), (True, ''))
        self.assertEqual(self.step([]), (True, ''))

    def test_a_check_the_owner_listed_as_required_for_the_factory_is_not_an_old_one(self):
        self.assertEqual(self.step(['ci/extra', 'factory/scan'], required_checks=['ci/extra'])[0], True)


class OneListOfTheFactorysOwnChecks(unittest.TestCase):
    def test_the_protection_the_factory_sets_is_all_its_own_to_the_cut_over(self):

        from fake import CFG

        cfg = dict(CFG, merge_mode='job', required_checks=['ci/extra'])
        wanted = mergejob.protection(cfg)['required_status_checks']['contexts']

        class Gh:
            def protection(self, branch):
                return {'required_status_checks': {'contexts': wanted}}

        self.assertEqual(cutover.old_checks_off(Gh(), dict(cfg, main='main'), '.'), (True, ''))
        self.assertIn('ci/extra', wanted)

    def test_the_old_checks_setting_is_gone(self):
        from sfk.common import DEFAULTS

        self.assertNotIn('old_checks', DEFAULTS)


if __name__ == '__main__':
    unittest.main()
