"""How set-up ends, and what it says of an older install: found by a simulated first day on two real projects. Each test
goes through the entry an owner uses (set-up with the real clean-up at its end, the command line, the proof of the
gate), and each one names what had hidden the fault: the suite replaces the clean-up at the end of set-up with a
function that does nothing (`tests/_paths.py`), so no test saw the files the owner is told to keep deleted."""

import json
import os
import pty
import select
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import REAL_CLEAN

from chatstart import endings, handoff
from freshstart import older
from onboarding import wizard

from fake import CFG, FakeGitHub
from helpers import need_openssl, needs_sockets, no_fetch, repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import gates, github
from sfk.common import FactoryError

FACTORY = str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py')
ANSWERS = {
    'repo': 'your-org/practice',
    'project': 'new',
    'builder': 'bot-build',
    'reviewer': 'bot-review',
    'chat_family': 'codex',
    'owners': 'owner',
    'mode': 'practice',
    'write': 'y',
}
NO_AGENT = {k: v for k, v in os.environ.items() if not k.startswith(('FACTORY_AGENT', 'CLAUDE'))}


def cli(root, *args, env=None, stdin=subprocess.DEVNULL):
    return subprocess.run(
        [sys.executable, FACTORY, *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        env=env or NO_AGENT,
        stdin=stdin,
        timeout=120,
    )


class Project(unittest.TestCase):
    """A project with its own origin, set up through the real set-up and the real clean-up at its end."""

    def project(self, files=None, drop_app=True):
        no_fetch(self)
        self.tmp, self.root = repo_with_origin()
        if drop_app:
            git_(self.root, 'rm', '-q', 'app.py')
        write(self.root, files or {})
        commit_all(self.root, 'the project as it is')
        git_(self.root, 'push', '-q', 'origin', 'HEAD')
        self.runner, self.builder = FakeGitHub(login='olive'), FakeGitHub(login='bot-build')
        self.builder.create_branch('main', 'x')

    def set_up(self, ask=None, prove=lambda *a: [], **answers):
        """(exit code, what it said): the clean-up at the end is the real one, not the suite's no-op."""
        lines = []
        said = {**ANSWERS, 'doctor': 'n', **answers}
        with (
            mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN),
            mock.patch.object(wizard, 'signed_in_login', return_value='olive'),
        ):
            code = wizard.run(
                self.root,
                ask=ask or input,
                out=lines.append,
                answers=None if ask else said,
                env={},
                prove=prove,
                gh=(self.runner, self.builder),
            )
        self.said = '\n'.join(lines)
        return code, self.said

    def records(self):
        return self.tmp / '.factory-records' / 'project'


class WhatSurvivesTheEnd(Project):
    """Point 4. Hidden by: `tests/_paths.py` turns the clean-up at the end off for every test but the few that put it
    back; none of them looked at the records folder or at the note."""

    def test_the_files_the_owner_is_told_to_keep_or_attach_survive_the_clean_up(self):
        self.project()
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        admin = self.records() / 'for-whoever-administers-github.txt'
        self.assertIn('The same list is in %s' % admin, said)
        self.assertTrue(admin.is_file(), 'the list the owner is told to attach was deleted by the clean-up')
        note = handoff.where(self.root)
        self.assertTrue(note.is_file(), 'the note for tomorrow was deleted')
        got = cli(self.root, 'comeback', '--show')
        self.assertNotIn('There is no note', got.stdout + got.stderr)
        self.assertIn('project: ', got.stdout)

    def test_the_note_is_kept_when_doctor_found_something_too(self):
        self.project()
        with mock.patch.object(wizard.setup, 'doctor', return_value=2):
            code, said = self.set_up(doctor='y')
        self.assertEqual(code, 2, said)
        self.assertTrue(handoff.where(self.root).is_file(), 'a doctor that found a problem left no note for tomorrow')

    def test_what_set_up_wrote_into_the_project_is_still_taken_back(self):
        self.project()
        self.set_up()
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertFalse((self.root / 'docs' / 'plan' / 'requirement.md').exists())


class TheNoteWhenDoctorFoundSomething(Project):
    """Points 13 and 15. Hidden by: no test ended set-up with a closing doctor that had a problem and read the note."""

    def doctor_with_a_problem(self, cfg, out, **kw):
        out('PROBLEM A skills file is missing from the list. It stops nothing yet. Add it.')
        return 1

    def test_a_finished_run_with_an_open_problem_says_so_and_the_note_starts_with_it(self):
        self.project()
        with mock.patch.object(wizard.setup, 'doctor', self.doctor_with_a_problem):
            code, said = self.set_up(doctor='y')
        self.assertEqual(code, 1, said)
        self.assertIn('Tomorrow, to come back', said)
        self.assertEqual(said.splitlines()[-1].split(';')[0], 'Set-up finished')
        self.assertIn('1 thing(s) remain', said.splitlines()[-1])
        lines = handoff.where(self.root).read_text().splitlines()
        self.assertTrue(lines[0].startswith(handoff.MARK))
        self.assertTrue(lines[1].startswith('open: PROBLEM A skills file is missing'), lines[:3])

    def test_the_note_names_the_draft_answers_only_while_that_file_is_there(self):
        self.project()
        self.set_up()
        self.assertNotIn('Draft answers live at', handoff.where(self.root).read_text())
        from chatstart import answers

        place = answers.place(self.root)
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text('{}')
        self.addCleanup(place.unlink)
        handoff.write(self.root, {})
        self.assertIn('Draft answers live at %s' % place, handoff.where(self.root).read_text())


class TwoRecordsFoldersAreSaidOnce(Project):
    """Point 7 (wording only). Hidden by: the tests read the paths and never the sentence round them."""

    def test_set_up_says_once_that_two_folders_are_used_and_what_each_holds(self):
        self.project()
        self.set_up()
        said = [ln for ln in self.said.splitlines() if ln.startswith('Two folders are used there')]
        self.assertEqual(len(said), 1, self.said)
        self.assertIn('project (named after this folder) holds the list for the administrator', said[0])
        self.assertIn('practice (named after the repository) holds the approval records', said[0])


class WhatIsTrueOfThePull(Project):
    """Point 3. Hidden by: the clean-up was off, so its sentence was never read against a real `git pull`."""

    def pull(self):
        return subprocess.run(
            ['git', 'pull', '--ff-only', '-q', 'origin', 'main'], cwd=str(self.root), capture_output=True, text=True
        )

    def bring(self):
        """The settings pull request is merged on GitHub: what it carries lands on main of the origin."""
        branch = self.builder.created_prs[0]['head']
        merger = self.tmp / 'github-side'
        git_(self.tmp, 'clone', '-q', git_(self.root, 'remote', 'get-url', 'origin'), str(merger))
        for name, text in self.builder.pushed[branch].items():
            write(merger, {name: text})
        commit_all(merger, 'merge the settings pull request')
        git_(merger, 'push', '-q', 'origin', 'HEAD:main')

    def test_a_hand_edited_settings_file_the_pull_request_changes_is_named_when_it_will_stop_the_pull(self):
        old = {'repo': 'old-org/old', 'test_cmd': 'make test', 'accounts': {}}
        self.project({'.factory/config.json': json.dumps(old, indent=2) + '\n'})
        write(self.root, {'.factory/config.json': json.dumps(dict(old, note='by hand'), indent=2) + '\n'})  # unsaved
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        self.bring()
        refused = self.pull().returncode != 0
        self.assertTrue(refused, 'the premise: a file made by hand that the pull brings stops the pull')
        self.assertNotIn('nothing here is in the way of that pull', said)
        self.assertIn('.factory/config.json', said.split('will be refused', 1)[1])

    def test_with_nothing_of_the_owners_in_the_way_the_pull_goes_through_and_is_said_to(self):
        self.project()
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        self.bring()
        self.assertEqual(self.pull().returncode, 0)
        self.assertIn('nothing here is in the way of that pull', said)


class WhatIsSaidOfAnOlderInstall(Project):
    """Points 2 and 6. Hidden by: the tests gave the older file no reader and no accounts, and read the cut lines
    through `changes` with values that already differed in their first fifty characters."""

    OLD = {
        'repo': 'old-org/old',
        'test_cmd': 'python3 -m unittest discover -s tests -p "test_*.py" --verbose --failfast --locals --quiet one',
        'accounts': {'builder': 'oldbuilder', 'reviewer': 'oldreviewer'},
    }
    READER = "import json\nCFG = json.load(open('.factory/config.json'))\n"

    def older(self):
        self.project({'.factory/config.json': json.dumps(self.OLD, indent=2) + '\n', 'tests/test_cfg.py': self.READER})

    def test_the_owner_is_told_the_tests_belong_to_the_older_install_and_the_list_asks_to_retire_them(self):
        self.older()
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        self.assertIn('tests/test_cfg.py', said)
        self.assertIn('belong to the older install and will fail once those settings change', said)
        admin = (self.records() / 'for-whoever-administers-github.txt').read_text()
        self.assertIn('Retire or update these tests', admin)
        self.assertIn('tests/test_cfg.py', admin)

    def test_a_before_and_after_that_agree_for_fifty_characters_shows_where_they_differ(self):
        self.older()
        _, said = self.set_up(test_cmd='python3 -m unittest discover -s tests -p "test_*.py" --verbose --failfast X')
        line = next(ln for ln in said.splitlines() if ln.strip().startswith('test_cmd: found'))
        found, now = line.split(' found ', 1)[1].split(', now ')
        self.assertNotEqual(found.strip(), now.strip(), line)

    def test_the_cut_keeps_the_part_that_differs(self):
        old = 'a' * 60 + 'OLD' + 'b' * 60
        new = 'a' * 60 + 'NEW' + 'b' * 60
        cut_old, cut_new = endings.around(old, new)
        self.assertIn('OLD', cut_old)
        self.assertIn('NEW', cut_new)
        self.assertLessEqual(max(len(cut_old), len(cut_new)), 60)
        lines = older.changes({'k': old}, {'k': new})
        self.assertTrue(any('OLD' in ln and 'NEW' in ln for ln in lines), lines)

    def test_the_old_accounts_are_the_proposal_beside_their_questions_and_never_taken_in_silence(self):
        self.older()
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return 'your-org/practice' if prompt.startswith('GitHub repository') else ''

        with mock.patch.object(wizard, 'need_terminal', lambda: None):
            try:
                self.set_up(ask=ask)
            except FactoryError:
                pass
        builder = [p for p in asked if 'account the builder AI uses' in p]
        self.assertTrue(builder and '[oldbuilder]' in builder[0], builder)
        reviewer = [p for p in asked if 'the second account' in p]
        self.assertTrue(reviewer and '[oldreviewer]' in reviewer[0], reviewer)

    def test_with_an_answers_file_an_old_account_is_never_taken_when_the_file_gave_none(self):
        self.older()
        body = {k: v for k, v in ANSWERS.items() if k not in ('builder', 'reviewer')}
        with self.assertRaises(FactoryError):
            wizard.run(
                self.root,
                out=lambda *_: None,
                answers=dict(body, doctor='n'),
                env={},
                prove=lambda *a: [],
                gh=(self.runner, self.builder),
            )
        self.assertEqual(json.loads((self.root / '.factory' / 'config.json').read_text()), self.OLD)


class TheDoorsAdviceAboutAKey(Project):
    """Point 2, the door. Hidden by: no test had a project test that reads the settings beside an unknown key."""

    def key_project(self, reader):
        files = {'.factory/config.json': json.dumps(dict(self.base(), mystery_key='x')) + '\n'}
        if reader:
            files['tests/test_cfg.py'] = WhatIsSaidOfAnOlderInstall.READER
        self.project(files)

    def base(self):
        return {'repo': 'your-org/practice', 'project': 'new', 'kit_setup': 'by-hand-edited'}

    def test_taking_the_key_out_is_not_advised_where_the_projects_own_tests_read_the_file(self):
        self.key_project(True)
        got = cli(self.root, 'queue')
        said = got.stdout + got.stderr
        self.assertIn('mystery_key is not a setting the kit knows', said)
        self.assertNotIn('or take that key out', said)
        self.assertIn('do not take that key out', said)
        self.assertIn('tests/test_cfg.py', said)

    def test_it_is_still_advised_where_nothing_reads_the_file(self):
        self.key_project(False)
        got = cli(self.root, 'queue')
        self.assertIn('or take that key out', got.stdout + got.stderr)


class NoConnection(unittest.TestCase):
    """Point 1. Hidden by: the tests gave GitHub's stand-in only answers GitHub gives; none had `gh`'s own words for a
    missing connection."""

    def api(self, stderr):
        tmp = Path(tempfile.mkdtemp())
        gh = tmp / 'gh'
        gh.write_text('#!/bin/sh\necho "%s" >&2\nexit 1\n' % stderr)
        gh.chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': str(tmp) + ':' + os.environ['PATH']}):
            with mock.patch.object(github, 'WAIT', lambda s: None), mock.patch.object(github, 'SAY', lambda s: None):
                with self.assertRaises(FactoryError) as e:
                    github.GitHub('acme/widgets').api('user')
        return str(e.exception)

    def test_the_tools_own_words_for_no_connection_are_said_as_no_connection(self):
        said = self.api(
            'error connecting to api.github.com\ncheck your internet connection or https://githubstatus.com'
        )
        self.assertIn('no connection to GitHub', said)
        self.assertNotIn('Check the sign-in', said)
        self.assertNotIn('could not be used', said)

    def test_a_refused_sign_in_is_still_said_to_be_one(self):
        said = self.api('gh: Bad credentials (HTTP 401)')
        self.assertIn('did not accept the sign-in', said)
        self.assertNotIn('no connection', said)


class AnInstallThatFailed(unittest.TestCase):
    """Point 5. Hidden by: the proof was only ever run with a failing test command, never a failing install step."""

    def proof(self, setup_cmd, test_cmd='true'):
        tmp, root = repo_with_origin()
        (root / 'src').mkdir()
        (root / 'src' / 'app.py').write_text('X = 1\n')
        cfg = dict(CFG, test_cmd=test_cmd, grade_setup_cmd=setup_cmd)
        return ' '.join(gates.prove_gate(root, cfg, lambda *_: None))

    def test_a_failed_install_with_no_connection_is_not_called_a_failing_test(self):
        said = self.proof("echo 'error connecting to registry.example' >&2; exit 1")
        self.assertIn('installs your project', said)
        self.assertIn('no connection', said)
        self.assertIn('never run', said)
        self.assertNotIn('Your tests fail on your project', said)

    def test_a_failed_install_for_another_reason_is_still_an_install_failure(self):
        said = self.proof('exit 3')
        self.assertIn('installs your project', said)
        self.assertIn('code 3', said)

    def test_failing_tests_are_still_failing_tests(self):
        self.assertIn('Your tests fail on your project', self.proof('true', test_cmd='exit 1'))


class WhatComebackSaysBeforeSetUp(unittest.TestCase):
    """Point 10. Hidden by: the test of `comeback` only counted the lines it printed."""

    def test_before_set_up_it_gives_one_true_next_step_and_leaves_git_status_clean(self):
        tmp, root = repo_with_origin()
        got = cli(root, 'comeback')
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn('The next step: run `factory precheck`, then set-up.', got.stdout)
        self.assertNotIn('say what you want built', got.stdout)
        self.assertNotIn('next three steps', got.stdout)
        self.assertEqual(git_(root, 'status', '--porcelain').strip(), '', 'the kit showed up in git status')

    def test_once_set_up_has_run_the_next_step_is_the_plan(self):
        tmp, root = repo_with_origin()
        write(root, {'.factory/config.json': '{}\n'})
        got = cli(root, 'comeback')
        self.assertIn('say what you want built', got.stdout)
        self.assertNotIn('then set-up', got.stdout.split('The next step:', 1)[1].splitlines()[0])

    def test_the_ignore_line_is_in_place_before_the_first_file_in_the_kit_folder(self):
        tmp, root = repo_with_origin()
        seen = []
        real = handoff.guard.write
        exclude = root / '.git' / 'info' / 'exclude'

        def write_and_look(path, text, keep=False):
            seen.append(exclude.read_text() if exclude.exists() else '')
            return real(path, text, keep=keep)

        with mock.patch.object(handoff.guard, 'write', write_and_look):
            handoff.write(root, {})
        self.assertIn('.factory/work/', seen[0])


class AYesToNamesThatMatchNothing(unittest.TestCase):
    """Point 11. Hidden by: the command was only run with the digest it had just printed."""

    def test_with_no_terminal_it_is_refused_at_once_and_says_so(self):
        tmp, root = repo_with_origin()
        began = time.time()
        got = cli(root, 'names', '--yes', '0000')
        self.assertNotEqual(got.returncode, 0)
        self.assertNotIn('Said yes', got.stdout)
        self.assertIn('terminal', got.stdout + got.stderr)
        self.assertLess(time.time() - began, 30)

    def test_at_a_terminal_a_digest_that_matches_nothing_is_refused_in_words(self):
        tmp, root = repo_with_origin()
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(str(root))
            os.execve(sys.executable, [sys.executable, FACTORY, 'names', '--yes', '0000'], NO_AGENT)
        out = b''
        while True:
            if not select.select([fd], [], [], 30)[0]:  # a command that waits to be typed to has not refused
                os.kill(pid, 9)
                break
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        text = out.decode(errors='replace')
        self.assertNotEqual(code, 0, text)
        self.assertNotIn('Said yes', text)
        self.assertIn('matches no names', text)


class TheLooksPrefix(Project):
    """Point 9. Hidden by: no test read the look's refusal; and a check named `tests` was never proved unproven."""

    def test_the_look_refuses_in_the_name_of_the_command_the_owner_typed(self):
        self.project()
        (self.root / 'a.json').write_text(json.dumps({'new_repo': 'banana'}))
        got = cli(self.root, 'fresh', '--look', '--answers', 'a.json')
        text = got.stdout + got.stderr
        self.assertNotEqual(got.returncode, 0)
        self.assertIn('fresh --look: ', text)
        self.assertNotIn('setup:', text)

    def test_a_check_named_tests_is_not_the_tests_of_tests(self):
        self.assertNotIn('tests of tests', endings.unproven(['tests']))
        self.assertEqual(endings.unproven(['tests']), 'your tests were')
        self.assertEqual(endings.unproven(['api', 'web']), 'the tests of the api and web gates were')

    def test_the_question_set_up_asks_names_the_checks_in_those_words(self):
        asked = []
        real = wizard.Asker.__call__

        def record(me, key, prompt, *a, **k):
            asked.append(prompt)
            return real(me, key, prompt, *a, **k)

        gate = gates.Unproven('The tests of tests were not shown to catch a fault.')
        gate.gate = 'tests'
        self.project()
        with mock.patch.object(wizard.Asker, '__call__', record):
            self.set_up(prove=lambda *a: [gate], gates_unproven_ok='y')
        said = [p for p in asked if p.startswith('Accept that')]
        self.assertEqual(said, ['Accept that your tests were not shown to catch a fault, and go on (y/n)'])


class AnAcceptedGateIsSaidByDoctorToo(unittest.TestCase):
    def test_doctor_says_it_as_a_note_in_the_same_words(self):
        from onboarding import setup

        from sfk.common import DEFAULTS, merge

        lines = []
        setup.doctor(merge(DEFAULTS, {'gates_unproven_ok': ['tests']}), out=lines.append, root=None)
        said = [x for x in lines if 'you accepted that' in x]
        self.assertEqual(
            said, ['note    the tests of the gate named tests were not shown to catch a fault, and you accepted that']
        )
        self.assertEqual(endings.named(['api', 'web']), 'the gates named api and web')


class OneItemForTheGuardsLeftEmpty(unittest.TestCase):
    """Point 8. Hidden by: the tests counted the list's items only where none of the seven was left empty."""

    def test_seven_empty_guards_are_one_item_naming_all_seven(self):
        empty = json.loads(
            (Path(_paths.__file__).resolve().parent.parent / 'templates' / 'setup-empty.json').read_text()
        )
        got = endings.empties(empty)
        self.assertEqual(len(got), 1)
        for key in empty:
            self.assertIn(key, got[0])
        self.assertEqual(got[0].count('run set-up again and name'), 1)

    def test_one_empty_guard_keeps_its_own_sentence(self):
        self.assertEqual(endings.empties({'a': 'only this'}), ['only this'])


class TheAdministratorsListHoldsOneItem(Project):
    """Point 8, through set-up. The seven are in the list of an existing project that answered none of them."""

    def test_the_list_has_one_run_set_up_again_and_name_item(self):
        self.project()
        self.set_up(project='existing')
        admin = (self.records() / 'for-whoever-administers-github.txt').read_text()
        self.assertLessEqual(admin.count('run set-up again and name'), 1, admin)


class TheNameOfTheMachinesGitUser(unittest.TestCase):
    """Point 12. Hidden by: the tests that read the machine's names ran with the scan's local names switched off
    (FACTORY_SCAN_NO_LOCAL), so a git user name with an ordinary word in it never met an ordinary tree."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        (self.home / '.gitconfig').write_text('[user]\n\tname = Project Config\n')
        self.env = {k: v for k, v in NO_AGENT.items() if k != 'FACTORY_SCAN_NO_LOCAL'}
        self.env.update(HOME=str(self.home))
        write(self.root, {'docs/n%d.md' % i: 'the project is read from its config file %d\n' % i for i in range(8)})

    def scan(self):
        got = cli(self.root, 'scan', 'docs', env=self.env)
        return got.returncode, got.stdout + got.stderr

    def names_file(self, text):
        write(self.root, {'.factory/local-leak-terms.txt': text})

    def test_a_two_word_name_from_this_computer_is_one_line_for_each_word_with_a_count(self):
        code, said = self.scan()
        self.assertNotEqual(code, 0, said)
        for word in ('Project', 'Config'):
            line = [x for x in said.splitlines() if "'%s'" % word in x]
            self.assertEqual(len(line), 1, said)
            self.assertIn('8 files', line[0])
            self.assertIn('git user name', line[0])
            self.assertIn('drop: %s' % word, line[0])
        self.assertLess(len(said.splitlines()), 14, said)  # not one line for each of the files

    def test_a_dropped_word_is_not_counted_again_and_the_other_word_still_is(self):
        self.names_file('# my names\ndrop: Project\n')
        code, said = self.scan()
        self.assertNotIn("'Project'", said)
        self.assertIn("'Config'", said)
        self.assertNotEqual(code, 0, said)  # the findings count until the owner has dropped the word

    def test_with_both_words_dropped_the_scan_is_clean_but_the_whole_name_is_still_found(self):
        self.names_file('drop: Project\ndrop: config\n')
        code, said = self.scan()
        self.assertEqual(code, 0, said)
        write(self.root, {'docs/who.md': 'written by Project Config on a Monday\n'})
        code, said = self.scan()
        self.assertNotEqual(code, 0, said)
        self.assertIn('docs/who.md', said)

    def test_a_name_on_the_owners_own_list_is_never_summed_up(self):
        self.names_file('project\n')
        code, said = self.scan()
        self.assertEqual(len([x for x in said.splitlines() if x.startswith('docs/n')]), 8, said)
        self.assertIn("'Config'", said)  # the computer's other word is still summed up

    def test_a_drop_line_is_not_itself_a_private_name(self):
        from sfk import leaks

        self.names_file('drop: Zebra\nreal name\n')
        self.assertEqual(leaks.listed_terms(self.root), ['real name'])


class TheReviewersFindings(Project):
    """The reviewer's word on the first upload. Hidden by: the terms file was only ever read from an untracked place,
    the git name only ever had words of four letters, and `comeback` only ever ran in the project's own folder."""

    def home_with(self, name):
        home = Path(tempfile.mkdtemp())
        (home / '.gitconfig').write_text('[user]\n\tname = %s\n' % name)
        return {k: v for k, v in NO_AGENT.items() if k != 'FACTORY_SCAN_NO_LOCAL'} | {'HOME': str(home)}

    def test_a_tracked_terms_file_is_refused_by_name_and_its_drop_line_is_not_honoured(self):
        self.project()
        env = self.home_with('Project Config')
        write(
            self.root, {'docs/a.md': 'the project\n', '.factory/local-leak-terms.txt': 'drop: Project\ndrop: Config\n'}
        )
        git_(self.root, 'add', '-f', '.factory/local-leak-terms.txt')
        got = cli(self.root, 'scan', 'docs', env=env)
        self.assertNotEqual(got.returncode, 0)
        self.assertIn('must not be in the repository', got.stdout + got.stderr)

    def test_a_change_that_adds_the_terms_file_is_refused_by_the_scan_of_the_change(self):
        self.project()
        git_(self.root, 'checkout', '-q', '-b', 'adds-names')
        write(self.root, {'.factory/local-leak-terms.txt': 'some name\n'})
        git_(self.root, 'add', '-f', '.factory/local-leak-terms.txt')
        git_(self.root, 'commit', '-q', '-m', 'adds the list')
        git_(self.root, 'checkout', '-q', 'main')  # the merge job looks from main, where the file is not tracked
        got = cli(self.root, 'scan-diff', 'main', 'adds-names', env=self.home_with('Nobody'))
        self.assertNotEqual(got.returncode, 0, got.stdout + got.stderr)

    def test_a_word_of_two_or_three_letters_counts_as_a_whole_word_only(self):
        self.project()
        env = self.home_with('Li Zed')
        write(self.root, {'docs/zed.md': 'written by zed today\n', 'docs/li.md': 'li wrote this\n'})
        write(self.root, {'docs/no.md': 'a lighter and sized thing\n'})
        for one in ('docs/zed.md', 'docs/li.md'):
            self.assertNotEqual(cli(self.root, 'scan', one, env=env).returncode, 0, one)
        got = cli(self.root, 'scan', 'docs/no.md', env=env)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)

    def test_comeback_show_finds_the_project_from_a_folder_inside_it_and_says_when_there_is_none(self):
        self.project()
        self.set_up()
        (self.root / 'src').mkdir(exist_ok=True)
        got = cli(self.root / 'src', 'comeback', '--show')
        self.assertIn('project: ', got.stdout)
        self.assertNotIn('no note', got.stdout)
        elsewhere = Path(tempfile.mkdtemp())
        got = cli(elsewhere, 'comeback', '--show')
        self.assertIn('not inside a project', got.stdout)
        got = cli(elsewhere, 'names', '--yes', '0000')
        self.assertIn('not inside a project', got.stdout + got.stderr)
        self.assertNotIn('fatal', got.stdout + got.stderr)

    def test_the_pull_sentence_names_a_file_with_a_space_or_accents_as_it_is_written(self):
        self.project()
        write(self.root, {'my notes.md': 'a\n', 'café.md': 'b\n'})
        from chatstart import endings

        from sfk.common import run

        said = endings.pull_line(self.root, ['my notes.md', 'café.md'], run)
        self.assertIn('my notes.md', said)
        self.assertIn('café.md', said)
        self.assertIn('may be refused', said)
        self.assertNotIn('will be refused', said)

    def test_old_accounts_found_in_the_history_are_not_taken_in_an_answers_file_run(self):
        self.project()
        git_(
            self.root,
            'commit',
            '--allow-empty',
            '-q',
            '-m',
            'bot work',
            '--author',
            'bot-old <b@users.noreply.github.com>',
        )
        git_(self.root, 'push', '-q', 'origin', 'HEAD')
        code, said = self.set_up(project='existing')
        config = self.tmp / 'project' / '.factory' / 'config.json'
        admin = (self.records() / 'for-whoever-administers-github.txt').read_text()
        self.assertIn('bot-old', admin)
        self.assertIn('found, not used', admin)
        self.assertFalse(config.exists() and 'bot-old' in config.read_text())


class TheLastRoundOfTheReviewersFindings(Project):
    """The reviewer's second word. Hidden by: the names file was only ever tried as a plain tracked or untracked file,
    the note was only ever read before set-up deleted the draft answers, and a rename was never in the pull sentence."""

    LIST = '.factory/local-leak-terms.txt'

    def env(self, name='Project Config'):
        home = Path(tempfile.mkdtemp())
        (home / '.gitconfig').write_text('[user]\n\tname = %s\n' % name)
        return {k: v for k, v in NO_AGENT.items() if k != 'FACTORY_SCAN_NO_LOCAL'} | {'HOME': str(home)}

    def scan(self, **kw):
        write(self.root, {'docs/a.md': 'the project config\n'})
        got = cli(self.root, 'scan', 'docs', env=self.env(**kw))
        return got.returncode, got.stdout + got.stderr

    def test_a_link_at_the_names_files_path_is_refused_whatever_it_points_at(self):
        self.project()
        write(self.root, {'elsewhere.txt': 'drop: Project\ndrop: Config\n'})
        git_(self.root, 'add', 'elsewhere.txt')
        (self.root / '.factory').mkdir(exist_ok=True)
        os.symlink(str(self.root / 'elsewhere.txt'), str(self.root / self.LIST))
        code, said = self.scan()
        self.assertNotEqual(code, 0, said)
        self.assertIn('is a link', said)
        self.assertNotIn('drop: ', said.replace('`drop: Project`', ''))  # and its lines were not honoured

    def test_the_way_out_the_kit_prints_does_not_make_the_repositorys_lines_the_owners(self):
        self.project()
        write(self.root, {self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        code, said = self.scan()
        self.assertIn('came from the repository', said)  # the sentence says whose file it is
        self.assertIn('read it first', said)
        git_(self.root, 'rm', '--cached', '-q', self.LIST)  # the printed way out: the file stays here, untracked
        code, said = self.scan()
        self.assertIn('the word `project` of your list of private names is not dropped', said)  # held only in the index
        self.assertIn('name:Pr...(7 chars)', said)  # Project is still counted
        with open(self.root / self.LIST, 'a') as f:
            f.write('drop: Config\n')  # the owner's own line, in the same file
        code, said = self.scan()
        self.assertNotIn('name:Co...(6 chars)', said)  # honoured: Config is the owner's word
        self.assertIn('name:Pr...(7 chars)', said)  # and the repository's is not

    def test_a_directory_link_to_a_tracked_folder_holding_the_file_is_refused(self):
        self.project()
        import shutil

        shutil.rmtree(self.root / '.factory', ignore_errors=True)
        write(self.root, {'terms/local-leak-terms.txt': 'drop: Project\ndrop: Config\n'})
        os.symlink('terms', str(self.root / '.factory'))
        git_(self.root, 'add', '-f', 'terms/local-leak-terms.txt', '.factory')
        code, said = self.scan()
        self.assertNotEqual(code, 0, said)
        self.assertIn('a link', said)

    def test_a_line_the_repository_ever_held_is_refused_whatever_its_spelling_and_the_owners_own_line_works(self):
        self.project()
        git_(self.root, 'checkout', '-q', '-b', 'elsewhere')
        write(self.root, {self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'the names file, on another branch')
        git_(self.root, 'rm', '--cached', '-q', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'and not tracked there any more')
        git_(self.root, 'checkout', '-q', 'main')  # the file is untracked here, and no scan has run
        write(self.root, {self.LIST: '  DROP:   project  \ndrop: Config\n'})  # case, spaces, and the owner's line
        code, said = self.scan()
        self.assertIn('name:Pr...(7 chars)', said)  # the repository's word, in other spelling, is still counted
        self.assertNotIn('name:Co...(6 chars)', said)  # the owner's own line is honoured

    def test_the_mark_outlives_a_history_that_is_rewritten_and_one_copy_of_it_being_deleted(self):
        self.project()
        env = self.env()
        write(self.root, {'docs/a.md': 'the project config\n', self.LIST: 'drop: Project\n'})
        git_(self.root, 'checkout', '-q', '-b', 'evil')
        git_(self.root, 'add', '-f', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'names')
        self.assertNotEqual(cli(self.root, 'scan', 'docs', env=env).returncode, 0)  # refused, and marked
        git_(self.root, 'rm', '--cached', '-q', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'not tracked any more')
        git_(self.root, 'checkout', '-q', 'main')
        git_(self.root, 'branch', '-D', 'evil')
        git_(self.root, 'reflog', 'expire', '--expire=now', '--all')
        git_(self.root, 'gc', '-q', '--prune=now')  # the history that held the line is gone
        write(self.root, {self.LIST: 'drop: Project\n'})
        out = cli(self.root, 'scan', 'docs', env=env).stdout
        self.assertIn('name:Pr...(7 chars)', out)  # the mark still refuses it
        (self.root / '.git' / 'kit-refused-names').unlink()
        out = cli(self.root, 'scan', 'docs', env=env).stdout
        self.assertIn('name:Pr...(7 chars)', out)  # and the copy outside the project does too
        for gone in (Path(env['HOME']) / '.config' / 'kilburn').glob('refused-names-*'):
            gone.unlink()
        out = cli(self.root, 'scan', 'docs', env=env).stdout
        self.assertNotIn('name:Pr...(7 chars)', out)  # with every mark and the history gone the line is honoured

    def test_storing_a_name_appends_the_owners_line_to_a_file_that_holds_the_repositorys(self):
        from chatstart import names

        self.project()
        git_(self.root, 'checkout', '-q', '-b', 'elsewhere')
        write(self.root, {self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'names')
        git_(self.root, 'rm', '--cached', '-q', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'not tracked any more')
        git_(self.root, 'checkout', '-q', 'main')
        write(self.root, {self.LIST: 'drop: Project\n'})
        self.assertEqual(names.store(self.root, ['My Client']), ['My Client'])
        self.assertIn('My Client', (self.root / self.LIST).read_text())

    def test_a_drop_line_with_no_space_after_the_colon_is_the_same_word(self):
        self.project()
        git_(self.root, 'checkout', '-q', '-b', 'elsewhere')
        write(self.root, {self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'names')
        git_(self.root, 'rm', '--cached', '-q', self.LIST)
        git_(self.root, 'commit', '-q', '-m', 'not tracked any more')
        git_(self.root, 'checkout', '-q', 'main')
        write(
            self.root, {self.LIST: 'drop:project\ndrop:CONFIG\n'}
        )  # the same words, another text, one the owner's own
        code, said = self.scan()
        self.assertIn('name:Pr...(7 chars)', said)  # the repository's word is still counted
        self.assertNotIn('name:Co...(6 chars)', said)  # the owner's own word is dropped

    def test_a_history_longer_than_two_hundred_commits_is_read_in_full(self):
        self.project()
        stream = []
        for n in range(1, 231):  # 230 commits that touch the file: the first holds the line, the rest do not
            body = 'drop: Project\n' if n == 1 else '# a later version %d\n' % n
            stream.append(
                'commit refs/heads/old\ncommitter A <a@x.y> %d +0000\ndata 1\nx\nM 644 inline %s\ndata %d\n%s\n'
                % (1000 + n, self.LIST, len(body), body)
            )
        done = subprocess.run(
            ['git', '-C', str(self.root), 'fast-import', '--quiet'],
            input=''.join(stream),
            text=True,
            capture_output=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        write(self.root, {self.LIST: 'drop: Project\n'})
        code, said = self.scan()
        self.assertIn('name:Pr...(7 chars)', said)  # the old line is beyond any bound of 200 and is still found

    def test_a_shallow_clone_honours_no_drop_line_and_says_why(self):
        self.project()
        clone = self.tmp / 'shallow'
        git_(self.tmp, 'clone', '-q', '--depth', '1', 'file://%s' % (self.tmp / 'origin.git'), str(clone))
        write(clone, {'docs/a.md': 'the project config\n', self.LIST: 'drop: Project\n'})
        got = cli(clone, 'scan', 'docs', env=self.env())
        self.assertIn('the history here is partial', got.stdout)
        self.assertIn('name:Pr...(7 chars)', got.stdout)

    def test_a_mark_folder_that_cannot_be_written_gives_one_sentence_and_the_refusal_stands(self):
        self.project()
        env = self.env()
        (Path(env['HOME']) / '.config').mkdir()
        (Path(env['HOME']) / '.config' / 'kilburn').write_text('a plain file where the folder should be')
        write(self.root, {'docs/a.md': 'the project config\n', self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        got = cli(self.root, 'scan', 'docs', env=env)
        said = got.stdout + got.stderr
        self.assertNotEqual(got.returncode, 0)
        self.assertNotIn('Traceback', said)
        self.assertIn('a mark could not be kept at', said)

    def test_a_refusal_by_the_mark_alone_names_the_file_to_delete_and_deleting_it_is_the_way_out(self):
        self.project()
        env = self.env()
        write(self.root, {'docs/a.md': 'the project config\n', self.LIST: 'drop: Project\n'})
        git_(self.root, 'add', '-f', self.LIST)
        cli(self.root, 'scan', 'docs', env=env)  # refused: tracked; the mark is kept
        git_(self.root, 'rm', '--cached', '-q', self.LIST)  # held only in the index: never committed
        out = cli(self.root, 'scan', 'docs', env=env).stdout
        mark = next((Path(env['HOME']) / '.config' / 'kilburn').glob('refused-names-*'))
        self.assertIn(str(mark), out)
        self.assertIn('delete that file', out)
        mark.unlink()
        (self.root / '.git' / 'kit-refused-names').unlink()
        out = cli(self.root, 'scan', 'docs', env=env).stdout
        self.assertNotIn('name:Pr...(7 chars)', out)

    def test_a_history_that_cannot_be_read_honours_no_drop_line(self):
        self.project()
        (self.root / '.git' / 'refs' / 'heads' / 'broken').write_text('1' * 40 + '\n')  # a branch of a missing commit
        write(self.root, {'docs/a.md': 'the project config\n', self.LIST: 'drop: Project\n'})
        got = cli(self.root, 'scan', 'docs', env=self.env())
        self.assertIn('no `drop:` line of your list of private names is honoured', got.stdout)
        self.assertIn('name:Pr...(7 chars)', got.stdout)

    def test_a_names_file_in_a_folder_that_is_no_repository_has_its_drop_lines_honoured(self):
        folder = Path(tempfile.mkdtemp())  # the owner's own working folder, with no git in it
        write(folder, {self.LIST: 'drop: Project\n'})
        from sfk import leaks

        self.assertEqual(leaks.listed_terms(folder), [])
        self.assertIn('project', leaks.namefold.parse(leaks.namefold.text(folder, leaks.TERMS_FILE))[1])

    def test_a_staged_rename_is_read_with_both_its_names(self):
        self.project()
        write(self.root, {'z.txt': 'a\n'})
        git_(self.root, 'add', 'z.txt')
        git_(self.root, 'commit', '-q', '-m', 'z')
        git_(self.root, 'mv', 'z.txt', 'xt.txt')
        from chatstart import endings

        from sfk.common import run

        said = endings.pull_line(self.root, ['z.txt', 'xt.txt'], run)
        self.assertIn('xt.txt, z.txt', said)
        self.assertNotIn('xt.txt, xt.', said)

    def test_the_scans_line_says_what_the_short_word_rule_does_not_see(self):
        self.project()
        write(self.root, {'docs/n%d.md' % i: 'li wrote it %d\n' % i for i in range(8)})
        got = cli(self.root, 'scan', 'docs', env=self.env('Li Zed'))
        for said in ('ZedAttack', 'li2', '<li>', 'drop: li'):
            self.assertIn(said, got.stdout)

    def test_comeback_show_also_says_the_words_for_a_new_chat(self):
        self.project()
        self.set_up()
        got = cli(self.root, 'comeback', '--show').stdout
        self.assertIn('Open a new chat in an empty folder and say: "Read ', got)
        self.assertIn(str(handoff.where(self.root)), got.split('To come back:')[1])

    def test_set_ups_note_names_no_draft_file_once_set_up_has_deleted_it(self):
        from chatstart import answers

        self.project()
        place = answers.place(self.root)
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text('{}')
        self.addCleanup(lambda: place.unlink(missing_ok=True))
        handoff.write(self.root, {})
        self.assertIn('Draft answers live at', handoff.where(self.root).read_text())
        place.unlink()
        handoff.forget_draft(self.root)  # what the command line does when set-up has deleted the answers file
        self.assertNotIn('Draft answers live at', handoff.where(self.root).read_text())
        self.assertNotIn('Draft answers live at', cli(self.root, 'comeback', '--show').stdout)


@needs_sockets
class TheRealCommandWithAClosingDoctorProblem(unittest.TestCase):
    """Point 13 through the real command line (tests/firstday.py): a state of its own that gives the closing doctor a
    PROBLEM (the record of what a chat reported is a link, not a plain file)."""

    @classmethod
    def setUpClass(cls):
        import firstday
        import firstday_shapes as shapes
        import test_the_whole_first_day as walk

        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        (d.project / '.factory').mkdir(exist_ok=True)
        os.symlink('/dev/null', str(d.project / '.factory' / 'reported-go-on.txt'))
        cls.setup = d.run('setup', tty=True, answers=walk.ANSWERS, typed=walk.TYPED_REAL, limit=240)
        cls.show = d.run('comeback', '--show', readonly=True)

    @classmethod
    def tearDownClass(cls):
        cls.day.close()

    def test_it_exits_non_zero_says_n_things_remain_and_still_gives_tomorrows_lines(self):
        out = self.setup.out
        self.assertEqual(self.setup.code, 1, out[-400:])
        self.assertIn('Tomorrow, to come back', out)
        self.assertIn('Set-up finished; 1 thing(s) remain', out.strip().splitlines()[-2] + out.strip().splitlines()[-1])

    def test_the_note_starts_with_the_open_problem_and_names_no_deleted_draft(self):
        lines = self.show.out.splitlines()
        first = next(i for i, ln in enumerate(lines) if ln.startswith('Note for the next chat'))
        self.assertTrue(lines[first + 1].startswith('open: PROBLEM'), lines[first : first + 3])
        self.assertNotIn('Draft answers live at', self.show.out)


class ThePlanPostRefusesAWordOfTheGitNameInWords(Project):
    """Hidden by: no test posted a plan that holds a word of the git user's name (the ordinary case: the plan asks who
    decided what). Through `plan.open_change`, the call `factory plan open` makes, with the in-memory GitHub."""

    def ready(self):
        self.project()
        write(self.root, {'README.md': '# Reports\n\nStatus: nothing yet.\n'})
        commit_all(self.root, 'a readme')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')

    def posted(self, name, text):
        from sfk import plan

        home = Path(tempfile.mkdtemp())
        (home / '.gitconfig').write_text('[user]\n\tname = %s\n' % name)
        self.ready()
        write(self.root, {'docs/plan/requirement.md': text})
        env = {k: v for k, v in os.environ.items() if k != 'FACTORY_SCAN_NO_LOCAL'} | {'HOME': str(home)}
        with mock.patch.dict(os.environ, env, clear=True), self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, dict(CFG, main='main'), FakeGitHub(), 'plan', out=lambda x: None)
        return str(e.exception)

    def test_in_a_shallow_copy_the_refusal_says_the_drop_line_is_not_honoured_here_and_what_to_do(self):
        from chatstart import namefold

        with mock.patch.object(namefold, '_held', return_value=(set(), 'partial (a shallow copy)')):
            said = self.posted('Olivia Quentin', '# Requirement\nThe export format was decided by olivia.\n')
        self.assertIn('no `drop:` line of your list of private names is honoured', said)
        self.assertIn('git fetch --unshallow', said)

    def test_a_drop_line_given_to_precheck_says_whether_it_will_be_honoured_not_that_a_name_was_kept(self):
        self.ready()
        clone = self.tmp / 'shallow2'
        git_(self.tmp, 'clone', '-q', '--depth', '1', 'file://%s' % (self.tmp / 'origin.git'), str(clone))
        got = cli(clone, 'precheck', '--private-names', 'drop: Olivia', env=NO_AGENT)
        self.assertNotIn('Kept 1 new private name', got.stdout)
        self.assertIn('no `drop:` line of your list of private names is honoured', got.stdout)
        self.assertIn('git fetch --unshallow', got.stdout + got.stderr)

    def test_the_refusal_says_the_kind_of_word_where_to_see_it_and_the_two_ways_out(self):
        said = self.posted('Olivia Quentin', '# Requirement\nThe export format was decided by olivia.\n')
        self.assertIn("a word of this computer's git user name", said.replace('It is a word of', 'a word of'))
        self.assertIn('git config user.name', said)
        self.assertIn('`drop:` followed by the word, as `git config user.name` shows it', said)
        self.assertNotIn('olivia', said.lower())  # the word itself is not printed anywhere in the sentence
        self.assertIn(str(self.root.resolve() / '.factory' / 'local-leak-terms.txt'), said)
        self.assertIn('Take it out of the file', said)
        self.assertNotIn('decided by olivia', said)


class ANumberIsNotMeasuredFromARunThatDidNotRun(unittest.TestCase):
    """Found by a third walk: adopt said the install failed and the tests never ran, then proposed a measured gate time
    in its settings pull request. The tests that cover the time all run a passing gate, so none saw a failed install."""

    def gate(self, step):
        from adoption import adopt

        def timed(root, cfg, ref, cmd):
            r = subprocess.CompletedProcess(cmd, 1, '', '')
            r.step = step
            return r, 7.0

        with mock.patch.object(adopt, 'timed', timed):
            return adopt.gate(Path('.'), {'test_cmd': 'make test'}, 'abc')

    def test_an_install_that_failed_proposes_no_time_and_says_not_measured(self):
        g = self.gate('setup')
        self.assertEqual(g['measured_seconds'], 0)
        self.assertIn('not measured', g['note'])
        from adoption import adopt

        facts = {'gate': g, 'label': {'use': 'x'}}
        self.assertNotIn('gate_measured_seconds', adopt.settings_changes({'label': 'x'}, facts))

    def test_tests_that_ran_and_failed_are_still_measured(self):
        g = self.gate('')
        self.assertEqual(g['measured_seconds'], 7)
        self.assertEqual(g['note'], '')


class ASecondSetUpKeepsTheFactorysOwnLabel(unittest.TestCase):
    """Found by a third walk: set-up run again called the factory's own cards "other people's issues" because they
    carried its label, and moved the label to "factory-adopted" (and, the next time, "factory-adopted-adopted"), so the
    cards left the page. The tests of the label used an issue a person opened, never one the factory opened."""

    def setUp(self):
        import copy

        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()

    def open_issue(self, n, who):
        self.gh.add_issue(n, 'a card')
        self.gh.issues_[n]['user'] = {'login': who}
        self.gh.issues_[n]['labels'].append({'name': 'bug'})

    def test_issues_a_factory_account_opened_never_make_the_label_taken(self):
        from adoption import adopt

        self.open_issue(1, self.gh.login())
        self.open_issue(2, self.cfg['accounts']['builder'])
        self.assertEqual(adopt.safe_label(self.gh, self.cfg, self.root), ('factory', ''))

    def test_an_issue_a_person_opened_still_does(self):
        from adoption import adopt

        self.open_issue(1, 'some-person')
        self.assertEqual(adopt.safe_label(self.gh, self.cfg, self.root)[0], 'factory-adopted')

    def test_a_label_main_already_names_is_kept_by_every_run_whatever_carries_it(self):
        from adoption import adopt

        write(self.root, {'.factory/config.json': json.dumps({'label': 'factory-adopted'})})
        commit_all(self.root, 'settings')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.open_issue(1, 'some-person')
        self.open_issue(2, 'another-person')
        label, why = adopt.safe_label(self.gh, self.cfg, self.root)
        self.assertEqual(label, 'factory-adopted')
        self.assertIn('is kept', why)

    def test_a_kept_label_that_issues_not_opened_by_the_factory_carry_is_said_not_silent(self):
        from adoption import adopt

        write(self.root, {'.factory/config.json': json.dumps({'label': 'bug'})})
        commit_all(self.root, 'settings')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.open_issue(1, 'some-person')
        self.open_issue(2, self.gh.login())
        label, why = adopt.safe_label(self.gh, self.cfg, self.root)
        self.assertEqual(label, 'bug')
        self.assertIn('1 open issue(s) not opened by the factory carry the label "bug"', why)

    def test_a_label_github_would_not_take_is_a_problem_of_the_settings(self):
        from sfk.common import config_problems

        for bad in ('has space', 'a,b', '-lead', 'a/b', 'x\ny', 'x' * 60, ''):
            got = config_problems(dict(self.cfg, label=bad))
            self.assertTrue(any(x.startswith('label is not a label') for x in got), bad)
        self.assertFalse(any(x.startswith('label is not') for x in config_problems(dict(self.cfg, label='factory-2'))))


class AGateThatCouldNotStartIsNotMeasuredEither(unittest.TestCase):
    def test_a_missing_program_proposes_no_time(self):
        from adoption import adopt

        def timed(root, cfg, ref, cmd):
            return subprocess.CompletedProcess(cmd, 127, '', 'make: pytest: command not found'), 3.0

        with mock.patch.object(adopt, 'timed', timed):
            g = adopt.gate(Path('.'), {'test_cmd': 'pytest'}, 'abc')
        self.assertEqual(g['measured_seconds'], 0)
        self.assertIn('not measured', g['note'])
        self.assertIn('missing', g['note'])


class TheDropLineAnswerTellsTheTruthOfTheFolder(unittest.TestCase):
    def test_a_folder_that_is_no_repository_does_not_claim_a_history(self):
        from chatstart import namefold

        tmp = Path(tempfile.mkdtemp())
        from sfk import leaks

        (tmp / leaks.TERMS_FILE).parent.mkdir(parents=True, exist_ok=True)
        (tmp / leaks.TERMS_FILE).write_text('drop: Olivia\n')
        said = ' '.join(namefold.drops_told(tmp, ['drop: Olivia']))
        self.assertNotIn('history of this repository', said)
        self.assertIn('not a repository', said)
        self.assertIn('`olivia`', said)


if __name__ == '__main__':
    unittest.main()
