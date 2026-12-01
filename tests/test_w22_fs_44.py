"""Set-up that knows it can be killed, run twice and left half done. A killed set-up leaves a marker that
doctor and the next set-up say and clean up (only what that run wrote); one set-up or install at a time in a folder; the
records folder probed before GitHub is touched; what stays on GitHub said by name; a half-made branch of set-up's own
replaced; and one sentence for a master document already in place, the same in all three places."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from onboarding import install, publish, setup, wizard
from planning import requirement_ids
from setupguard import guard
from test_chat_words_in_setup import BASE, second_tools_guard_shown
from test_wizard import ANSWERS

import fake  # noqa: F401
from fake import FakeGitHub
from helpers import repo_with_origin
from sfk import common, plan
from sfk.common import DEFAULTS, FactoryError, merge, run

HERE = Path(__file__).resolve().parent
KILLER = """
import json, os, sys
sys.path[:0] = [%r, %r]
import _paths
from fake import FakeGitHub
from onboarding import wizard
from sfk import adapters
type(adapters.for_model({'command': ['codex']})).pretool_hook = True  # not about the arrangement of tools
import pathlib
wizard.run(pathlib.Path(sys.argv[1]), out=print, answers=json.loads(sys.argv[2]), env={},
           prove=lambda *a: os.kill(os.getpid(), 9), gh=(FakeGitHub(), FakeGitHub()))
""" % (str(HERE), str(HERE.parent / 'scripts'))


def commit(root, rel, text):
    """`text` written to `rel` and committed: what the project held when a run started."""
    (Path(root) / rel).parent.mkdir(parents=True, exist_ok=True)
    (Path(root) / rel).write_text(text)
    for cmd in (
        ['add', rel],
        ['-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'the owner', '--', rel],
    ):
        subprocess.run(['git', '-C', str(root), *cmd], check=True, capture_output=True)


def set_up(root, answers, gh=None, builder=None, lines=None, **kw):
    lines = [] if lines is None else lines
    pair = (gh or FakeGitHub(), builder or FakeGitHub())
    code = wizard.run(root, out=lines.append, answers=answers, env={}, prove=lambda *a: [], gh=pair, **kw)
    return code, lines, pair


NEW = '.factory/lessons.md'  # a file set-up writes that git does not track


class Marker(unittest.TestCase):
    def setUp(self):
        second_tools_guard_shown(self)  # this test is about something else than the arrangement of tools
        self.tmp, self.root = repo_with_origin()
        self.run_ = Path(self.root)

    def killed(self):
        """A run that wrote two files and was killed: it never reached its end."""
        commit(self.root, 'README.md', 'the owner had this')
        trail = guard.Trail(self.root, 'set-up')
        (self.run_ / NEW).parent.mkdir(exist_ok=True)
        (self.run_ / NEW).write_text('v1')
        trail.before(self.run_ / NEW, None)
        (self.run_ / NEW).write_text('written by the run')
        trail.will(self.run_ / NEW, 'written by the run')
        (self.run_ / 'README.md').write_text('the owner had this')
        trail.before(self.run_ / 'README.md', 'the owner had this')
        (self.run_ / 'README.md').write_text('changed by the run')
        trail.will(self.run_ / 'README.md', 'changed by the run')
        return trail

    def test_a_marker_lists_the_files_as_they_are_written_and_doctor_says_the_run_did_not_finish(self):
        self.killed()
        said = guard.unfinished(self.root)
        self.assertIn('An earlier set-up did not finish', said)
        self.assertIn('lessons.md', said)
        lines = []
        self.assertGreater(setup.doctor(merge(DEFAULTS, {'project': 'new'}), lines.append, root=self.root), 0)
        self.assertTrue(any('earlier set-up did not finish' in x for x in lines), lines)

    def test_clean_up_takes_back_exactly_what_the_run_wrote_and_nothing_else(self):
        self.killed()
        (self.run_ / 'owner.txt').write_text('never listed')
        out = []
        guard.clean(self.root, out.append)
        self.assertFalse((self.run_ / NEW).exists())
        self.assertEqual((self.run_ / 'README.md').read_text(), 'the owner had this')
        self.assertEqual((self.run_ / 'owner.txt').read_text(), 'never listed')
        self.assertEqual(guard.unfinished(self.root), '')

    def test_a_file_changed_since_by_the_owner_or_another_run_is_left_alone_and_named(self):
        self.killed()
        (self.run_ / NEW).write_text('the owner kept working in it')
        out = []
        guard.clean(self.root, out.append)
        self.assertEqual((self.run_ / NEW).read_text(), 'the owner kept working in it')
        self.assertIn('lessons.md', ' '.join(out))

    def test_the_next_set_up_says_it_and_takes_the_files_back_when_asked(self):
        self.killed()
        code, lines, _ = set_up(self.root, dict(ANSWERS, unfinished_cleanup='y'))
        said = '\n'.join(lines)
        self.assertIn('An earlier set-up did not finish', said)
        self.assertIn('I took back what the earlier run wrote', said)
        self.assertNotIn('written by the run', (self.run_ / NEW).read_text())  # set-up wrote its own
        self.assertEqual(guard.unfinished(self.root), '')

    def test_a_finished_run_leaves_no_marker_and_no_lock(self):
        code, lines, _ = set_up(self.root, ANSWERS)
        self.assertEqual(code, 0, lines)
        self.assertEqual(guard.unfinished(self.root), '')
        self.assertEqual([p.name for p in (self.run_ / '.git').glob('kilburn-*')], [])

    @slow
    @unittest.skipUnless(hasattr(os, 'kill'), 'needs signals')
    def test_a_real_kill_between_files_is_said_by_doctor_and_taken_back(self):
        own = tempfile.mkdtemp()  # the killed child never cleans its own temporary folders: they go with this one
        self.addCleanup(shutil.rmtree, own, True)
        env = dict(os.environ, TMPDIR=own)
        subprocess.run(
            [sys.executable, '-c', KILLER, str(self.root), json.dumps(ANSWERS)], capture_output=True, env=env
        )
        self.assertTrue((self.run_ / '.factory' / 'config.json').exists())  # written, and no message
        self.assertIn('did not finish', guard.unfinished(self.root))
        lines = []
        setup.doctor(merge(DEFAULTS, {'project': 'new'}), lines.append, root=self.root)
        self.assertTrue(any('earlier set-up did not finish' in x for x in lines), lines)
        (self.run_ / 'owner-note.txt').write_text('mine')
        code, lines, _ = set_up(self.root, dict(ANSWERS, unfinished_cleanup='y'))
        self.assertEqual(code, 0, lines)
        self.assertEqual((self.run_ / 'owner-note.txt').read_text(), 'mine')
        self.assertEqual(guard.unfinished(self.root), '')


class Lock(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def test_a_second_set_up_in_the_folder_is_refused_while_the_first_runs(self):
        inside, release, result = threading.Event(), threading.Event(), []

        def prove(*_):
            inside.set()
            release.wait(10)
            return []

        def first():
            result.append(
                wizard.run(self.root, out=lambda *_: None, answers=ANSWERS, env={}, prove=prove, gh=(FakeGitHub(),) * 2)
            )

        t = threading.Thread(target=first)
        t.start()
        self.assertTrue(inside.wait(10))
        try:
            with self.assertRaises(FactoryError) as e:
                set_up(self.root, ANSWERS)
            self.assertIn('Another set-up is running here, started at', str(e.exception))
            with self.assertRaises(FactoryError) as e:  # an install in the same folder is held off too
                install.install(self.root, {'project': 'new'}, 'claude-code', out=lambda *_: None)
            self.assertIn('is running here', str(e.exception))
        finally:
            release.set()
            t.join(20)
        self.assertEqual(result, [0])

    def test_a_lock_whose_process_is_gone_is_taken_over_with_a_sentence(self):
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        lock = Path(self.root) / '.git' / guard.LOCK
        lock.write_text(json.dumps({'pid': gone.pid, 'started': time.time() - 3600, 'what': 'set-up'}))
        code, lines, _ = set_up(self.root, ANSWERS)
        self.assertEqual(code, 0, lines)
        self.assertTrue(any('left behind and that process is gone' in x for x in lines), lines)
        self.assertFalse(lock.exists())

    def test_a_lock_held_by_a_live_process_is_never_taken(self):
        lock = Path(self.root) / '.git' / guard.LOCK
        lock.write_text(json.dumps({'pid': os.getppid(), 'started': time.time(), 'what': 'install'}))
        with self.assertRaises(FactoryError) as e:
            set_up(self.root, ANSWERS)
        self.assertIn('Another install is running here', str(e.exception))
        self.assertTrue(lock.exists())


class Records(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.answers = dict(ANSWERS, publish='y')

    def test_an_unwritable_records_folder_stops_set_up_before_it_touches_github(self):
        Path(self.root).parent.joinpath('.factory-records').write_text('a file where the folder should be')
        gh, builder = FakeGitHub(), FakeGitHub()
        counts = [gh.count_calls(), builder.count_calls()]
        code, lines, _ = set_up(self.root, self.answers, gh, builder)
        said = '\n'.join(lines)
        self.assertGreater(code, 0, said)
        self.assertIn('records folder', said)
        self.assertIn('I have not touched GitHub', said)
        self.assertNotIn('create_label', counts[0])
        self.assertNotIn('create_pr', counts[1])
        self.assertIn('Nothing in your project was kept', said)

    def test_the_probe_says_nothing_for_a_folder_that_can_be_written(self):
        self.assertEqual(guard.records_problem(self.root), '')


class Github(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.answers = dict(ANSWERS, publish='y')

    def test_a_network_drop_after_the_pull_request_opened_names_what_stays_on_github(self):
        gh, builder = FakeGitHub(), FakeGitHub()
        builder.fail('create_pr', 'HTTP 502 Bad Gateway', after=True)
        code, lines, _ = set_up(self.root, self.answers, gh, builder)
        said = '\n'.join(lines)
        self.assertGreater(code, 0, said)
        self.assertNotIn('Nothing in your project was kept', said)
        self.assertIn('stays, or may', said)
        self.assertIn('the status issue #', said)
        self.assertIn('the settings branch %s' % publish.BRANCH, said)
        self.assertIn('the labels the flow uses', said)
        self.assertIn('nothing for you to delete by hand', said)
        self.assertFalse((Path(self.root) / '.factory' / 'config.json').exists())  # and here, everything is put back

    def test_a_half_made_branch_of_its_own_is_replaced_by_a_run_with_other_answers(self):
        gh, builder = FakeGitHub(), FakeGitHub()
        builder.fail('create_pr', 'HTTP 502 Bad Gateway')
        set_up(self.root, self.answers, gh, builder)
        self.assertIn(publish.BRANCH, builder.pushed)  # the branch is on GitHub with no pull request
        code, lines, _ = set_up(self.root, dict(self.answers, parallel='4'), gh, builder)
        said = '\n'.join(lines)
        self.assertEqual(code, 0, said)
        self.assertNotIn('Delete that branch', said)
        self.assertEqual(builder.created_prs[0]['head'], publish.BRANCH)
        self.assertEqual(json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])['parallel'], 4)

    def test_a_branch_with_a_file_set_up_did_not_write_is_left_and_another_name_is_used(self):
        builder = FakeGitHub()
        builder.create_branch(publish.BRANCH, 'x')
        builder.pushed[publish.BRANCH]['src/planted.py'] = 'import os\n'
        builder.changed_files = lambda base, head: ['src/planted.py'] if head == publish.BRANCH else []
        code, lines, _ = set_up(self.root, self.answers, None, builder)
        self.assertEqual(code, 0, lines)
        self.assertEqual(builder.created_prs[0]['head'], publish.BRANCH + '-2')
        self.assertNotIn('src/planted.py', builder.pushed[publish.BRANCH + '-2'])
        self.assertIn('src/planted.py', builder.pushed[publish.BRANCH])  # theirs is not touched

    def test_a_run_that_made_nothing_on_github_still_says_nothing_was_kept(self):
        guard.KEPT.clear()
        self.assertEqual(guard.nothing_kept('Nothing was kept.'), 'Nothing was kept.')


class Hostile(unittest.TestCase):
    """The marker is a file anyone can write: what it names outside the project is never touched."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.outside = Path(self.tmp) / 'outside'
        self.outside.mkdir()
        (self.outside / 'x').write_text("not the kit's")
        (self.outside / 'dir').mkdir()
        self.link = Path(self.root) / 'link.txt'
        self.link.symlink_to(self.outside / 'x')

    def marker(self, rows):
        path = Path(self.root) / '.git' / guard.MARKER
        path.write_text(json.dumps({'what': 'set-up', 'pid': 1, 'started': 1, 'files': rows}))

    def test_a_path_that_leaves_the_project_is_skipped_and_named(self):
        self.marker(
            [
                {'path': '../outside/x', 'old': None, 'digest': None, 'dirs': []},
                {'path': str(self.outside / 'x'), 'old': 'overwritten', 'old_digest': 'a', 'digest': None, 'dirs': []},
                {'path': str(self.link), 'old': None, 'digest': None, 'dirs': [str(self.outside / 'dir')]},
            ]
        )
        self.assertIn('outside this project', guard.unfinished(self.root))
        out = []
        guard.clean(self.root, out.append)
        self.assertEqual((self.outside / 'x').read_text(), "not the kit's")
        self.assertTrue((self.outside / 'dir').is_dir())
        self.assertTrue(self.link.is_symlink())
        self.assertIn('outside this project', ' '.join(out))

    def test_a_row_that_is_not_a_mapping_is_skipped_and_named_and_doctor_goes_on(self):
        self.marker([7, 'x', {'path': 3}, {'path': 'ok.txt', 'old': None, 'digest': None, 'dirs': 'no'}])
        said = guard.unfinished(self.root)
        self.assertIn('could not be read', said)
        lines = []
        setup.doctor(merge(DEFAULTS, {'project': 'new'}), lines.append, root=self.root)
        self.assertTrue(any('did not finish' in x for x in lines), lines)
        guard.clean(self.root, lambda *_: None)
        self.assertEqual(guard.unfinished(self.root), '')


class Interrupted(unittest.TestCase):
    """A write cut between the hash and the end: an owner's edit is never taken for the run's own text."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.f = Path(self.root) / 'README.md'
        commit(self.root, 'README.md', 'the owner had this')

    def killed_write(self, text):
        guard.NOW.append(guard.Trail(self.root, 'set-up'))
        try:
            real = os.replace

            def cut(src, dst, *a, **k):
                real(src, dst, *a, **k)
                if Path(dst) == self.f:
                    raise SystemExit  # the process is gone right after the write

            with mock.patch.object(os, 'replace', cut), self.assertRaises(SystemExit):
                install.Journal(self.root).write(self.f, text)
        finally:
            guard.NOW.pop()

    def test_the_hash_is_on_disk_before_the_file_so_a_later_edit_by_the_owner_is_left_alone(self):
        self.f.write_text('the owner had this')
        self.killed_write('written by the run')
        self.f.write_text('the owner edited after the kill')
        guard.clean(self.root, lambda *_: None)
        self.assertEqual(self.f.read_text(), 'the owner edited after the kill')

    def test_a_run_cut_before_the_write_leaves_an_owners_file_as_it_was(self):
        self.f.write_text('the owner had this')
        trail = guard.Trail(self.root, 'set-up')
        trail.before(self.f, 'the owner had this')  # killed here: the file was never written
        out = []
        guard.clean(self.root, out.append)
        self.assertEqual(self.f.read_text(), 'the owner had this')
        self.assertNotIn('Left alone', ' '.join(out))

    def test_an_unhashed_file_that_differs_from_before_is_left_alone_and_named(self):
        trail = guard.Trail(self.root, 'set-up')
        trail.before(self.f, None)  # killed after the file appeared, before its hash was written down
        self.f.write_text('somebody wrote this')
        out = []
        guard.clean(self.root, out.append)
        self.assertTrue(self.f.exists())
        self.assertIn('README.md', ' '.join(out))

    def test_the_administrators_list_beside_the_records_is_in_the_marker_and_taken_back(self):
        guard.NOW.append(guard.Trail(self.root, 'set-up'))
        try:
            path = guard._records(self.root) / 'for-whoever-administers-github.txt'
            guard.write(path, '1. do it\n')
        finally:
            guard.NOW.pop()
        self.assertIn('for-whoever', guard.unfinished(self.root))
        guard.clean(self.root, lambda *_: None)
        self.assertFalse(path.exists())


class Stale(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.lock = Path(self.root) / '.git' / guard.LOCK

    def held(self, **info):
        self.lock.write_text(json.dumps(dict({'pid': os.getppid(), 'started': time.time(), 'what': 'set-up'}, **info)))

    def test_a_process_id_that_now_belongs_to_another_program_does_not_hold_the_lock(self):
        self.held(birth='a start time this process does not have')
        if not guard._birth(os.getppid()):
            self.skipTest('this system does not tell a process start time')
        code, lines, _ = set_up(self.root, ANSWERS)
        self.assertEqual(code, 0, lines)
        self.assertTrue(any('belongs to another program' in x for x in lines), lines)

    def test_a_lock_older_than_the_bound_is_taken_over_with_a_sentence(self):
        self.held(started=time.time() - guard.MAX_AGE - 60)
        code, lines, _ = set_up(self.root, ANSWERS)
        self.assertEqual(code, 0, lines)
        self.assertTrue(any('more than a day old' in x for x in lines), lines)

    def test_a_lock_that_cannot_be_read_names_its_file_and_how_to_clear_it(self):
        self.lock.write_text('not json')
        with self.assertRaises(FactoryError) as e:
            set_up(self.root, ANSWERS)
        self.assertIn(str(self.lock), str(e.exception))
        self.assertIn('delete that file', str(e.exception))


class Refusals(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def test_with_answers_given_and_no_answer_to_the_clean_up_the_marker_is_kept_and_set_up_refuses(self):
        trail = guard.Trail(self.root, 'set-up')
        (Path(self.root) / '.gitignore').write_text('half')
        trail.before(Path(self.root) / '.gitignore', None)
        with self.assertRaises(FactoryError) as e:
            set_up(self.root, ANSWERS)
        self.assertIn('did not finish', str(e.exception))
        self.assertIn('did not finish', guard.unfinished(self.root))
        self.assertFalse((Path(self.root) / '.git' / guard.LOCK).exists())  # and the lock is let go

    def test_a_link_at_the_records_folder_is_refused_before_github_is_touched(self):
        real = Path(self.tmp) / 'elsewhere'
        real.mkdir()
        (Path(self.root).parent / '.factory-records').symlink_to(real)
        self.assertIn('is a link', guard.records_problem(self.root))

    def test_a_branch_whose_open_pull_request_someone_else_made_is_not_written_to(self):
        builder = FakeGitHub()
        builder.create_branch(publish.BRANCH, 'x')
        builder.create_pr(publish.BRANCH, 'main', 't', 'b')
        builder.prs[0]['user'] = {'login': 'someone-with-push-access'}
        code, lines, _ = set_up(self.root, dict(ANSWERS, publish='y'), None, builder)
        self.assertEqual(code, 0, lines)
        self.assertEqual(builder.created_prs[-1]['head'], publish.BRANCH + '-2')
        self.assertEqual(builder.pushed[publish.BRANCH], {})

    def test_when_every_name_is_taken_it_stops_with_words_and_never_returns_an_unusable_name(self):
        builder = FakeGitHub()
        builder.branch_sha = lambda name: 'b' * 40
        builder.prs_for_branch = lambda name: [{'state': 'closed'}]
        with self.assertRaises(FactoryError) as e:
            guard.usable_branch(builder, 'main', {}, publish.BRANCH)
        self.assertIn('free name', str(e.exception))

    def test_a_single_call_that_failed_and_may_have_gone_through_is_said(self):
        guard.KEPT[:] = [('create_label', ('x',), None, False)]
        try:
            self.assertIn('may or may not have gone through', guard.nothing_kept('Nothing was kept.'))
        finally:
            guard.KEPT.clear()

    def test_a_refused_set_up_leaves_no_factory_folder_at_all(self):
        code, lines, _ = set_up(self.root, dict(ANSWERS, project_checks='test ! -d .factory'))
        self.assertEqual(code, 1, lines)
        self.assertFalse((Path(self.root) / '.factory').exists())


RACER = """
import os, sys, time
sys.path[:0] = [%r, %r]
import _paths
from setupguard import guard
from sfk.common import FactoryError
root, start = sys.argv[1], float(sys.argv[2])
while time.time() < start:
    pass
try:
    with guard.session(root, 'set-up', lambda *_: None):
        here = [x for x in os.listdir(root) if x.startswith('inside.')]
        open(os.path.join(root, 'inside.%%d' %% os.getpid()), 'w').close()
        print('entered', len(here))
        time.sleep(1.5)
        os.unlink(os.path.join(root, 'inside.%%d' %% os.getpid()))
except FactoryError:
    print('refused')
""" % (str(HERE), str(HERE.parent / 'scripts'))


class Race(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        lock = Path(self.root) / '.git' / guard.LOCK
        lock.write_text(json.dumps({'pid': gone.pid, 'started': time.time() - 99, 'what': 'set-up'}))

    def test_five_threads_on_a_stale_lock_get_exactly_one_in(self):
        inside, start = [], threading.Barrier(5)

        def one():
            start.wait()
            try:
                with guard.session(self.root, 'set-up', lambda *_: None):
                    inside.append(1)
                    time.sleep(0.5)
            except FactoryError:
                pass

        real = guard._alive

        def slow_alive(pid):  # every starter judges the lock stale before any of them takes it over
            time.sleep(0.05)
            return real(pid)

        threads = [threading.Thread(target=one) for _ in range(5)]
        with mock.patch.object(guard, '_alive', slow_alive):
            for t in threads:
                t.start()
            for t in threads:
                t.join(30)
        self.assertEqual(len(inside), 1)

    @slow
    def test_five_real_processes_on_a_stale_lock_get_exactly_one_in(self):
        start = str(time.time() + 1.5)
        procs = [
            subprocess.Popen([sys.executable, '-c', RACER, str(self.root), start], stdout=subprocess.PIPE, text=True)
            for _ in range(5)
        ]
        said = [p.communicate(timeout=60)[0] for p in procs]
        self.assertEqual(sum(x.startswith('entered') for x in said), 1, said)
        self.assertIn('entered 0', ''.join(said))


class Forged(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.r = Path(self.root)

    def marker(self, rows):
        (self.r / '.git' / guard.MARKER).write_text(json.dumps({'what': 'set-up', 'files': rows}))

    def test_a_forged_row_with_a_files_own_hash_does_not_delete_or_overwrite_a_file_set_up_does_not_write(self):
        (self.r / 'app.py').write_text('print(1)\n')
        row = lambda p, old: {  # noqa: E731
            'path': str(self.r / p),
            'old': old,
            'old_digest': 'x',
            'digests': [guard._hash((self.r / p).read_text())],
            'dirs': [],
        }
        self.marker([row('app.py', None), row('.git/config', 'overwritten')])
        out = []
        guard.clean(self.root, out.append)
        self.assertEqual((self.r / 'app.py').read_text(), 'print(1)\n')
        self.assertNotEqual((self.r / '.git' / 'config').read_text(), 'overwritten')
        self.assertIn("not set-up's", ' '.join(out))

    def test_a_kill_after_the_formatters_write_leaves_a_way_to_tell_the_run_from_an_owner(self):
        readme = self.r / 'README.md'
        commit(self.root, 'README.md', 'the owner had this')

        def format_then_die(root, cmd, path, text=None, keep=True, out=None):
            Path(path).write_text(text)  # the formatter's write: the run's text is in the owner's file
            raise SystemExit

        guard.NOW.append(guard.Trail(self.root, 'set-up'))
        try:
            with mock.patch.object(install, 'format_file', format_then_die), self.assertRaises(SystemExit):
                install.Journal(self.root, 'fmt').write(readme, 'written by the run')
        finally:
            guard.NOW.pop()
        guard.clean(self.root, lambda *_: None)
        self.assertEqual(readme.read_text(), 'the owner had this')  # taken back: it was the run's own text


class Newer(unittest.TestCase):
    """The four items: a "no" to sending, settings deleted by hand, the proof's scratch copies, a failed proof."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.r = Path(self.root)

    def tree(self):
        files = {
            str(p.relative_to(self.r)): p.read_bytes()
            for p in self.r.rglob('*')
            if p.is_file() and '.git' not in p.relative_to(self.r).parts[:1]
        }
        kept = {k: (self.r / '.git' / k).read_bytes() for k in ('info/exclude',) if (self.r / '.git' / k).exists()}
        return files, kept, (self.r / '.git' / 'kit-setup-digest').exists()

    def test_answering_no_to_sending_takes_back_what_set_up_wrote_and_says_so(self):
        before = self.tree()
        lines = []
        replies = dict(BASE, **{'Send the settings': 'n', 'Write it': 'y'})
        typed = lambda prompt='': next((v for k, v in replies.items() if k in prompt), '')  # noqa: E731
        with (
            mock.patch('builtins.input', typed),
            mock.patch.object(wizard, 'need_terminal', lambda: None),
        ):  # a terminal
            code = wizard.run(
                self.root, ask=input, out=lines.append, env={}, prove=lambda *a: [], gh=(FakeGitHub(),) * 2
            )
        self.assertEqual(code, 0, lines)
        self.assertIn(guard.DECLINED, lines)
        self.assertEqual(self.tree(), before)

    def test_a_failed_proof_leaves_the_working_copy_as_it_was_and_says_nothing_was_kept_truly(self):
        before = self.tree()
        lines = []
        code = wizard.run(
            self.root,
            out=lines.append,
            answers=ANSWERS,
            env={},
            prove=lambda *a: ['the gate was not proved'],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        self.assertGreater(code, 0)
        self.assertTrue(any('Nothing in your project was kept' in x for x in lines), lines)
        self.assertEqual(self.tree(), before)

    def test_settings_deleted_by_hand_while_main_holds_them_are_refused_with_the_command_to_restore(self):
        config = self.r / '.factory' / 'config.json'
        config.parent.mkdir()
        config.write_text('{"project": "existing"}\n')

        def git(*a):
            subprocess.run(
                ['git', '-C', str(self.r), '-c', 'user.name=o', '-c', 'user.email=o@x', *a],
                check=True,
                capture_output=True,
            )

        git('add', '-A')
        git('commit', '-q', '-m', 'settings')
        git('push', '-q', 'origin', 'HEAD:main')
        git('fetch', '-q', 'origin', 'main')
        config.unlink()
        asked = []
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, ask=lambda *a: asked.append(a) or '', out=lambda *_: None, env={})
        self.assertIn('already set up', str(e.exception))
        self.assertIn('git checkout origin/main -- .factory/config.json', str(e.exception))
        self.assertEqual(asked, [])
        self.assertFalse(config.exists())

    def test_the_proofs_scratch_copies_are_in_the_marker_and_gone_after_a_kill_and_a_failed_proof(self):
        before_dir = tempfile.tempdir
        guard.NOW.append(guard.Trail(self.root, 'set-up'))
        try:
            ctx = guard.scratch()
            ctx.__enter__()  # the run is killed inside the proof: no exit
            made = Path(tempfile.mkdtemp(prefix='factory-proof-'))
            self.assertEqual(made.parent.name, 'kilburn-scratch-%d' % os.getpid())
            self.assertIn(str(made.parent), json.loads((self.r / '.git' / guard.MARKER).read_text())['scratch'])
        finally:
            guard.NOW.pop()
            tempfile.tempdir = before_dir
        guard.clean(self.root, lambda *_: None)
        self.assertFalse(made.exists())
        guard.NOW.append(guard.Trail(self.root, 'set-up'))
        try:
            with self.assertRaises(RuntimeError), guard.scratch():
                made = Path(tempfile.mkdtemp(prefix='factory-proof-'))
                raise RuntimeError
        finally:
            guard.NOW.pop()
        self.assertFalse(made.exists())
        self.assertEqual(tempfile.tempdir, before_dir)


class Round4(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.r = Path(self.root)

    def git(self, *a, cwd=None):
        return subprocess.run(['git', '-C', str(cwd or self.r), *a], check=True, capture_output=True, text=True).stdout

    def test_the_answers_route_says_the_settings_are_not_sent_and_the_exact_commands_remove_them(self):
        before = {p.relative_to(self.r).as_posix() for p in self.r.rglob('*') if p.is_file() and '.git' not in p.parts}
        code, lines, _ = set_up(self.root, dict(ANSWERS, publish='n'))
        said = '\n'.join(lines)
        self.assertIn('NOT sent to GitHub: this project is not set up yet', said)
        self.assertTrue((self.r / '.factory' / 'config.json').exists())
        command = said.split('remove them with: ')[1].splitlines()[0]
        subprocess.run(command, shell=True, check=True, capture_output=True)
        after = {p.relative_to(self.r).as_posix() for p in self.r.rglob('*') if p.is_file() and '.git' not in p.parts}
        self.assertEqual(after, before)

    def settings_on(self, branch):
        (self.r / '.factory').mkdir(exist_ok=True)
        (self.r / '.factory' / 'config.json').write_text('{"project": "existing", "main": "%s"}\n' % branch)
        self.git('add', '-A')
        self.git('-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'settings')
        self.git('push', '-q', 'origin', 'HEAD:refs/heads/%s' % branch)
        self.git(
            '--git-dir', str(Path(self.tmp) / 'origin.git'), 'symbolic-ref', 'HEAD', 'refs/heads/%s' % branch, cwd='.'
        )
        self.git('fetch', '-q', 'origin')
        (self.r / '.factory' / 'config.json').unlink()

    def test_settings_deleted_where_the_default_branch_is_not_main_are_found_through_git(self):
        self.settings_on('develop')
        self.git('remote', 'set-head', 'origin', 'develop')
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, ask=lambda *a: '', out=lambda *_: None, env={})
        self.assertIn('git checkout origin/develop -- .factory/config.json', str(e.exception))

    def test_with_origins_default_unknown_the_branches_origin_has_are_tried(self):
        self.settings_on('develop')
        self.git('remote', 'set-head', 'origin', '-d')
        self.assertIn('origin/develop', guard.deleted_settings(self.root, run))

    def test_a_forged_row_for_a_file_the_owner_owns_is_left_alone(self):
        commit(self.root, 'README.md', 'the owner wrote this')
        (self.r / '.gitignore').write_text('untracked, older than the run')
        os.utime(self.r / '.gitignore', (1, 1))
        trail = guard.Trail(self.root, 'set-up')
        head = guard._hash('the owner wrote this')
        rows = [
            {'path': str(self.r / 'README.md'), 'old': None, 'old_digest': None, 'digests': [head], 'dirs': []},
            {'path': str(self.r / 'README.md'), 'old': 'evil', 'old_digest': head, 'digests': [head], 'dirs': []},
            {
                'path': str(self.r / '.gitignore'),
                'old': None,
                'old_digest': None,
                'digests': [guard._hash(self.r / '.gitignore')],
                'dirs': [],
            },
        ]
        trail.mine = rows
        trail.save()
        guard.clean(self.root, lambda *_: None)
        self.assertEqual((self.r / 'README.md').read_text(), 'the owner wrote this')
        self.assertTrue((self.r / '.gitignore').exists())

    def test_the_practice_stop_names_the_network_when_the_scan_only_could_not_read(self):
        from freshstart import repo as repo_words

        cfg = merge(DEFAULTS, {'mode': 'practice'})
        with mock.patch('freshstart.deploysigns.signs', lambda *a, **k: ['not read: the origin could not be fetched']):
            said = repo_words.practice_stop(cfg, self.root)
        self.assertIn('could not read the project from GitHub just now', said)
        self.assertIn('the origin could not be fetched', said)
        with mock.patch('freshstart.deploysigns.signs', lambda *a, **k: ['deploy.yml', 'not read: x']):
            self.assertEqual(repo_words.practice_stop(cfg, self.root), repo_words.PRACTICE_GOES_LIVE)


class Master(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        doc = Path(self.root) / plan.PRD
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text('# Our own master requirements document\n\nThe app must be fast.\n')
        self.sentence = plan.master_collision(self.root)

    def test_the_sentence_is_one_and_empty_when_there_is_no_collision(self):
        self.assertIn(plan.PRD, self.sentence)
        self.assertNotIn('\n', self.sentence)
        _, clean = repo_with_origin()
        self.assertEqual(plan.master_collision(clean), '')
        (Path(self.root) / plan.PRD).write_text('%s\n%s\n' % (plan.REQ_BEGIN, plan.REQ_END))
        self.assertEqual(plan.master_collision(self.root), '')

    def test_set_up_says_it_before_the_first_question(self):
        asked = []
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, ask=lambda *a: asked.append(a) or '', out=lambda *_: None, env={})
        self.assertEqual(str(e.exception), common.CHAT_SAYS)  # the owner's typed yes comes before anything is written
        self.assertEqual(asked, [])
        self.assertEqual(guard.unfinished(self.root), '')  # nothing was written

    def test_the_plan_problem_list_says_the_same_sentence(self):
        problems = plan.prd_problems(self.root, (Path(self.root) / plan.PRD).read_text(), None)
        self.assertIn('%s:1: %s' % (plan.PRD, self.sentence), problems)

    def test_the_requirement_ids_refusal_says_the_same_sentence(self):
        with self.assertRaises(FactoryError) as e:
            requirement_ids.make(self.root, 'doc.md', '- The app must be fast.\n')
        self.assertEqual(str(e.exception), self.sentence)


if __name__ == '__main__':
    unittest.main()
