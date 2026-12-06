"""The owner's typed "no, nothing goes live here" on a first set-up in PRACTICE mode, through the real command line, a
terminal and the doctor: before the settings are on main every other command still counts the answer as "not sure"; once
they land it is read and believed; a changed deploy file voids it. And the typing step refuses a no over files that
were not read (a scan cut by its budget, a failed search, a view that is only as of the last fetch)."""

import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes
from test_chat_words_in_setup import Setup, second_tools_guard_shown
from test_the_whole_first_day import ANSWERS

from helpers import need_openssl, needs_sockets
from sfk.common import FactoryError

GONE = {  # what each reading that did not happen says, as the scan puts it in its list of places not read
    'a scan cut by its budget': ['.github/workflows/ship.yml', '12 more files were left unread (the scan was cut)'],
    'a failed search': ['not read: the search of the files failed'],
    'a failed list': ['not read: the list of files failed'],
    'no file of the origin read': ['not read: the files of the origin'],
}


class ATypedNoOverFilesNotReadIsNotRecorded(Setup):
    def setUp(self):
        super().setUp()
        second_tools_guard_shown(self)  # this test is about something else than the arrangement of tools

    def typed(self, found):
        from freshstart import deploysigns

        self.deploy_workflow()
        with _paths.real_owner_checks(from_main=True), mock.patch('sfk.common.owner_asks'):
            with mock.patch.object(deploysigns, 'signs', return_value=found):
                try:  # practice mode has no sandbox: "not sure" is refused at the end, and nothing is kept
                    self.by_hand(
                        [
                            ('When a change', 'no'),
                            ('Can this project', 'not sure'),
                            ('Write it', 'y'),
                            ('Send the', 'n'),
                        ]
                    )
                except FactoryError:
                    pass
        return self.said()

    def records(self):
        return [f for f in Path(self.tmp).glob('**/approvals/**/*.json')]

    def test_no_record_is_made_and_the_answer_stays_not_sure_for_each_kind_of_reading_that_did_not_happen(self):
        for what, found in GONE.items():
            with self.subTest(what):
                self.setUp()
                said = self.typed(found)
                self.assertEqual(self.records(), [])
                self.assertNotIn('Your words that nothing goes live here are recorded.', self.said())
                self.assertIn('I keep your answer as "not sure"', said)
                self.assertIn('Nothing in your project was kept', said)

    def test_an_origin_that_could_not_be_reached_is_not_recorded_over_either(self):
        said = self.typed(['not read: the origin could not be asked (the files are as of the last fetch)'])
        self.assertEqual(self.records(), [])
        self.assertIn('I keep your answer as "not sure"', said)
        self.assertIn('Nothing in your project was kept', said)

    def test_the_same_run_with_the_files_read_does_record_it(
        self,
    ):  # the pair of the tests above: the guard is the cause
        self.deploy_workflow()
        with _paths.real_owner_checks(from_main=True), mock.patch('sfk.common.owner_asks'):
            self.by_hand([('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('Your words that nothing goes live here are recorded.', self.said())
        self.assertTrue(self.records())


def a_project_that_can_go_live():
    files, executable, kept = shapes.clean_small()
    files['.github/workflows/deploy.yml'] = (
        'name: deploy\non:\n  workflow_dispatch:\njobs:\n  deploy:\n    runs-on: ubuntu-latest\n    steps:\n'
        '      - run: ./deploy.sh production\n'
    )
    files['deploy.sh'] = '#!/bin/sh\necho "deploying $1"\n'
    return files, tuple(executable) + ('deploy.sh',), kept


TYPED = [  # every question this walk meets, with its answer: one this list does not name fails the walk
    (r'the repository you mean', 'y'),
    (r'two GitHub accounts', 'n'),
    (r'Allow one model family for both', 'y'),
    (r'practice or real', 'practice'),
    (r'does anything build or go live', 'no'),
    (r'Hide these files from the kit', 'y'),
    (r'Is this table right', 'y'),
    (r'Write it', 'y'),
    (r'type its name', 'no, nothing goes live here'),
    (r'Send the settings to GitHub now', 'n'),
]
UNTYPED = 'the owner has not typed that nothing does'  # the doctor's words for an answer that no record stands behind


@needs_sockets
class ThePracticeWalkKeepsTheNoWhereItBelongs(unittest.TestCase):
    def doctor(self, day):
        return day.run('doctor', limit=120).out

    def test_not_believed_before_the_landing_believed_after_it_and_voided_by_a_changed_file(self):
        need_openssl()
        files, executable, kept = a_project_that_can_go_live()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        r = day.run('setup', tty=True, typed=TYPED, answers=dict(ANSWERS), limit=240)
        self.assertEqual(r.code, 0, r.out[-400:])
        self.assertIn('Your words that nothing goes live here are recorded.', r.out)
        self.assertIn('The answers file was deleted.', r.out)  # set-up ended: the file goes
        self.assertIn(UNTYPED, self.doctor(day))  # before the landing: another command still counts it as "not sure"
        git = firstday.git
        git(day.project, 'add', '-f', '.factory/config.json')
        git(day.project, 'commit', '-q', '-m', 'the settings land')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        self.assertNotIn(UNTYPED, self.doctor(day))  # after it: the record is read and believed
        (day.project / 'deploy.sh').write_text('#!/bin/sh\necho "deploying somewhere else"\n')
        git(day.project, 'commit', '-qam', 'a changed deploy file')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        self.assertIn(UNTYPED, self.doctor(day))  # a changed deploy file voids the answer

    def test_a_refusal_before_anything_is_written_keeps_the_answers_file_and_the_corrected_run_ends_it(self):
        need_openssl()
        files, executable, kept = a_project_that_can_go_live()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        r = day.run('setup', tty=True, typed=TYPED, answers=dict(ANSWERS, repo='not a repository name'), limit=240)
        self.assertNotEqual(r.code, 0)
        self.assertTrue(day.answers_file.exists(), r.out[-400:])  # one answer to correct, then run again
        self.assertIn('The answers file was kept', r.out)
        self.assertFalse((day.project / '.factory' / 'config.json').exists())
        r = day.run('setup', tty=True, typed=TYPED, answers=dict(ANSWERS), limit=240)  # the one answer corrected
        self.assertEqual(r.code, 0, r.out[-400:])
        self.assertFalse(day.answers_file.exists())
        self.assertIn('The answers file was deleted.', r.out)

    def test_a_refusal_in_a_run_with_no_answers_file_and_no_chat_says_nothing_of_either(self):
        from test_set_up_second_round import TheWholeDayAtATerminal

        need_openssl()
        files, executable, kept = a_project_that_can_go_live()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        said = {r'practice or real': 'practice', r'does anything build or go live': 'yes'}
        typed = [(a, said.get(a, b)) for a, b in TheWholeDayAtATerminal.TYPED_REAL_NO_FILE]
        r = day.run('setup', tty=True, typed=[(r'Who set your checks up', '-')] + typed, limit=240)
        self.assertNotEqual(r.code, 0)
        self.assertIn('practice mode has no sandbox', r.out)  # the refusal itself
        self.assertNotIn('answers file', r.out.lower())
        self.assertNotIn('Read this to the owner', r.out)


def the_walk_that_cannot_read(day, how):
    """Make one reading fail for every command of the walk: `how` is a git subcommand the stand-in refuses, or a
    byte budget for the scan (the scan is cut when the files hold more than that)."""
    if how.isdigit():
        day.extra_env['FACTORY_SCAN_BYTES'] = how
        return
    real = day.bin / 'git-before-the-walk'
    (day.bin / 'git').rename(real)
    day.script(
        'git',
        '#!/bin/sh\nfor a in "$@"; do case "$a" in %s) echo "fatal: refused for this walk" >&2; exit 128;; esac; done\n'
        'exec "%s" "$@"\n' % (how, real),
    )


@needs_sockets
class ATypedNoOverFilesNotReadThroughTheRealCommand(unittest.TestCase):
    def walk(self, how, files=None, vouch=''):
        need_openssl()
        files, executable, kept = a_project_that_can_go_live()
        for i in range(4):  # 60,000 bytes each that name a deploy: more than the budget a walk may set
            files['docs/f%d.dat' % i] = 'we deploy production\n' + ('x' * 99 + '\n') * 600
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        the_walk_that_cannot_read(day, how)
        typed = [(r'larger than the scan reads', vouch)] + list(TYPED) if how.isdigit() else TYPED
        r = day.run('setup', tty=True, typed=typed, answers=dict(ANSWERS), limit=240)
        return day, r

    def assertNotRecorded(self, day, r):
        self.assertNotIn('Your words that nothing goes live here are recorded.', r.out)
        self.assertEqual(list(day.base.glob('**/approvals/**/*.json')), [], r.out[-300:])
        self.assertNotEqual(r.code, 0, r.out[-300:])  # practice mode refuses a project that may go live, "not sure"
        self.assertNotIn('the harness', r.out)  # and no step was silent for long enough to look hung
        self.assertNotIn('Traceback', r.out)

    def test_a_scan_cut_by_its_budget_is_not_recorded_over(self):
        day, r = self.walk('100000')
        self.assertNotRecorded(day, r)
        self.assertIn('practice mode has no sandbox', r.out)  # the no was not believed
        self.assertIn('holds more than one scan of it reads', r.out)  # and the words say the project is large
        self.assertIn('lowered (FACTORY_SCAN_BYTES), not raised', r.out)
        self.assertNotIn("I could not read the project's files", r.out)
        self.assertIn('type: I have checked: nothing here goes live', r.out)  # the one early question, nothing unasked
        self.assertIn('I have checked: nothing here goes live', r.out.split('practice mode has no sandbox')[-1])

    def test_the_owners_own_check_over_a_cut_scan_is_recorded_as_partly_read_and_practice_completes(self):
        day, r = self.walk('100000', vouch='I have checked: nothing here goes live')
        self.assertEqual(r.code, 0, r.out[-500:])
        self.assertIn('Your own check is kept as "partly read"', r.out)
        self.assertIn(
            'holds more than one scan', self.read_doctor(day)
        )  # before the landing it counts as "not sure", as any no does
        git = firstday.git
        git(day.project, 'add', '-f', '.factory/config.json')
        git(day.project, 'commit', '-q', '-m', 'the settings land')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        said = self.read_doctor(day)
        self.assertIn('marked partly read', said)  # after it doctor says it, as the page does
        self.assertNotIn(
            'holds more than one scan', said
        )  # the settings' own files joined the totals: the vouch does not depend on them
        far = day.project / 'docs' / 'f3.dat'  # a candidate the scan's budget did not reach
        before = far.read_text()
        far.write_text(before + 'aws s3 sync . s3://bucket\n')
        git(day.project, 'add', '-A')
        git(day.project, 'commit', '-q', '-m', 'an unread file now calls aws')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        changed = self.read_doctor(day)
        self.assertIn('docs/f3.dat', changed)  # the file that changed is named, though the scan never read it
        self.assertIn('since you answered', changed)
        far.write_text(before)
        git(day.project, 'add', '-A')
        git(day.project, 'commit', '-q', '-m', 'reverted')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        self.assertIn('marked partly read', self.read_doctor(day))  # reverted: the check stands again
        (day.project / 'ship2.sh').write_text('#!/bin/sh\necho "deploy production now"\n')
        (day.project / '.github' / 'workflows' / 'two.yml').write_text(
            'name: two\non:\n  workflow_dispatch:\njobs:\n  d:\n    runs-on: ubuntu-latest\n    steps:\n'
            '      - run: ./ship2.sh\n'
        )
        git(day.project, 'add', '-A')
        git(day.project, 'commit', '-q', '-m', 'a new deploy file')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        self.assertIn('has changed since you answered', self.read_doctor(day))  # a changed read part voids the vouch
        self.assertTrue(list(day.base.glob('**/approvals/**/*.json')), r.out[-300:])

    def read_doctor(self, day):
        return day.run('doctor', tty=True, limit=120).out

    def test_a_failed_list_of_the_files_is_not_recorded_over(self):
        day, r = self.walk('ls-tree')
        self.assertNotRecorded(day, r)
        self.assertIn('not read: the list of files', r.out)

    def test_a_failed_search_of_the_files_is_not_recorded_over(self):
        day, r = self.walk('grep')
        self.assertNotRecorded(day, r)
        self.assertIn("I could not read the project's files this time", r.out)

    def test_the_same_walk_with_the_files_read_records_it(self):
        day, r = self.walk('99000000')  # a budget above the default changes nothing
        self.assertIn('Your words that nothing goes live here are recorded.', r.out)


@needs_sockets
class TheDayOfAProjectTheScanCutsWithTheDefaultPair(unittest.TestCase):
    """A project too large for one scan, with a cloud tool on the path and the default pair (the other tool reviews, and
    its guard is not shown): the owner types the check over what was not read and that nothing here reaches a cloud,
    set-up completes, the settings land, and doctor is clean and says both answers stand as "partly read"."""

    def test_both_typed_answers_stand_after_the_settings_land(self):
        self.walk('aws')

    def test_with_no_cloud_tool_on_the_path_the_question_follows_the_cause_of_the_refusal(self):
        said = self.walk('')
        self.assertIn('I found files that look like a deploy', said)  # why it asks: no cloud tool is named
        self.assertNotIn('the cloud tools', said)

    def walk(self, cloud):
        from test_the_whole_first_day import DEFAULT_TOOLS

        need_openssl()
        files, executable, kept = a_project_that_can_go_live()
        for i in range(4):
            files['docs/f%d.dat' % i] = 'we deploy production\n' + ('x' * 99 + '\n') * 600
        day = firstday.Day(files, executable, kept=kept, cloud=cloud)
        self.addCleanup(day.close)
        the_walk_that_cannot_read(day, '100000')
        typed = [
            (r'larger than the scan reads', 'I have checked: nothing here goes live'),
            (r'type its name \(no, nothing here reaches a cloud\)', 'no, nothing here reaches a cloud'),
            (r'A model tool whose guard is not yet shown', 'no'),
            (r'the repository you mean', 'y'),
            (r'two GitHub accounts', 'n'),
            (r'practice or real', 'practice'),
            (r'does anything build or go live', 'no'),
            (r'Hide these files from the kit', 'y'),
            (r'Is this table right', 'y'),
            (r'Write it', 'y'),
            (r'type its name', 'no, nothing goes live here'),
            (r'Send the settings to GitHub now', 'n'),
        ]
        r = day.run('setup', tty=True, typed=typed, answers=dict(DEFAULT_TOOLS, tool='codex'), limit=240)
        self.assertEqual(r.code, 0, r.out[-800:])
        self.assertNotIn('No tool may run these jobs', r.out)
        self.assertIn('Your own check is kept as "partly read"', r.out)
        git = firstday.git
        git(day.project, 'add', '-f', '.factory/config.json')
        git(day.project, 'commit', '-q', '-m', 'the settings land')
        git(day.project, 'push', '-q', 'origin', 'main')
        git(day.project, 'fetch', '-q', 'origin')
        said = day.run('doctor', tty=True, limit=120).out
        self.assertNotIn('No tool may run these jobs', said)
        self.assertIn('what deploys here stands as your own check, marked partly read', said)
        self.assertIn('what reaches a cloud or a server stands as your own check, marked partly read', said)
        return r.out


class TheScanSaysItWorks(unittest.TestCase):
    def scan(self, waiting):
        import contextlib
        import io
        import time

        from freshstart import signscan

        def slow(root, cfg, new=False):
            time.sleep(0.35)
            return ['done'], {}

        out = io.StringIO()
        with mock.patch.object(signscan, 'BEAT', 0.1), mock.patch.object(signscan, '_scan_files', slow):
            with mock.patch.object(signscan, 'FETCH', [1] if waiting else []), contextlib.redirect_stdout(out):
                got = signscan._scan('/nowhere', {})
        return got, out.getvalue()

    def test_a_scan_where_a_person_waits_says_so_every_few_seconds(self):
        got, said = self.scan(True)
        self.assertEqual(got, (['done'], {}))
        self.assertGreaterEqual(said.count('still reading the files of your project for deploy signs'), 2, said)

    def test_a_scan_nobody_waits_for_says_nothing(self):
        self.assertEqual(self.scan(False)[1], '')


if __name__ == '__main__':
    unittest.main()


class TheVersionOfTheOwnersCheckHoldsWhatItCovers(unittest.TestCase):
    """The version of a typed answer is the files that hold a sign, not the totals of the read and not the kit's own."""

    def version(self, found):
        from freshstart import signscan

        texts = {p: 'deploy\n' for p in found}  # what `_scan` returns: the text of each entry
        with mock.patch.object(signscan, '_scan', return_value=(list(found), texts)):
            return signscan.digest('.')

    def test_the_totals_of_the_cut_and_the_kits_own_files_are_no_part_of_it(self):
        base = ['.github/workflows/ship.yml', 'not read: 3 more files were left (the first: a; kinds: x)']
        later = ['.github/workflows/ship.yml', 'not read: 9 more files were left (the first: b; kinds: y)']
        later += ['plan/trace.json', 'docs/plan/functional/a.ids.json']  # the kit's own plan files
        self.assertEqual(self.version(base)[:64], self.version(later)[:64])
        for script in ('.factory/run.sh', '.claude/hooks/x.sh'):  # a script there can run: it stays part of it
            self.assertNotEqual(self.version(base)[:64], self.version(base + [script])[:64])

    def test_a_new_file_that_deploys_changes_it(self):
        one = ['.github/workflows/ship.yml']
        self.assertNotEqual(self.version(one)[:64], self.version(one + ['.github/workflows/two.yml'])[:64])
