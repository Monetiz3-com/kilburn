"""What set-up and doctor say at the end of a first day, through their own functions: the model-access line (which
needs a sign-in file only where a container is used), the words of a refused set-up, the folder block, the test
command, and the small words an owner reads."""

import copy
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from onboarding import wizard
from reporting import accessline
from test_wizard import setUpModule, tearDownModule  # noqa: F401  (a file takes both or neither)

from fake import CFG


def cfg(mode='practice', **sandbox):
    c = copy.deepcopy(CFG)
    c['mode'] = mode
    c['sandbox'] = dict(sandbox)
    return c


class TheAccessLine(unittest.TestCase):
    """A tool signed in on this computer is no problem where no container is used, whatever file it keeps."""

    def test_practice_mode_with_no_container_is_never_a_problem_for_want_of_a_file(self):
        with mock.patch.dict('os.environ', {'HOME': '/nonexistent-home'}), mock.patch.object(sys, 'platform', 'linux'):
            problem, line = accessline.access_line(cfg('practice'), {})
        self.assertFalse(problem)
        self.assertIn('your own tool sign-ins on this computer', line)

    def test_real_work_on_this_computer_is_no_problem_either(self):
        c = cfg('real', where='this-computer')
        with mock.patch.dict('os.environ', {'HOME': '/nonexistent-home'}), mock.patch.object(sys, 'platform', 'linux'):
            problem, line = accessline.access_line(c, {})
        self.assertFalse(problem, line)
        self.assertIn('your own tool sign-ins on this computer', line)

    def test_a_container_without_a_file_is_a_problem_and_a_mac_is_told_the_keychain_and_the_token(self):
        c = cfg('practice', runtime='docker', image='x')
        with mock.patch.dict('os.environ', {'HOME': '/nonexistent-home'}), mock.patch.object(sys, 'platform', 'darwin'):
            problem, line = accessline.access_line(c, {})
        self.assertTrue(problem)
        self.assertIn('Keychain', line)
        self.assertIn('CLAUDE_CODE_OAUTH_TOKEN', line)
        lines = []
        with mock.patch.dict('os.environ', {'HOME': '/nonexistent-home'}):
            accessline.doctor_lines(c, lines.append)
        self.assertNotIn('No agent can reach its model tool', ' '.join(lines))


class ARefusedSetUp(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def refused(self):
        from fake import FakeGitHub
        from sfk.common import FactoryError

        lines, runner, builder = [], FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')

        def refuse(*a, **k):
            raise FactoryError('GitHub is not answering')

        with mock.patch.object(wizard.publishing, 'publish', refuse):
            wizard.run(
                self.root,
                out=lines.append,
                answers=test_wizard.NINE,
                env={},
                prove=lambda *a: [],
                gh=(runner, builder),
            )
        return ' '.join(lines)

    def test_it_says_what_it_keeps_outside_the_project_and_each_thing_it_names_is_there(self):
        from freshstart import older

        from sfk import approvals

        store = self.root.parent / '.factory-records' / 'widgets' / 'approvals'  # where NINE's answers put the records
        store.mkdir(parents=True)
        (store / 'earlier-answer.json').write_text('{}')  # an answer an earlier run of set-up recorded
        approvals.make_key(store)  # the key an earlier run made
        older.kept_path(self.root).write_text('0' * 64)  # the kit's copy of the settings' digest
        said = self.refused()
        self.assertIn('Nothing in your project was kept', said)
        self.assertNotIn('Nothing was kept', said)
        found = re.search(
            r'Kept on this computer, outside your files, for the next run to go on from: (.*?)\.(?: |$)', said
        )
        self.assertTrue(found, said)
        named = re.findall(r'\((/[^)]+)\)', found.group(1))
        self.assertTrue(named, found.group(1))
        for path in named:
            self.assertTrue(os.path.exists(path), path)  # what it says is kept is there

    def test_with_nothing_kept_beside_the_project_it_says_nothing_more(self):
        from onboarding import firstrun

        self.assertEqual(firstrun.kept(self.root, {}), '')


for _n in [n for n in dir(test_wizard.NineQuestions) if n.startswith('test_')]:
    setattr(ARefusedSetUp, _n, None)


class TheTestCommandIsTheProjectsOwnProgram(unittest.TestCase):
    """A Node project's test command is run by the program the project uses, never by npm because it is the default."""

    def project(self, files):
        import json
        import tempfile

        root = Path(tempfile.mkdtemp())
        (root / 'package.json').write_text(json.dumps(files.pop('package.json')))
        for name, text in files.items():
            (root / name).write_text(text)
        return root

    def test_pnpm_by_its_lock_file_or_by_the_package_files_own_word_and_yarn_too(self):
        from projectasks import projectchecks, testsfound

        from sfk import gates

        scripts = {'scripts': {'test': 'jest', 'lint': 'eslint .'}}
        for what, files, program in (
            ('a pnpm lock file', {'package.json': scripts, 'pnpm-lock.yaml': ''}, 'pnpm'),
            (
                'packageManager pnpm and no lock file',
                {'package.json': dict(scripts, packageManager='pnpm@9.1.0')},
                'pnpm',
            ),
            ('packageManager yarn', {'package.json': dict(scripts, packageManager='yarn@4.0.0')}, 'yarn'),
            ('nothing said', {'package.json': scripts}, 'npm'),
        ):
            root = self.project(dict(files))
            self.assertEqual(testsfound.manager(root, ('npm', 'npm test', '')), (program, program + ' test'), what)
            self.assertEqual(gates.find_test_cmd(root), program + ' test', what)
            offered, _, _ = projectchecks.check_found(root)
            self.assertEqual([c for c in offered if c.endswith('test')], [program + ' test'], what)
            self.assertIn(program + ' run lint', offered, what)

    def test_bun_runs_the_script_by_name_because_its_own_test_runner_ignores_it(self):
        from projectasks import projectchecks, testsfound

        from sfk import gates

        root = self.project({'package.json': {'scripts': {'test': 'jest'}}, 'bun.lockb': ''})
        self.assertEqual(testsfound.manager(root, ('npm', 'npm test', '')), ('bun', 'bun run test'))
        self.assertEqual(gates.find_test_cmd(root), 'bun run test')
        self.assertEqual([c for c in projectchecks.check_found(root)[0] if 'test' in c], ['bun run test'])


class TheFolderBlockSaysItOnceAndCorrectly(unittest.TestCase):
    def test_a_block_caused_by_what_the_tool_says_it_loaded_does_not_send_the_chat_to_the_folder_it_is_in(self):
        from chatstart import precheck

        lines = precheck.blocked_lines((0, 0, 0), (9, 9, 9), (3, 3, 3))  # the chat states more than the limit; no file
        text = ' '.join(lines)
        self.assertIn('BLOCKED (folder)', text)
        self.assertNotIn('open a new chat in a new empty folder', text)
        self.assertIn('none of it is in this folder or above it', text)
        self.assertIn('ask the tool which files it loaded', text)


if __name__ == '__main__':
    unittest.main()


class TheSmallWordsAnOwnerReads(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def written(self, **answers):
        self.assertEqual(
            wizard.run(
                self.root,
                out=lambda x: None,
                answers=dict(test_wizard.NINE, **answers),
                env={},
                prove=lambda *a: [],
            )
            or 0,
            0,
        )
        import json

        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def test_the_name_of_a_tool_is_accepted_for_its_family_everywhere(self):
        got = self.written(builder_model='claude-code', reviewer_model='codex')
        self.assertEqual([got['models'][s]['family'] for s in ('secondary', 'primary')], ['claude', 'gpt'])
        self.assertEqual(wizard._family('Codex'), 'gpt')
        self.assertEqual(wizard._family('claude code'), 'claude')

    def test_a_name_that_is_no_tool_is_still_refused_with_the_words_that_are_accepted(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as why:
            self.written(builder_model='gemini')
        self.assertIn('answer one of: claude, gpt', str(why.exception))

    def test_nobody_is_offered_as_the_owner_when_no_login_is_known(self):
        from sfk.common import FactoryError

        with mock.patch.object(wizard, 'signed_in_login', return_value=''):
            with self.assertRaises(FactoryError) as why:
                self.written(owners='')
        self.assertIn('someone has to approve', str(why.exception))

    def test_a_count_of_one_is_said_in_the_singular(self):
        import types

        def git(cmd, **_):
            return types.SimpleNamespace(stdout='1\n' if 'rev-list' in cmd else 'a.py\n', returncode=0)

        with mock.patch.object(wizard, 'run_command', git):
            seen = wizard.detect_project(self.root)[1]
        self.assertIn('I found 1 commit, 1 file with a code ending', seen)

    def test_the_answers_a_file_left_out_are_named_in_words(self):
        from chatstart import answers as chat

        said = chat.default_words(
            {'format_cmd', 'owners'},
            {'format_cmd': "Command that formats a file the way your own checks want it ('-')"},
        )
        self.assertIn('command that formats a file the way your own checks want it', said)
        self.assertIn('owners', said)
        self.assertNotIn('format_cmd', said)

    def test_the_count_of_accounts_before_any_is_named_is_what_the_computer_shows(self):
        from chatstart import setupsays

        said = []
        setupsays.opening(said.append, {}, 'olive', terminal=True)
        self.assertIn('this computer shows 1 so far', ' '.join(said))
        self.assertNotIn('and you have 1', ' '.join(said))
        told = []
        setupsays.opening(told.append, {}, 'olive', terminal=True, given={'builder': 'b'})
        self.assertIn('and you have 2', ' '.join(told))

    def test_a_real_set_up_is_not_told_to_start_on_a_practice_one(self):
        from chatstart import handoff, warning

        lines = handoff.write(self.root, {'mode': 'real'}, 'existing project', 'merge the pull request')
        self.assertIn(warning.KNOWN, lines)
        self.assertNotIn(warning.NOT_REAL, lines)
        lines = handoff.write(self.root, {'mode': 'practice'}, 'existing project', 'merge the pull request')
        self.assertIn(warning.NOT_REAL, lines)


for _n in [n for n in dir(test_wizard.NineQuestions) if n.startswith('test_')]:
    setattr(TheSmallWordsAnOwnerReads, _n, None)


class AValueFoundInAnOlderFileIsSaidInWordsAndNotInThePrograms(unittest.TestCase):
    def test_a_command_a_list_and_a_table_have_no_brackets_or_quotes(self):
        from freshstart import older

        old = {
            'builder_command': ['codex', 'exec', '-'],
            'owners': ['ann', 'bo'],
            'accounts': {'builder': 'bot-build', 'reviewer': 'bot-review'},
        }
        self.assertEqual(older.beside(old, 'builder_command'), ' (found, not used: codex exec -)')
        self.assertEqual(older.beside(old, 'owners'), ' (found, not used: ann, bo)')
        self.assertEqual(older.beside(old, 'accounts'), ' (found, not used: builder: bot-build; reviewer: bot-review)')
        for key in old:
            self.assertFalse(re.search(r"[\[\]{}']", older.beside(old, key)), key)


class TheQuestionOfPrivateNamesIsShortSentences(unittest.TestCase):
    def test_no_sentence_of_it_runs_past_two_hundred_characters(self):
        from chatstart import names

        longest = max(len(x) for x in re.split(r'(?<=[.?]) ', names.ASK))
        self.assertLess(longest, 200)
        self.assertIn('a name of three characters is found only as a whole word', names.ASK)


class TheAdministratorsListNamesEveryVariableItAsksFor(unittest.TestCase):
    def test_one_unset_account_is_said_in_the_singular_and_two_as_each(self):
        from onboarding import publish

        body = {'accounts': {'builder': 'b', 'reviewer': 'r', 'merger': 'm'}, 'merge_mode': 'job'}
        tokens = {
            'builder': 'FACTORY_BUILDER_TOKEN',
            'reviewer': 'FACTORY_REVIEWER_TOKEN',
            'merger': 'FACTORY_MERGE_TOKEN',
        }
        one = publish.closing_steps(
            body, {}, {'FACTORY_BUILDER_TOKEN': 'x', 'FACTORY_REVIEWER_TOKEN': 'y'}, False, 0, tokens
        )
        self.assertIn("store the account's token in its variable, FACTORY_MERGE_TOKEN", ' '.join(one))
        many = publish.closing_steps(body, {}, {}, False, 0, tokens)
        said = [x for x in many if x.startswith('On the computer')][0]
        for var in tokens.values():
            self.assertIn(var, said)
        self.assertIn("each account's token in its own variable", said)
