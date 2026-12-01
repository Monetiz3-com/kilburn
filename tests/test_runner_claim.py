"""The runner's hold on a project is a claim on one ref of the project's origin: of two runners that start together
exactly one wins, and a runner that was taken over finds its renewal refused and starts nothing."""

import json
import os
import shutil
import socket
import subprocess
import time
import unittest
from pathlib import Path
from unittest import mock

from _paths import set_id

import test_decisions
from management import claimwords
from reporting import haltside

from repo_helpers import Project
from sfk import halts
from sfk.common import FactoryError

NOW = test_decisions.NOW


def sh(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()


class RunnerClaim(unittest.TestCase):
    def setUp(self):
        self.p = Project(rules={'owners': ['olive'], 'page_issue': 90})
        self.gh = self.p.gh
        self.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        self.cfg = self.p.cfg()
        self.a = self.p.root
        origin = self.origin = sh('git', '-C', str(self.a), 'config', '--get', 'remote.origin.url')
        self.b = Path(str(self.a) + '-second')  # another computer's clone of the same project
        sh('git', 'clone', '-q', origin, str(self.b))
        for root in (self.a, self.b):
            (root / '.factory').mkdir(exist_ok=True)
        set_id(self.b, 'second-computer')
        set_id(self.a, 'first-computer')
        shutil.copy(self.a / '.factory' / 'config.json', self.b / '.factory' / 'config.json') if (
            self.a / '.factory' / 'config.json'
        ).exists() else None
        mock.patch.dict(os.environ, NOW).start()
        self.addCleanup(mock.patch.stopall)
        for held in (halts.CLAIMED, halts.GEN, halts.CHECKED, halts.WATCH):
            self.addCleanup(held.clear)
        from management import claimwatch

        claimwatch.SAID.clear()

    def test_of_two_runners_that_start_together_exactly_one_holds_the_project(self):
        first = halts.claim(self.cfg, self.a)
        second = halts.claim(self.cfg, self.b)
        self.assertEqual(first, '')
        self.assertIn('Another runner', second)  # it is told who won, in the words of the mark
        self.assertEqual(halts.hold(self.gh, self.cfg, self.b)[:14], 'Another runner')

    def test_a_runner_that_was_taken_over_is_refused_its_renewal_and_starts_nothing(self):
        self.assertEqual(halts.hold(self.gh, self.cfg, self.a), '')
        self.assertEqual(halts.hold(self.gh, self.cfg, self.a), '')  # renewed: a fast-forward of its own value
        halts.take_over(self.gh, self.cfg, self.a)  # the owner's takeover
        self.assertIn('Another runner', halts.hold(self.gh, self.cfg, self.a))  # its renewal is refused
        halts.CLAIMED.pop(str(self.b), None)
        self.assertEqual(halts.claim(self.cfg, self.b), '')  # a runner that starts afterwards is free to

    def test_a_clean_stop_frees_the_claim(self):
        with halts.holding(self.gh, self.cfg, self.a):
            self.assertEqual(halts.hold(self.gh, self.cfg, self.a), '')
        self.assertEqual(halts.claim(self.cfg, self.b), '')

    def test_a_silent_claim_is_taken_over_by_watching_it_whatever_time_it_says(self):
        clock = [1000.0]
        mock.patch.object(halts.time, 'monotonic', lambda: clock[0]).start()
        stale = halts.runner_stale(self.cfg)
        for said in ('2099-01-01T00:00:00Z', '2000-01-01T00:00:00Z'):  # a clock far ahead, and one far behind
            sh('git', '-C', self.origin, 'update-ref', '-d', halts.CLAIM)
            halts.CLAIMED.clear()
            halts.WATCH.clear()
            with mock.patch.dict(os.environ, {'FACTORY_NOW': said}):
                self.assertEqual(halts.claim(self.cfg, self.b), '')  # written by a runner whose clock says `said`
            self.assertIn('Another runner', halts.claim(self.cfg, self.a), said)  # first seen: not taken over early
            clock[0] += stale - 1
            self.assertIn('Another runner', halts.claim(self.cfg, self.a), said)
            clock[0] += 2  # it has stood unchanged for the whole period
            self.assertEqual(halts.claim(self.cfg, self.a), '', said)

    def silence_file(self):
        return os.path.join(sh('git', '-C', str(self.a), 'rev-parse', '--absolute-git-dir'), 'factory-claim-seen')

    def test_a_new_process_learns_the_silence_from_the_file_and_takes_over_a_dead_claim(self):
        self.assertEqual(halts.claim(self.cfg, self.b), '')  # a claim, and the runner that wrote it dies
        tip = sh('git', '-C', self.origin, 'rev-parse', halts.CLAIM)
        stale = halts.runner_stale(self.cfg)
        halts.WATCH.clear()  # a process that has never seen it
        with open(self.silence_file(), 'w') as f:
            json.dump({'tip': tip, 'at': time.time() - stale - 5}, f)  # this computer first saw this tip long ago
        self.assertEqual(halts.claim(self.cfg, self.a), '')

    def test_the_watch_starts_from_now_when_the_file_cannot_be_trusted(self):
        self.assertEqual(halts.claim(self.cfg, self.b), '')
        tip = sh('git', '-C', self.origin, 'rev-parse', halts.CLAIM)
        old = time.time() - halts.runner_stale(self.cfg) - 5
        for said in (
            None,  # no file
            'not json',  # unreadable
            json.dumps({'tip': tip, 'at': time.time() + 10**6}),  # dated in the future
            json.dumps({'tip': 'another-tip', 'at': old}),  # a tip that changed since: the watch starts over
        ):
            halts.WATCH.clear()
            if said is None:
                if os.path.exists(self.silence_file()):
                    os.remove(self.silence_file())
            else:
                with open(self.silence_file(), 'w') as f:
                    f.write(said)
            self.assertIn('Another runner', halts.claim(self.cfg, self.a), said)
            with open(self.silence_file()) as f:
                self.assertEqual(json.load(f)['tip'], tip)  # rewritten for this tip, from now
                f.seek(0)
                self.assertLess(time.time() - json.load(f)['at'], 5)

    def test_a_git_folder_that_cannot_be_written_is_said_once(self):
        os.makedirs(self.silence_file())  # a directory where the file goes: it cannot be written
        self.assertEqual(halts.claim(self.cfg, self.b), '')
        with mock.patch('sys.stderr') as err:
            halts.claim(self.cfg, self.a)
            halts.claim(self.cfg, self.a)
        said = ''.join(c.args[0] for c in err.write.call_args_list)
        self.assertEqual(said.count('git directory cannot be written'), 1)
        self.assertIn('use `factory takeover`', said)

    def test_the_claim_carries_no_file_no_name_and_nothing_but_an_id_and_a_time(self):
        (self.a / 'private.txt').write_text('a secret that only a local commit holds')
        sh('git', '-C', str(self.a), 'add', 'private.txt')
        sh('git', '-C', str(self.a), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'private')
        blob = sh('git', '-C', str(self.a), 'rev-parse', 'HEAD:private.txt')
        self.assertEqual(halts.claim(self.cfg, self.a), '')
        self.assertEqual(sh('git', '-C', self.origin, 'ls-tree', halts.CLAIM), '')  # the tree is empty
        self.assertNotEqual(subprocess.run(['git', '-C', self.origin, 'cat-file', '-e', blob]).returncode, 0)
        said = sh('git', '-C', self.origin, 'log', '-1', '--format=%B', halts.CLAIM)
        self.assertEqual(sorted(json.loads(said)), ['at', 'gen', 'id'])  # and the times it changed hands
        who = sh('git', '-C', self.origin, 'log', '-1', '--format=%an %ae %cn %ce', halts.CLAIM)
        self.assertNotIn(socket.gethostname().split('.')[0], said + who)

    def test_the_claim_is_read_where_it_is_pushed_not_where_the_checkouts_origin_says(self):
        other = Path(str(self.a) + '-elsewhere.git')
        sh('git', 'clone', '-q', '--bare', self.origin, str(other))
        self.assertEqual(halts.claim(self.cfg, self.a), '')  # written at the address the push goes to
        sh('git', '-C', str(self.a), 'push', '-q', str(other), halts.CLAIMED[str(self.a)] + ':' + halts.CLAIM)
        sh('git', '-C', self.origin, 'update-ref', '-d', halts.CLAIM)  # the checkout's own origin now holds none
        with mock.patch.object(halts, 'origin_address', lambda root, cfg: (self.origin, str(other), False)):
            self.assertTrue(halts.seen(self.a, self.cfg)[0])  # read at the address given, not at the origin
        self.assertEqual(halts.seen(self.a, self.cfg)[0], '')

    def test_where_the_ref_is_refused_no_runner_runs_and_no_page_mark_stands_in(self):
        sh('git', '-C', str(self.a), 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        sh('git', '-C', str(self.b), 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        for root in (self.a, self.b, self.a):  # neither computer runs, each time it asks
            self.assertEqual(halts.hold(self.gh, self.cfg, root), claimwords.NO_CLAIM)
        self.assertIn('I could not claim this project on GitHub, so I do not run', claimwords.NO_CLAIM)
        self.assertFalse(halts.runner_mark(self.gh, self.cfg, self.a)[1].get('id'))  # no mark was written instead

    def test_the_new_holder_names_a_new_generation_and_a_renewal_keeps_it(self):
        self.assertEqual(halts.claim(self.cfg, self.a), '')
        first = json.loads(halts.seen(self.a, self.cfg)[1] and json.dumps(halts.seen(self.a, self.cfg)[1]))['gen']
        self.assertEqual(halts.claim(self.cfg, self.a), '')  # a renewal of its own
        self.assertEqual(halts.seen(self.a, self.cfg)[1]['gen'], first)
        halts.take_over(self.gh, self.cfg, self.a)
        self.assertEqual(halts.claim(self.cfg, self.b), '')  # the other computer is the new holder
        self.assertEqual(halts.seen(self.b, self.cfg)[1]['gen'], first + 1)

    def test_the_first_claim_of_a_project_is_generation_one(self):
        self.assertEqual(halts.claim(self.cfg, self.a), '')
        self.assertEqual(halts.seen(self.a, self.cfg)[1]['gen'], 1)

    def test_a_copy_of_the_folder_is_not_the_same_runner(self):
        (self.a / '.factory' / 'runner-id').unlink()
        mine = haltside.clone_id(self.a)
        self.assertEqual(haltside.clone_id(self.a), mine)  # the folder itself keeps its id
        copy = Path(str(self.a) + '-copy')
        shutil.copytree(self.a, copy)  # a restore, a synced folder or a snapshot: the same file, another place
        self.assertNotEqual(haltside.clone_id(copy), mine)
        self.assertEqual(haltside.clone_id(self.a), mine)

    def test_a_computer_that_is_renamed_keeps_its_runner(self):
        (self.a / '.factory' / 'runner-id').unlink()
        mine = haltside.clone_id(self.a)
        with mock.patch.object(haltside, 'computer', lambda: 'a-new-name'):  # a rename, or a container with a new name
            self.assertEqual(haltside.clone_id(self.a), mine)

    def test_the_device_of_the_git_folder_is_no_part_of_the_place(self):  # a container's overlay changes it each start
        (self.a / '.factory' / 'runner-id').unlink()
        mine = haltside.clone_id(self.a)
        real = os.stat

        def moved(path, *a, **k):
            st = real(path, *a, **k)
            return os.stat_result((*tuple(st)[:2], st.st_dev + 7, *tuple(st)[3:]))

        with mock.patch('os.stat', moved):
            self.assertEqual(haltside.clone_id(self.a), mine)

    def test_an_id_path_that_is_a_folder_is_refused_in_plain_words(self):
        (self.a / '.factory' / 'runner-id').unlink()
        (self.a / '.factory' / 'runner-id').mkdir()
        with self.assertRaises(FactoryError) as why:
            haltside.clone_id(self.a)
        self.assertIn('is a folder, not the file', str(why.exception))

    def test_a_folder_that_moved_has_a_new_id_and_the_stop_for_its_old_claim_says_so(self):
        (self.a / '.factory' / 'runner-id').unlink()
        old = haltside.clone_id(self.a)
        self.assertEqual(halts.claim(self.cfg, self.a), '')  # the folder holds the project under its first id
        moved = Path(str(self.a) + '-moved')
        self.a.rename(moved)
        new = haltside.clone_id(moved)
        self.assertNotEqual(new, old)
        self.assertEqual(haltside.earlier_ids(moved), [old])
        halts.CLAIMED.clear()
        halts.GEN.clear()
        said = halts.claim(self.cfg, moved)
        self.assertIn("This folder's own earlier runner", said)
        self.assertIn('factory takeover', said)

    def test_an_id_of_an_earlier_kit_is_replaced_once_and_kept_as_an_earlier_id(self):
        p = self.a / '.factory' / 'runner-id'
        p.write_text('old-form-id')  # no place on it: it may have been copied before this kit
        new = haltside.clone_id(self.a)
        self.assertNotEqual(new, 'old-form-id')
        self.assertEqual(haltside.earlier_ids(self.a), ['old-form-id'])
        self.assertEqual(haltside.clone_id(self.a), new)  # once, not at each read

    def test_two_first_reads_of_one_folder_end_with_one_id(self):
        from concurrent.futures import ThreadPoolExecutor

        (self.a / '.factory' / 'runner-id').unlink()
        with ThreadPoolExecutor(8) as pool:
            got = set(pool.map(lambda _: haltside.clone_id(self.a), range(16)))
        self.assertEqual(len(got), 1)
        self.assertEqual(haltside.clone_id(self.a), got.pop())

    def test_the_writes_after_a_pass_are_fenced_too(self):
        from sfk import runner

        seen = []
        with (
            mock.patch.object(runner, 'tick', lambda *a, **k: []),
            mock.patch.object(runner, 'after_pass', lambda gh, *a, **k: seen.append(gh)),
        ):
            runner.loop(self.gh, self.cfg, self.a, once=True, out=lambda *a: None)
        self.assertTrue(seen and isinstance(seen[0], halts.Fenced), seen)

    def test_a_runner_that_slept_through_a_takeover_writes_nothing(self):
        gh = halts.fenced(self.gh, self.cfg, self.a)
        self.assertEqual(halts.hold(gh, self.cfg, self.a), '')
        gh.comment(90, 'before the takeover')  # it holds the project: this is written
        halts.take_over(self.gh, self.cfg, self.b)  # the owner, at the other computer, takes the project from it
        self.assertEqual(halts.claim(self.cfg, self.b), '')  # and another computer holds it
        halts.CHECKED[str(self.a)] = 0  # the old runner wakes: the clock has moved on
        before = [c['body'] for c in self.gh.comments(90)]
        with self.assertRaises(FactoryError) as why:
            gh.comment(90, 'after the takeover')
        self.assertEqual(str(why.exception), claimwords.GONE)
        with self.assertRaises(FactoryError):
            gh.add_labels(90, ['x'])  # and every other write is refused too, with no further read
        self.assertEqual([c['body'] for c in self.gh.comments(90)], before)

    def test_the_merge_job_has_its_own_claim_and_two_computers_do_not_land_at_once(self):
        self.assertEqual(halts.hold_lander(self.cfg, self.a), '')
        self.assertIn('Another runner', halts.hold_lander(self.cfg, self.b))
        sh('git', '-C', str(self.a), 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        halts.CLAIMED.clear()
        self.assertEqual(halts.hold_lander(self.cfg, self.a), claimwords.NO_CLAIM)  # no claim: it does not land

    def test_a_merge_job_that_cannot_claim_the_project_lands_nothing(self):
        from sfk import mergejob

        sh('git', '-C', str(self.a), 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        said = []
        got = mergejob.machine_once(self.gh, self.cfg, self.a, out=said.append)
        self.assertEqual(got, [claimwords.NO_CLAIM])
        self.assertEqual(self.gh.merges, [])


if __name__ == '__main__':
    unittest.main()
