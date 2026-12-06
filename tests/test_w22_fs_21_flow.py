"""The new home is marked as one by the kit itself, through the real flow: the home is made by `factory fresh --yes`,
set-up is run in it, and the page and doctor then say release is not set up, with no setting written by hand."""

import contextlib
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

import test_w22_fs_21 as base
from freshstart import chatside, words
from freshstart import newhome as looking_newhome
from onboarding import wizard
from test_wizard import NO_RELEASE, without_typed

from fake import FakeGitHub
from helpers import sh
from sfk import approvals, setupstops
from sfk.common import FactoryError


class Home(unittest.TestCase):
    """A new home made by `factory fresh --yes`, and what set-up and its sentences do in it."""

    def setUp(self):
        self.made = base.Carrying('test_a_wrong_typed_name_creates_nothing')
        self.made.setUp()
        self.addCleanup(self.made.doCleanups)
        code, out, err = self.made.yes(self.made.name())
        self.assertEqual(code, 0, out + err)
        self.home, self.lines = self.made.home, []
        for args in (['symbolic-ref', 'HEAD', 'refs/heads/main'],):  # a real origin names its default branch
            sh('git', '-C', str(self.made.bare), *args)
        sh('git', '-C', str(self.home), 'fetch', '-q', 'origin')
        sh('git', '-C', str(self.home), 'remote', 'set-head', 'origin', 'main')

    def set_up(self, file=False, **answers):
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        return wizard.run(
            self.home,
            out=self.lines.append,
            answers=dict(NO_RELEASE, checks_on='computer', publish='y', **answers),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
            file=file,
        )

    def settings(self):
        return json.loads((self.home / '.factory' / 'config.json').read_text())

    def release_says(self):
        """(the page's lines, doctor's lines) of the new home as its own settings now are."""
        from adoption import oldfiles

        from sfk import page
        from sfk.common import load_config

        cfg = dict(load_config(self.home), page_issue=7)
        gh = FakeGitHub()
        gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        _, data = page.compute(self.home, cfg, gh, {'failing': [], 'ok': True})
        doctor = []
        oldfiles.say(cfg, self.home, doctor.append)
        return '\n'.join(data['notes']), '\n'.join(doctor)

    def typed(self, text, **env):
        said = iter([text])
        return (
            mock.patch('sys.stdin', base.Tty()),
            mock.patch('builtins.input', lambda *_: next(said)),
            mock.patch.dict(os.environ, env),
            real_owner_checks(),
        )

    def say_none(self, text, key=True, **env):
        if key:  # the key the records are signed with, which set-up asks the owner to make
            approvals.make_key(self.home.parent / '.factory-records' / 'widgets' / 'approvals')
        with contextlib.ExitStack() as stack:
            for p in self.typed(text, **env):
                stack.enter_context(p)
            self.set_up(release_none='yes')


class Flow(Home):
    def test_the_end_of_the_upload_says_release_is_not_connected_in_the_new_home(self):
        code, out, err = self.made.yes(self.made.name())  # a second run reports the same
        self.assertIn(words.RELEASE_UNSET, out)

    def test_set_up_in_the_made_home_marks_it_a_new_home_and_says_so_with_no_hand_set_setting(self):
        self.set_up()
        shown = '\n'.join(self.lines)
        self.assertIn('This folder carries the record and the mark of a new home made from', shown)
        self.assertIs(self.settings()['new_home'], True)

    def test_the_page_and_doctor_then_say_release_is_not_set_up(self):
        self.set_up()
        page_text, doctor = self.release_says()
        self.assertIn(words.RELEASE_UNSET, page_text)
        self.assertIn(words.RELEASE_UNSET, doctor)

    def test_a_folder_the_kit_did_not_make_is_not_marked(self):
        self.made.root.joinpath('x').mkdir()
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        wizard.run(
            self.made.root, out=self.lines.append, answers=dict(NO_RELEASE, checks_on='computer', publish='y'),
            env={}, prove=lambda *a: [], gh=(runner, builder),
        )  # fmt: skip
        self.assertFalse(json.loads((self.made.root / '.factory' / 'config.json').read_text())['new_home'])

    def test_a_new_home_is_not_asked_what_the_making_already_knows(self):
        self.set_up()
        shown = '\n'.join(self.lines)
        self.assertIn('nothing of the old process lands here, so I do not ask about it', shown)
        self.assertNotIn('You named no label for an old merge queue', shown)
        body = self.settings()
        self.assertEqual((body['lander'], body['adoption'], body['old_queue_label']), ('factory', 'enforce', ''))

    def test_the_mark_is_held_to_the_owner_and_removing_it_reads_as_a_lowering(self):
        from projectasks import guardkeys

        self.assertTrue(guardkeys.is_guard('new_home'))
        self.assertEqual(guardkeys.weakens('new_home', True, False), 'lowers')
        self.assertEqual(guardkeys.weakens('release_none', False, True), 'lowers')

    def test_the_owners_typed_words_record_none_and_the_page_line_goes(self):
        self.say_none(chatside.RELEASE_TYPED)
        self.assertIs(self.settings()['release_none'], True)
        self.assertIn('Your words that nothing goes live from here are recorded.', '\n'.join(self.lines))
        page_text, doctor = self.release_says()
        self.assertNotIn(words.RELEASE_UNSET, page_text + doctor)

    def test_with_no_key_yet_the_words_are_not_believed_and_release_stays_not_set_up(self):
        self.say_none(chatside.RELEASE_TYPED, key=False)
        self.assertIs(self.settings()['release_none'], False)
        self.assertIn('no approval key yet', '\n'.join(self.lines))

    def test_a_setting_that_says_none_with_no_record_is_not_believed_by_the_page_or_doctor(self):
        self.set_up()
        cfg_path = self.home / '.factory' / 'config.json'
        body = json.loads(cfg_path.read_text())
        cfg_path.write_text(
            json.dumps(dict(body, release_none=True))
        )  # a settings change with no typed words behind it
        page_text, doctor = self.release_says()
        self.assertIn(words.RELEASE_UNSET, page_text)
        self.assertIn(words.RELEASE_UNSET, doctor)

    def test_other_words_leave_release_not_set_up_and_say_so(self):
        self.say_none('sure, none')
        self.assertIs(self.settings()['release_none'], False)
        self.assertIn('Release stays not set up until you type it yourself.', '\n'.join(self.lines))
        self.assertIn(words.RELEASE_UNSET, '\n'.join(self.release_says()))

    def test_an_answers_file_cannot_give_it(self):
        runner, builder = FakeGitHub(), FakeGitHub()
        with self.assertRaises(FactoryError) as e:
            wizard.run(
                self.home, ask=lambda p='': 'no' if 'When a change' in p else '',
                out=self.lines.append, env={}, prove=lambda *a: [],
                gh=(runner, builder), file=True,
                answers=dict(without_typed(NO_RELEASE), checks_on='computer', release_none='yes'),
            )  # fmt: skip
        self.assertIn('release_none: this answer must be typed by you', str(e.exception))

    def test_an_agent_cannot_give_it(self):
        self.say_none(chatside.RELEASE_TYPED, FACTORY_AGENT_RUN='1')
        self.assertIs(self.settings()['release_none'], False)
        self.assertIn('Release stays not set up', '\n'.join(self.lines))


class TheMarkIsBelievedOnlyFromTheKitsOwnRecord(Home):
    def test_a_hand_made_record_in_an_ordinary_clone_is_not_believed(self):
        import hashlib

        clone = self.made.root  # the old project: an ordinary clone with two commits
        record = dict(
            home=str(clone.resolve()), token='t', source=str(clone), commit='a' * 40, dirty=[], left_out={}, steps={},
            left_out_hash=hashlib.sha256(json.dumps({}, sort_keys=True).encode()).hexdigest(),
        )  # fmt: skip
        looking_newhome.write_state(clone, record)
        (clone / '.git' / looking_newhome.MADE).write_text('t')  # and the token too: still not the made folder
        runner, builder, lines = FakeGitHub(), FakeGitHub(), []
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        wizard.run(
            clone, out=lines.append, answers=dict(NO_RELEASE, checks_on='computer', publish='y'),
            env={}, prove=lambda *a: [], gh=(runner, builder),
        )  # fmt: skip
        shown = '\n'.join(lines)
        self.assertIn('a record of a new home that Kilburn did not make', shown)
        body = json.loads((clone / '.factory' / 'config.json').read_text())
        self.assertFalse(body['new_home'])
        self.assertEqual(body['lander'], 'old')  # an existing project: the old process lands until the cut-over

    def test_a_record_with_a_short_or_empty_commit_is_not_believed_even_in_a_one_commit_folder(self):
        record, why = looking_newhome.record(self.home)
        for commit in ('', 'a', 'f' * 39, record['commit'][:12]):  # a substring of the message would pass `in`
            self.assertNotEqual(setupstops.genuine(self.home, dict(record, commit=commit)), '', commit)
        self.assertNotEqual(setupstops.genuine(self.home, dict(record, source='')), '')
        self.assertEqual(setupstops.genuine(self.home, record), '')  # and the making's own record is believed

    def test_the_record_deleted_before_a_later_set_up_never_lowers_the_mark(self):
        self.set_up()
        for args in (
            ['add', '-A', '-f'],
            ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'set-up'],
            ['push', '-q', 'origin', 'HEAD:main'],
            ['fetch', '-q', 'origin'],
        ):  # the owner merged the settings
            sh('git', '-C', str(self.home), *args)
        (self.home / '.git' / looking_newhome.STATE).unlink()
        self.lines.clear()
        self.set_up()
        self.assertIs(self.settings()['new_home'], True)
        self.assertIn('The record of the making is gone; the mark stays.', '\n'.join(self.lines))

    def test_the_question_is_asked_at_the_terminal_even_when_the_answers_came_from_a_file(self):
        prompts = []

        def person(prompt=''):
            prompts.append(prompt)
            return 'no' if 'When a change' in prompt else ''

        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        wizard.run(
            self.home, ask=person, out=self.lines.append, env={}, prove=lambda *a: [], gh=(runner, builder), file=True,
            answers=dict(without_typed(NO_RELEASE), checks_on='computer'),
        )  # fmt: skip
        self.assertTrue(any('Nothing here connects a release' in p for p in prompts), prompts)


class OlderInstall(unittest.TestCase):
    """An old project with a full `.factory/` from an older install: a new home starts with none of it."""

    def setUp(self):
        self.made = base.Carrying('test_a_wrong_typed_name_creates_nothing')
        self.made.setUp()
        self.addCleanup(self.made.doCleanups)
        self.made.add(
            {
                '.factory/lessons.md': 'old lessons\n',
                '.factory/state/x.json': '{}',
                '.factory/runs/r.json': '{}',
                '.factory/mine.txt': "the project's own note, under the kit's folder\n",
                '.factory/kit': 'a pointer at the kit\n',
                'sub/.factory/config.json': '{}',
            }
        )
        self.code, self.out, self.err = self.made.yes(self.made.name())
        self.nested_clause = "A .factory folder deeper than the top is the project's own and is copied"
        self.assertEqual(self.code, 0, self.out + self.err)
        self.home = self.made.home

    def test_the_new_home_holds_nothing_under_the_kits_folder_and_the_lists_before_the_yes_name_each(self):
        held = sh('git', '-C', str(self.home), 'ls-files')
        self.assertNotIn('\n.factory/', '\n' + held)  # none at the top
        self.assertIn('sub/.factory/config.json', held)  # a nested one is the project's own and is copied
        shown = self.out.split('What is left out of the copy')[0]
        for path in (
            '.factory/config.json',
            '.factory/lessons.md',
            '.factory/state/x.json',
            '.factory/mine.txt',
            '.factory/kit',
        ):
            self.assertIn('    ' + path + '\n', shown, path)

    def test_the_pointer_file_a_disk_that_folds_case_and_a_nested_folder(self):
        self.assertEqual(looking_newhome.kit('.factory/kit'), 'kit')  # the pointer at the kit is the kit's own
        self.assertEqual(looking_newhome.kit('.FACTORY/Config.json'), 'kit')  # `.FACTORY` is the same folder there
        self.assertEqual(looking_newhome.kit('.Factory/mine.txt'), 'kitown')
        self.assertEqual(looking_newhome.kit('sub/.factory/config.json'), '')  # a nested one is the project's own
        self.assertEqual(self.nested_clause in self.out, True)

    def test_each_is_left_out_for_its_own_cause_and_the_files_of_the_projects_own_are_said_separately(self):
        left = looking_newhome.record(self.home)[0]['left_out']
        self.assertEqual(left['.factory/config.json'], 'kit')
        self.assertEqual(left['.factory/runs/r.json'], 'kit')
        self.assertEqual(left['.factory/mine.txt'], 'kitown')
        self.assertIn('files of your own under .factory/ that the kit did not write', self.out)

    def test_set_up_in_it_starts_as_a_first_set_up(self):
        for args in (['symbolic-ref', 'HEAD', 'refs/heads/main'],):
            sh('git', '-C', str(self.made.bare), *args)
        sh('git', '-C', str(self.home), 'fetch', '-q', 'origin')
        sh('git', '-C', str(self.home), 'remote', 'set-head', 'origin', 'main')
        runner, builder, lines = FakeGitHub(), FakeGitHub(), []
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        wizard.run(
            self.home, out=lines.append, answers=dict(NO_RELEASE, checks_on='computer', publish='y'),
            env={}, prove=lambda *a: [], gh=(runner, builder),
        )  # fmt: skip
        shown = '\n'.join(lines)
        self.assertNotIn('older install', shown)
        self.assertNotIn('upgrade in place', shown)
        self.assertIn(
            'This folder carries the record and the mark of a new home made from', shown
        )  # and the deploy question recorded there
        self.assertNotIn('PROBLEM', shown)


if __name__ == '__main__':
    unittest.main()
