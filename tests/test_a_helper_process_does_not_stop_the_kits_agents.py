"""A helper process the kit forks (the code map's pool of readers) inherits the handler that stops the kit's agents on
an interrupt or a terminate signal. When the pool ends its helpers with that signal, a helper must simply end: it must
not print a traceback to the owner, and it must not stop the agents of the process that forked it."""

import subprocess
import sys
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
CHILD = """
import multiprocessing, sys
sys.path.insert(0, %r)
from sfk import adapters

def square(x):
    return x * x

if __name__ == '__main__':
    with adapters.guard():
        for _ in range(5):
            with multiprocessing.get_context('fork').Pool(3, adapters.plain_signals) as pool:  # as the kit's pools are
                assert pool.map(square, range(30)) == [x * x for x in range(30)]
    print('done')
""" % str(SCRIPTS)


@unittest.skipUnless(hasattr(__import__('os'), 'fork'), 'needs fork')
class AHelperEndsQuietly(unittest.TestCase):
    def test_a_pool_of_helpers_under_the_guard_ends_with_no_traceback(self):
        r = subprocess.run([sys.executable, '-c', CHILD], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertIn('done', r.stdout)
        self.assertNotIn('Traceback', r.stderr, r.stderr[-2000:])
        self.assertNotIn('stopped', r.stderr, r.stderr[-2000:])  # no helper claimed to stop the kit's agents


def _signals(job):
    """A stand-in for the code map's reader: it says how this helper would end on a terminate signal."""
    import signal

    return [('state', signal.getsignal(signal.SIGTERM) == signal.SIG_DFL)]


def _forked_handlers(in_thread=False):
    """The handlers a child forked under the guard holds at its first line, before any initializer of its own runs."""
    import os
    import signal
    import threading

    got = []

    def fork():
        r, w = os.pipe()
        pid = os.fork()
        if pid == 0:  # the child: report and end at once, running nothing else
            os.close(r)
            held = signal.pthread_sigmask(signal.SIG_BLOCK, [])
            plain = [signal.getsignal(n) == signal.SIG_DFL and n not in held for n in (signal.SIGINT, signal.SIGTERM)]
            os.write(w, repr(plain).encode())
            os._exit(0)
        os.close(w)
        got.append(os.read(r, 100).decode())
        os.close(r)
        os.waitpid(pid, 0)

    if in_thread:  # a pool forks its helpers from a thread of its own
        t = threading.Thread(target=fork)
        t.start()
        t.join()
    else:
        fork()
    return got[0]


@unittest.skipUnless(hasattr(__import__('os'), 'fork'), 'needs fork')
class AForkedHelperEndsByDefaultFromItsFirstLine(unittest.TestCase):
    """A helper blocked before its pool's initializer ran still held the kit's stop handler, which runs only between
    lines of Python: a terminate signal then did not end it, and the pool's own ending waited on it for ever."""

    def test_a_child_forked_under_the_guard_holds_the_default_ending_at_once(self):
        import signal

        from sfk import adapters

        with adapters.guard() as g:
            self.assertEqual(_forked_handlers(), '[True, True]')
            self.assertEqual(_forked_handlers(in_thread=True), '[True, True]')
            self.assertEqual(signal.getsignal(signal.SIGTERM), g._handle)  # the kit itself still stops its agents
            self.assertNotIn(signal.SIGTERM, signal.pthread_sigmask(signal.SIG_BLOCK, []))  # nothing left held here

    def test_a_terminate_sent_while_the_fork_holds_it_ends_the_child_and_is_not_lost(self):
        code = (
            'import os, signal, sys; sys.path.insert(0, %r); from sfk import adapters\n'
            'with adapters.guard():\n'
            '    adapters._hold_before_fork()\n'  # what a fork does first, while the kit's handler is set
            '    os.kill(os.getpid(), signal.SIGTERM)\n'  # the pool's terminate, sent before the child is plain
            '    adapters._plain_in_child()\n'  # what the new child does at once
            '    print("lost")\n'
        ) % str(SCRIPTS)
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout), (-15, ''), r.stderr[-2000:])  # ended by the signal, by default


@unittest.skipUnless(hasattr(__import__('os'), 'fork'), 'needs fork')
class TheKitsPoolsStartPlain(unittest.TestCase):
    def test_the_code_maps_readers_end_by_default_even_under_the_guard(self):
        from unittest import mock

        from codemap import builder

        from sfk import adapters

        got = []
        cache = mock.Mock(put=lambda pairs: got.extend(pairs))
        todo = [('k%d' % i, 'b', 'python', 'code') for i in range(4)]
        with (
            mock.patch.object(builder, 'PARALLEL_FROM', 1),
            mock.patch.object(builder, 'CHUNK', 1),
            mock.patch.object(builder, '_work', _signals),
            adapters.guard(),
        ):
            builder.read_new('.', cache, todo)
        self.assertEqual(got, [('state', True)] * 4)  # each helper ends as any process would, not by the kit's handler

    def test_the_looks_readers_are_started_the_same_way(self):
        from unittest import mock

        from chatstart import lookscan

        from sfk import adapters

        made = []
        real = lookscan.ProcessPoolExecutor
        names = ['f%d.txt' % i for i in range(30)]
        with mock.patch.object(lookscan, 'ProcessPoolExecutor', lambda *a, **k: made.append(k) or real(*a, **k)):
            with mock.patch.object(lookscan, 'run', lambda *a, **k: mock.Mock(returncode=0, stdout='\0'.join(names))):
                try:
                    lookscan._look('.', say=lambda line: None, jobs=2, chunk=2)
                except Exception:  # the stand-in names are not files: only how the pool was made is asked here
                    pass
        self.assertTrue(made, 'the look did not start its readers')
        self.assertIs(made[0].get('initializer'), adapters.plain_signals)


if __name__ == '__main__':
    unittest.main()
