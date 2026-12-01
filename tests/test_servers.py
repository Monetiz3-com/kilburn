"""Servers by name. A recipe on main is started, checked, used and stopped by the kit, in every case, also when
the run is interrupted; a server that does not start says so in plain words; nothing is left running."""

import json
import os
import signal
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from helpers import repo_with_origin
from repo_helpers import git_
from sfk import adapters, servers
from sfk.common import FactoryError

CFG = {'main': 'main'}


def gone(pid, seconds=60):
    """True once the process has ended: waits on that state, up to a ceiling a slow machine will not reach."""
    end = time.monotonic() + seconds
    while alive(pid) and time.monotonic() < end:
        time.sleep(0.05)
    return not alive(pid)


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class Recipes(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.out = Path(tempfile.mkdtemp())

    def publish(self, **recipes):
        for name, r in recipes.items():
            f = self.root / '.factory' / 'packs' / 'team' / 'servers' / ('%s.json' % name)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(r))
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', 'servers')
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')
        return git_(self.root, 'rev-parse', 'origin/main')

    def server(self, name, **over):
        """A real server: it records its pid, says it is up by a flag file, and a stop command writes to the log."""
        o = self.out
        r = {
            'start': 'echo $$ > %s/%s.pid; echo start-%s >> %s/log; touch %s/%s.up; exec sleep 300'
            % (o, name, name, o, o, name),
            'ready': 'test -f %s/%s.up' % (o, name),
            'stop': 'echo stop-%s >> %s/log' % (name, o),
            'limit_seconds': 20,
        }
        return dict(r, **over)

    def log(self):
        return (self.out / 'log').read_text().split()

    def pid(self, name):
        return int((self.out / ('%s.pid' % name)).read_text())

    def test_servers_start_in_the_order_they_need_and_stop_in_reverse_and_nothing_is_left(self):
        sha = self.publish(db=self.server('db'), api=self.server('api', needs=['db']))
        with servers.up(self.root, CFG, sha, ['api']):
            self.assertEqual(self.log(), ['start-db', 'start-api'])
            pids = [self.pid('db'), self.pid('api')]
            self.assertTrue(all(alive(p) for p in pids))
        self.assertEqual(self.log(), ['start-db', 'start-api', 'stop-api', 'stop-db'])
        self.assertTrue(all(gone(p) for p in pids), 'a server was still running 60 seconds after its block ended')
        self.assertFalse(adapters.ON_STOP)

    def test_a_server_that_fails_to_start_is_named_with_its_exit_and_what_started_is_stopped(self):
        sha = self.publish(
            db=self.server('db'),
            api=self.server('api', needs=['db'], start='echo no port 8080 >&2; exit 3', ready='false'),
        )
        with self.assertRaises(servers.NotStarted) as why:
            with servers.up(self.root, CFG, sha, ['api']):
                self.fail('the block must not run')
        self.assertEqual((why.exception.name, why.exception.code), ('api', 3))
        self.assertIn('no port 8080', str(why.exception))
        self.assertEqual(self.log(), ['start-db', 'stop-api', 'stop-db'])  # the failed one is ended too
        self.assertTrue(gone(self.pid('db')), 'the server was still running 60 seconds after it failed to start')

    def test_a_server_that_is_never_ready_is_ended_after_its_limit(self):
        sha = self.publish(slow=self.server('slow', ready='false', limit_seconds=2))
        began = time.monotonic()
        with self.assertRaises(servers.NotStarted) as why:
            with servers.up(self.root, CFG, sha, ['slow']):
                pass
        self.assertEqual(why.exception.code, 124)
        self.assertLess(
            time.monotonic() - began, 60, 'a limit of 2 seconds ended after a minute'
        )  # wide: 2 s limit, seconds taken
        self.assertTrue(gone(self.pid('slow')), 'the server was still running 60 seconds after its limit')

    def test_output_that_holds_a_token_is_withheld_whole_from_the_card(self):
        token = 'ghp_' + 'a1B2c3D4e5' * 3 + 'a1B2c3'
        sha = self.publish(db=self.server('db', start='echo %s >&2; exit 3' % token, ready='false'))
        with self.assertRaises(servers.NotStarted) as why:
            with servers.up(self.root, CFG, sha, ['db']):
                pass
        self.assertNotIn(token, str(why.exception))
        self.assertIn('[withheld]', str(why.exception))

    def test_a_terminal_escape_or_a_direction_mark_in_server_output_never_reaches_the_card(self):
        said = r'printf "\\033[31mred\\342\\200\\256rtl" >&2; exit 3'
        sha = self.publish(db=self.server('db', start=said, ready='false'))
        with self.assertRaises(servers.NotStarted) as why:
            with servers.up(self.root, CFG, sha, ['db']):
                pass
        text = str(why.exception)
        self.assertIn('red', text)
        self.assertEqual([c for c in text if not (c == ' ' or ' ' <= c <= '~')], [])  # printable ASCII only

    def test_a_server_gets_no_token_of_the_runner(self):
        env = self.out / 'env'
        sha = self.publish(db=self.server('db', start='env > %s; touch %s/db.up; exec sleep 300' % (env, self.out)))
        with mock.patch.dict(os.environ, {'GH_TOKEN': 'x-secret-value', 'GITHUB_TOKEN': 'x-other-value'}):
            with servers.up(self.root, CFG, sha, ['db']):
                pass
        self.assertNotIn('x-secret-value', env.read_text())
        self.assertNotIn('x-other-value', env.read_text())

    def test_a_secret_name_the_runner_knows_is_not_given_to_a_server_by_its_recipe(self):
        env = self.out / 'env'
        cfg = dict(CFG, services=[{'name': 'pay', 'secret': 'PAY_SECRET'}], tokens={'builder': 'MY_ROLE_TOKEN'})
        start = 'env > %s; touch %s/db.up; exec sleep 300' % (env, self.out)
        names = {'PAY_SECRET': 'a', 'MY_ROLE_TOKEN': 'b', 'ANTHROPIC_API_KEY': 'c', 'PORT': '5432'}
        sha = self.publish(db=self.server('db', start=start, env=names))
        with servers.up(self.root, cfg, sha, ['db']):
            pass
        got = env.read_text()
        self.assertIn('PORT=5432', got)  # an ordinary variable of the recipe still arrives
        for name in ('PAY_SECRET', 'MY_ROLE_TOKEN', 'ANTHROPIC_API_KEY'):
            self.assertNotIn(name, got)

    def test_a_pack_with_too_many_or_too_big_server_files_is_read_only_to_its_limits(self):
        sha = self.publish(**{'s%02d' % i: self.server('s%02d' % i) for i in range(servers.MAX_FILES + 5)})
        found, _ = servers.parse(servers.files(self.root, CFG))
        self.assertEqual(len(found), servers.MAX_FILES)
        big = self.root / '.factory' / 'packs' / 'team' / 'servers' / 'big.json'
        big.write_text(json.dumps(dict(self.server('big'), env={'A': 'x' * servers.MAX_BYTES})))
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', 'big')
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertNotIn('big', servers.parse(servers.files(self.root, CFG))[0])
        self.assertTrue(sha)

    def test_a_garbled_recipe_of_a_named_server_is_said_in_words_and_an_unrelated_one_is_not_in_the_way(self):
        sha = self.publish(ok=self.server('ok'), broken={'start': 'true'})
        with self.assertRaises(FactoryError) as why:
            with servers.up(self.root, CFG, sha, ['broken']):
                self.fail('the block must not run')
        self.assertNotIsInstance(why.exception, servers.NotStarted)
        self.assertIn('server broken: it needs a ready command', str(why.exception))
        with servers.up(self.root, CFG, sha, ['ok']):  # the broken one is not named: it is not this run's business
            self.assertTrue((self.out / 'ok.up').exists())

    def test_an_interrupt_stops_every_server_by_its_stop_command_and_its_group(self):
        sha = self.publish(db=self.server('db'))
        out = []
        with adapters.guard(out.append):
            with self.assertRaises(SystemExit):
                with servers.up(self.root, CFG, sha, ['db']):
                    pid = self.pid('db')
                    os.kill(os.getpid(), signal.SIGTERM)
                    time.sleep(60)  # the signal ends this wait; the ceiling is for a slow machine
        self.assertEqual(self.log().count('stop-db'), 1)  # once, though the interrupt and the block's end both ended it
        self.assertTrue(gone(pid), 'the server was still running 60 seconds after the interrupt')
        self.assertFalse(adapters.ON_STOP)

    def test_an_interrupt_stops_the_servers_a_worker_thread_holds_while_it_still_waits_inside_them(self):
        """The runner's cards run in worker threads: the interrupt reaches the main thread, which cannot unwind them."""
        sha = self.publish(db=self.server('db'))
        up, out = threading.Event(), []

        def worker():
            with servers.up(self.root, CFG, sha, ['db']):
                up.set()
                time.sleep(60)

        t = threading.Thread(target=worker, daemon=True)
        with adapters.guard(out.append):
            t.start()
            self.assertTrue(up.wait(20))
            pid = self.pid('db')
            with self.assertRaises(SystemExit):
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(60)  # the signal ends this wait; the ceiling is for a slow machine
        self.assertTrue(t.is_alive())  # the worker is still inside its block
        self.assertEqual(self.log().count('stop-db'), 1)  # and the server was stopped by the interrupt
        self.assertTrue(gone(pid), 'the server was still running 60 seconds after the interrupt')

    def test_the_start_command_runs_from_main_not_from_the_change(self):
        sha = self.publish(db=self.server('db', start='sh start.sh', ready='test -f %s/up' % self.out))
        (self.root / 'start.sh').write_text(
            'echo main >> %s/log; touch %s/up; exec sleep 300\n' % (self.out, self.out)
        )  # ready only after the log
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', 'script on main')
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')
        sha = git_(self.root, 'rev-parse', 'origin/main')
        (self.root / 'start.sh').write_text('echo the-change >> %s/log\n' % self.out)  # the working tree, not main
        with servers.up(self.root, CFG, sha, ['db']):
            self.assertEqual(self.log(), ['main'])

    def test_prove_says_in_plain_words_which_server_did_not_start(self):
        sha = self.publish(
            ok=self.server('ok'),
            bad=self.server('bad', start='exit 2', ready='false', stop='echo stop-bad >> %s/log' % self.out),
        )
        self.assertEqual(servers.prove(self.root, CFG, sha, ['ok']), [])
        said = servers.prove(self.root, CFG, sha, ['bad'])
        self.assertEqual(len(said), 1)
        self.assertIn('The server bad did not start (exit 2)', said[0])
        self.assertIn('in .factory/packs/team/servers/bad.json, a change of its own for the owner', said[0])
        self.assertNotIn('set-up', said[0])  # on a card, an owner is not sent back to set-up
        self.assertIn('no server is named nothing', servers.prove(self.root, CFG, sha, ['nothing'])[0])


class Checks(unittest.TestCase):
    def check(self, **recipes):
        return servers.check_servers(
            {
                '.factory/packs/t/servers/%s.json' % n: r if isinstance(r, str) else json.dumps(r)
                for n, r in recipes.items()
            }
        )

    def test_a_sound_recipe_has_no_problem(self):
        self.assertEqual(
            self.check(db={'start': 'x', 'ready': 'y', 'stop': 'z', 'limit_seconds': 30, 'for': 'the tests'}), []
        )

    def test_each_fault_is_said_in_words(self):
        said = '\n'.join(
            self.check(
                a={'start': 'x'},
                b={'start': 'x', 'ready': 'y', 'color': 1},
                c={'start': 'x', 'ready': 'y', 'needs': ['nope']},
                d={'start': 'x', 'ready': 'y', 'env': {'TOKEN': 'ghp_' + 'A' * 36}},
                e='not json',
                f={'start': 'x', 'ready': 'y', 'limit_seconds': 0},
            )
        )
        for part in (
            'server a: it needs a ready command',
            "'color' is not a key a server knows",
            'server c needs nope, which no pack names',
            'server d: an env value looks like a secret',
            'server e: the file is not JSON',
            'server f: limit_seconds',
        ):
            self.assertIn(part, said)

    def test_a_circle_of_needs_is_refused(self):
        said = self.check(
            a={'start': 'x', 'ready': 'y', 'needs': ['b']}, b={'start': 'x', 'ready': 'y', 'needs': ['a']}
        )
        self.assertTrue(any('in a circle' in s for s in said), said)


if __name__ == '__main__':
    unittest.main()
