"""tests/push.py pushes only a tree that passed, and never a tree it did not check."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import push


class Git:
    """Stands in for the commands: records them, and answers as the case says."""

    def __init__(self, fast=0, pushes=(0,), merge=0, fetch=0):
        self.ran, self.fast, self.pushes, self.merge, self.fetch, self.fetched = (
            [],
            fast,
            list(pushes),
            merge,
            fetch,
            [],
        )

    def __call__(self, *argv):
        self.ran.append(' '.join(argv[-2:]) if argv[0] != 'git' else ' '.join(argv[:2]))
        if argv[:2] == ('git', 'push'):
            return self.pushes.pop(0)
        if argv[:2] == ('git', 'merge'):
            return self.merge
        if argv[:2] == ('git', 'fetch'):
            self.fetched.append(argv[-1])
            return self.fetch
        return self.fast if argv[-1] == 'tests/fast.py' else 0


class Push(unittest.TestCase):
    def run_it(
        self,
        git,
        again=lambda: 0,
        name='work',
        dirty='',
        oldest=lambda: '/x/python3.9',
        head=lambda: 'c0ffee',
        root=False,
    ):
        said = []
        code = push.push(
            sh=git,
            again=again,
            name=name,
            say=said.append,
            dirty=lambda: dirty,
            oldest=oldest,
            name_of=lambda p: 'Python X (%s)' % p,
            head=head,
            is_root=lambda: root,
        )
        self.first = said.pop(0)  # the first line names the interpreters it judged on
        return code, said

    def test_a_tree_that_passed_is_pushed(self):
        git = Git()
        code, said = self.run_it(git)
        self.assertEqual((code, said), (0, ['pushed work']))
        self.assertLess(git.ran.index('git merge'), git.ran.index('git push'))  # what is pushed is the merged tree

    def test_the_fast_set_runs_again_under_the_oldest_python_and_a_failure_there_stops_the_push(self):
        class Old(Git):
            def __call__(self, *argv):
                if '--python' in argv:
                    self.ran.append('old python')
                    return 1
                return super().__call__(*argv)

        git = Old()
        code, said = self.run_it(git, oldest=lambda: '/x/python3.9')
        self.assertEqual(code, 1)
        self.assertIn('old python', git.ran)
        self.assertNotIn('git push', git.ran)
        self.assertIn('failed under Python 3.9', said[0])

    def test_started_as_root_the_rights_modules_also_run_as_a_user_that_is_not_root_behind_a_link(self):
        ran = []

        class Spy(Git):
            def __call__(self, *argv):
                if '--non-root' in argv:
                    ran.append(argv)
                    return 0
                return super().__call__(*argv)

        git = Spy()
        code, said = self.run_it(git, root=True)
        self.assertEqual((code, said), (0, ['pushed work']))
        self.assertIn('as a user that is not root', self.first)  # the first line says it, and on which Python
        (argv,) = ran
        self.assertIn('--linked-tmp', argv)
        only = argv[argv.index('--only') + 1].split(',')
        self.assertIn('test_approval_sync_fresh_folder', only)  # a module that holds a rights fault is in it
        self.assertIn('test_w22_fs_21_core', only)  # and one that failed behind a link
        self.assertFalse([m for m in only if push.WALKS.search(m)])  # no whole walk

    def test_a_failure_as_a_user_that_is_not_root_stops_the_push(self):
        class Spy(Git):
            def __call__(self, *argv):
                return 1 if '--non-root' in argv else super().__call__(*argv)

        git = Spy()
        code, said = self.run_it(git, root=True)
        self.assertEqual(code, 1)
        self.assertNotIn('git push', git.ran)
        self.assertIn('not root', said[0])

    def test_where_the_account_is_not_root_the_run_is_not_made_twice(self):
        class Spy(Git):
            def __call__(self, *argv):
                assert '--non-root' not in argv, argv
                return super().__call__(*argv)

        code, said = self.run_it(Spy(), root=False)
        self.assertEqual(code, 0)
        self.assertNotIn('not root', self.first)

    def test_the_rights_modules_are_found_by_their_words_and_hold_no_walk(self):
        found = push.rights_modules()
        self.assertIn('test_approvals', found)  # it names chmod and read-only files
        self.assertFalse([m for m in found if push.WALKS.search(m)])

    def test_a_pass_under_the_oldest_python_lets_the_push_go_and_it_ran_before_the_push(self):
        git = Git()
        code, said = self.run_it(git, oldest=lambda: '/x/python3.9')
        self.assertEqual((code, said), (0, ['pushed work']))
        self.assertLess(git.ran.index('--python /x/python3.9'), git.ran.index('git push'))

    def test_without_the_oldest_python_it_says_how_to_get_it_and_goes_on(self):
        code, said = self.run_it(Git(), oldest=lambda: '')
        self.assertEqual(code, 0)
        self.assertEqual(said[0], 'not run on Python 3.9: install it with `uv python install 3.9.6`')

    def test_the_first_line_names_the_interpreters_it_judged_on_so_one_is_never_taken_for_another(self):
        self.run_it(Git(), oldest=lambda: '/x/python3.9')
        self.assertEqual(self.first, 'judged on Python X (%s) and Python X (/x/python3.9)' % push.sys.executable)
        self.run_it(Git(), oldest=lambda: '')
        self.assertIn('no older Python', self.first)

    def test_the_older_look_is_made_on_3_9_6_when_uv_finds_it_and_on_a_python3_9_otherwise(self):
        folder = Path(tempfile.mkdtemp())
        on_path, from_uv = folder / 'python3.9', folder / 'py396'
        for each in (on_path, from_uv):
            each.write_text('#!/bin/sh\n')
            each.chmod(0o755)
        uv = folder / 'uv'
        uv.write_text('#!/bin/sh\necho "%s"\n' % from_uv)
        uv.chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': str(folder), 'HOME': str(folder)}):
            self.assertEqual(push.oldest_python(), str(from_uv))  # uv answered, and not the python3.9 on the path
            uv.write_text('#!/bin/sh\nexit 2\n')
            self.assertEqual(push.oldest_python(), str(on_path))  # uv has none: the python3.9 on the path
            on_path.unlink()
            self.assertEqual(push.oldest_python(), '')

    def test_a_uv_that_does_not_answer_does_not_hold_the_push(self):
        folder = Path(tempfile.mkdtemp())
        uv = folder / 'uv'
        uv.write_text('#!/bin/sh\necho never\n')
        uv.chmod(0o755)
        stuck = subprocess.TimeoutExpired('uv', 60)
        with mock.patch.dict(os.environ, {'PATH': str(folder), 'HOME': str(folder)}):

            def asked(*argv, **options):
                self.assertTrue(0 < options.get('timeout', 0) <= 120, 'uv is asked with no limit of time')
                raise stuck

            with mock.patch.object(push.subprocess, 'run', side_effect=asked):
                self.assertEqual(push.oldest_python(), '')

    def test_exactly_the_commit_that_was_tested_is_uploaded_not_the_name_of_the_branch(self):
        uploaded = []

        class Spy(Git):
            def __call__(self, *argv):
                if argv[:2] == ('git', 'push'):
                    uploaded.append(argv[-1])
                return super().__call__(*argv)

        code, _ = self.run_it(Spy(), head=lambda: 'c0ffee')
        self.assertEqual((code, uploaded), (0, ['c0ffee:refs/heads/work']))

    def test_a_commit_made_in_the_checkout_while_the_checks_ran_is_not_uploaded_and_the_run_says_so(self):
        heads = iter(['c0ffee', 'badbad'])  # the merged commit tested; then a commit made while the checks ran
        git = Git()
        code, said = self.run_it(git, head=lambda: next(heads))
        self.assertEqual(code, 1)
        self.assertNotIn('git push', git.ran)
        self.assertEqual(
            said[-1], 'not pushed: the checkout changed while the checks ran: nothing was uploaded; run it again'
        )

    def test_an_edit_made_to_the_tree_while_the_checks_ran_is_not_uploaded_either(self):
        states = iter(['', ' M scripts/sfk/words.py'])  # clean when it began; edited by the time the checks ended
        git = Git()
        code, said = self.run_it(git)
        self.assertEqual(code, 0)  # control: clean throughout
        git = Git()
        said = []
        code = push.push(
            sh=git,
            again=lambda: 0,
            name='work',
            say=said.append,
            dirty=lambda: next(states),
            oldest=lambda: '/x/python3.9',
            name_of=lambda p: 'P',
            head=lambda: 'c0ffee',
        )
        self.assertEqual(code, 1)
        self.assertNotIn('git push', git.ran)
        self.assertIn('the checkout changed while the checks ran', said[-1])

    def test_each_merge_of_the_second_look_loop_uploads_the_commit_it_checked(self):
        uploaded = []

        class Spy(Git):
            merges = 0

            def __call__(self, *argv):
                if argv[:2] == ('git', 'push'):
                    uploaded.append(argv[-1])
                if argv[:2] == ('git', 'merge'):
                    Spy.merges += 1
                return super().__call__(*argv)

        code, _ = self.run_it(Spy(pushes=[1, 0]), head=lambda: 'merge%d' % Spy.merges, again=lambda: 0)
        self.assertEqual(code, 0)
        self.assertEqual(
            uploaded, ['merge1:refs/heads/work', 'merge2:refs/heads/work']
        )  # each is the commit it checked

    def test_a_failing_fast_set_is_never_pushed(self):
        git = Git(fast=1)
        code, said = self.run_it(git)
        self.assertEqual(code, 1)
        self.assertNotIn('git push', git.ran)
        self.assertIn('fast set failed', said[0])

    def test_after_a_second_merge_the_fast_set_run_again_decides(self):
        git = Git(pushes=[1, 0])
        self.assertEqual(self.run_it(git, again=lambda: 0)[0], 0)
        self.assertEqual(git.ran.count('git merge'), 2)  # the tree that someone moved is merged again
        git = Git(pushes=[1, 0])
        code, said = self.run_it(git, again=lambda: 1)  # the two pushes fail together: only the merged tree shows it
        self.assertEqual((code, git.ran.count('git push')), (1, 1))

    def test_a_merge_that_needs_a_hand_stops_it(self):
        git = Git(merge=1)
        self.assertEqual(self.run_it(git)[0], 1)
        self.assertNotIn('git push', git.ran)

    def test_main_is_fetched_first_so_the_change_note_check_is_never_skipped(self):
        git = Git()
        self.run_it(git)
        self.assertEqual(git.fetched, ['+main:refs/remotes/origin/main', 'work'])  # main first, then the branch

    def test_a_head_that_cannot_be_fetched_stops_it(self):
        git = Git(fetch=1)
        code, said = self.run_it(git)
        self.assertEqual((code, git.ran), (1, ['git fetch']))
        self.assertIn('could not be fetched', said[0])

    def test_the_second_look_runs_what_either_side_touched_and_what_holds_the_whole_tree(self):
        tests = ['test_a', 'test_b', 'test_formats_doc', 'test_published_words', 'test_ceilings', 'test_new_walk']
        mine, theirs = ['scripts/sfk/plan.py', 'tests/test_b.py'], ['tests/walk.py', 'docs/SETTINGS.md']
        self.assertEqual(
            push.second_look((mine, theirs), tests),
            ['test_b', 'test_ceilings', 'test_formats_doc', 'test_new_walk', 'test_published_words'],
        )
        self.assertIsNone(push.second_look(None, tests))  # the sides could not be told: everything runs

    def test_a_side_that_changed_only_documents_does_not_run_the_walks_again(self):
        tests = ['test_formats_doc', 'test_published_words', 'test_new_walk', 'test_end_to_end', 'test_x']
        words = ['docs/program/BUILD-LEDGER.md', 'changes/a-note.md']
        code = ['scripts/sfk/plan.py', 'tests/test_x.py']
        for sides in ((words, code), (code, words)):
            self.assertEqual(push.second_look(sides, tests), ['test_formats_doc', 'test_published_words', 'test_x'])
        self.assertIn('test_new_walk', push.second_look((code, code), tests))  # code met code: the walks run

    def test_the_check_after_a_second_merge_names_those_files_to_the_fast_runner(self):
        ran = []  # a rule one push adds and a file the other adds that breaks it: only the merged tree shows it

        def record(*argv):
            ran.append(argv[1:])
            return 1

        self.assertEqual(push.again(sh=record, touched=lambda: (['tests/test_push.py'], ['scripts/x.py'])), 1)
        self.assertEqual(ran[0][:2], ('tests/fast.py', '--only'))
        self.assertIn('test_push', ran[0][2].split(','))
        self.assertIn('test_published_words', ran[0][2].split(','))
        self.assertEqual(push.again(sh=lambda *argv: 0, touched=lambda: None), 0)
        ran.clear()
        push.again(sh=record, touched=lambda: None)
        self.assertEqual(ran, [('tests/fast.py',)])  # no sides to tell apart: the whole fast set

    def test_the_two_sides_of_a_merge_are_read_from_git(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)

        def git(*argv):
            subprocess.run(
                ['git', '-c', 'user.name=t', '-c', 'user.email=t'] + list(argv),
                cwd=str(root),
                check=True,
                capture_output=True,
            )

        git('init', '-q', '-b', 'work')
        (root / 'base.txt').write_text('base\n')
        git('add', '-A')
        git('commit', '-q', '-m', 'base')
        self.assertIsNone(push.touched(root))  # not a merge: nothing to tell apart
        git('checkout', '-q', '-b', 'theirs')
        (root / 'theirs.py').write_text('x = 1\n')
        git('add', '-A')
        git('commit', '-q', '-m', 'theirs')
        git('checkout', '-q', 'work')
        (root / 'mine.py').write_text('y = 1\n')
        git('add', '-A')
        git('commit', '-q', '-m', 'mine')
        git('merge', '-q', '--no-edit', 'theirs')
        self.assertEqual(push.touched(root), (['mine.py'], ['theirs.py']))

    def test_a_tree_with_changes_that_are_not_committed_is_never_tested_or_pushed(self):
        git = Git()  # the tests would see the change and the push would not carry it
        code, said = self.run_it(git, dirty=' M scripts/sfk/words.py')
        self.assertEqual((code, git.ran), (1, []))
        self.assertIn('commit or put away your changes first', said[0])

    def test_git_itself_is_asked_what_is_not_committed(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        self.assertEqual(push.unsaved(root), '')
        (root / 'new_module.py').write_text('x = 1\n')  # a new file the committed code may import: never pushed
        self.assertIn('new_module.py', push.unsaved(root))
        self.assertTrue(push.unsaved(root / 'not-there'))  # git cannot say: treated as not clean

    def test_main_is_never_pushed_from_here(self):
        git = Git()
        self.assertEqual(self.run_it(git, name='main')[0], 1)
        self.assertEqual(git.ran, [])


if __name__ == '__main__':
    unittest.main()
