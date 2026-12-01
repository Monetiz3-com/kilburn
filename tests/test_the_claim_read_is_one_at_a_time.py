"""Four cards of one runner ask for the project's claim together: the local ref the claim is read into is shared, so a
read that is deleted and fetched again by another thread between the fetch and the look gave 'no claim' and the card
was told GitHub would not take it. Real git, a real origin, the interleaving made on purpose."""

import copy
import os
import subprocess
import sys
import threading
import unittest
from unittest import mock

from fake import CFG
from helpers import repo_with_origin
from sfk import halts


class TheClaimIsReadOneAtATime(unittest.TestCase):
    def setUp(self):
        _tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.assertEqual(halts.claim(self.cfg, self.root), '')  # the claim is on origin now

    def test_a_read_by_one_thread_is_not_undone_by_the_read_of_another(self):
        real, first = halts.git, threading.Event()
        other_deleted, got = threading.Event(), {}

        def interleaved(root, *a, **k):
            name = threading.current_thread().name
            if a[:2] == ('update-ref', '-d') and name == 'other':
                other_deleted.set()
            if a[:1] == ('rev-parse',) and '--verify' in a and name == 'first':
                first.set()  # the first thread has fetched: now the other one starts its read, if it may
                other_deleted.wait(0.5)
            return real(root, *a, **k)

        def read(name):
            if name == 'other':
                first.wait(5)
            got[name] = halts.seen(self.root, self.cfg)[0]

        with mock.patch.object(halts, 'git', interleaved):
            threads = [threading.Thread(target=read, args=(n,), name=n) for n in ('first', 'other')]
            [t.start() for t in threads]
            [t.join(30) for t in threads]
        self.assertTrue(got['first'] and got['other'], got)  # each saw the claim, none saw 'no claim'

    def test_two_processes_on_one_clone_never_read_no_claim_while_it_exists(self):
        """A runner's loop and a doctor or status pass, or two runner starts, read the claim together."""
        code = (
            'import sys, copy\n'
            'sys.path[:0] = sys.argv[1:3]\n'
            'from fake import CFG\n'
            'from sfk import halts\n'
            'print(sum(1 for _ in range(60) if not halts.seen(sys.argv[3], copy.deepcopy(CFG))[0]))\n'
        )
        here = os.path.dirname(os.path.abspath(__file__))
        argv = [sys.executable, '-c', code, here, os.path.join(os.path.dirname(here), 'scripts'), str(self.root)]
        procs = [subprocess.Popen(argv, stdout=subprocess.PIPE, text=True) for _ in range(2)]
        missed = [int(p.communicate(timeout=300)[0]) for p in procs]
        self.assertEqual(missed, [0, 0])  # the claim was there each time

    def test_a_read_leaves_no_ref_of_its_own_behind(self):
        halts.seen(self.root, self.cfg)
        left = subprocess.run(
            ['git', '-C', str(self.root), 'for-each-ref', 'refs/factory/'], capture_output=True, text=True
        ).stdout
        self.assertNotIn('seen', left)

    def test_a_ref_left_by_a_read_that_was_killed_is_swept_and_a_live_one_is_not(self):
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()  # a process number that no longer runs
        head = subprocess.run(
            ['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        dead, live = 'refs/factory/seen-%d-1-1' % gone.pid, 'refs/factory/seen-%d-1-1' % os.getpid()
        for name in (dead, live):
            subprocess.run(['git', '-C', str(self.root), 'update-ref', name, head], check=True)
        halts.seen(self.root, self.cfg)
        left = subprocess.run(
            ['git', '-C', str(self.root), 'for-each-ref', '--format=%(refname)', 'refs/factory/'],
            capture_output=True,
            text=True,
        ).stdout.split()
        self.assertNotIn(dead, left)
        self.assertIn(live, left)  # a read that is still running keeps its own


if __name__ == '__main__':
    unittest.main()
