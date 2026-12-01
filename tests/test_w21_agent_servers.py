"""The servers an agent run needs (`agent_servers`) are started by the kit before the run and ended after it:
on the machine in practice mode (the runner's tick), inside the agent's own container in real mode (the container's
entry script). An agent never starts one itself."""

import copy
import json
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import test_runner as tr
from test_sandbox import ENV, FAKE_RT

from fake import CFG
from helpers import fake_bin, needs_sockets, repo_with_origin
from repo_helpers import git_, server
from sfk import relay, sandbox, servers


def publish(root, **recipes):
    for name, r in recipes.items():
        f = root / '.factory' / 'packs' / 'team' / 'servers' / ('%s.json' % name)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(r))
    git_(root, 'add', '-A')
    git_(root, 'commit', '-q', '-m', 'servers')
    git_(root, 'push', '-q', 'origin', 'main')
    git_(root, 'fetch', '-q', 'origin')


class OnTheMachine(unittest.TestCase):
    setUp = tr.RunnerTest.setUp  # the same fake GitHub, config and worktree stand-ins, without its tests
    ticks = tr.RunnerTest.ticks
    person_merges_specs = tr.RunnerTest.person_merges_specs

    def serve(self, **over):
        tmp, self.root = repo_with_origin()
        self.flag = tmp / 'up'
        publish(
            self.root,
            db=dict(
                server('touch %s; exec sleep 300' % self.flag, 'rm -f %s' % self.flag, ready='test -f %s' % self.flag),
                **over,
            ),
        )
        self.cfg.update(agent_servers=['db'])
        self.gh.add_issue(1, tr.CARD)

    def test_the_roles_that_run_tests_have_the_server_up_during_the_run_and_it_is_gone_after(self):
        self.serve()
        seen, w = [], tr.World(self.gh)
        launch = w.launch

        def recording(c, role, text, cwd, log_dir):
            seen.append((role, self.flag.exists()))
            return launch(c, role, text, cwd, log_dir)

        w.launch = recording
        self.ticks(w)
        self.assertTrue(seen)
        for role, up in seen:
            self.assertEqual(up, role in servers.AGENT_ROLES, role)  # a reviewer reads; it is given none
        self.assertIn(('builder', True), seen)
        self.assertFalse(self.flag.exists())  # stopped after every run

    def test_a_server_that_does_not_start_means_no_agent_is_launched_and_the_card_waits_for_a_person(self):
        self.serve(start='echo no port >&2; exit 3', ready='false')
        w = tr.World(self.gh)
        self.ticks(w, 3)
        self.assertEqual(w.ran, [])  # the run never started: it is no attempt of the card's
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('did not start', said)
        self.assertIn('no port', said)
        self.assertNotIn('Factory attempt', said)  # no attempt was posted for a run that never began
        self.assertIn('"spec_fails": 0', said)
        self.assertIn('"fails": 0', said)

    def test_a_container_whose_server_did_not_start_is_a_named_wait_and_no_attempt(self):
        self.gh.add_issue(1, tr.CARD)
        tmp = Path(tempfile.mkdtemp())
        log = tmp / 'run.log'
        log.write_text(
            '$ docker run\nexit 125\n--- prompt\nBuild.\n--- stdout\n\n--- stderr\n'
            'factory: server db did not start\nno port\n'
        )
        w = tr.World(self.gh)
        w.launch = lambda c, role, text, cwd, log_dir: (w.ran.append(role) or False, str(log))
        self.ticks(w, 2)
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('a server did not start', said)
        self.assertIn('"fails": 0', said)
        self.assertIn('"spec_fails": 0', said)
        self.assertNotIn('Factory count', said)  # no failure counted
        # an agent's own words are never taken for it: the same text in stdout only is an ordinary failure
        log.write_text(
            '$ docker run\nexit 125\n--- prompt\nBuild.\n--- stdout\nfactory: server db did not start\n--- stderr\n'
        )
        self.assertFalse(servers.entry_failed(str(log), 'something else'))
        self.assertFalse(servers.entry_failed(str(log), ''))


class InTheContainer(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.log = str(self.tmp / 'rt')
        bin_ = fake_bin(self.tmp, 'docker', FAKE_RT.replace('{log}', self.log))
        p = mock.patch.dict(os.environ, dict(ENV, PATH=bin_ + os.pathsep + os.environ['PATH']))
        p.start()
        self.addCleanup(p.stop)
        publish(self.root, db=server('touch /tmp/up; exec sleep 300', ready='test -f /tmp/up', limit=7))

    def launch(self, role='builder', **cfg_over):
        cfg = copy.deepcopy(CFG)
        cfg['sandbox'] = {'runtime': 'docker', 'image': 'factory-agent:test'}
        cfg.update(cfg_over)
        rl = relay.Relay(cfg, self.root, remote=str(self.tmp / 'origin.git'))
        go = relay.launcher(cfg, self.root, relay=rl, wrap=sandbox.wrapper(cfg, self.root))
        go(cfg, role, 'Build it.', self.root, self.root / '.factory' / 'runs' / '4')
        return Path('%s.run' % self.log).read_text().splitlines()

    @needs_sockets
    def test_the_container_starts_its_servers_before_the_agent_and_a_reviewer_gets_none(self):
        a = self.launch(agent_servers=['db'])
        i = a.index('factory-agent:test')
        self.assertEqual(a[i + 1 : i + 3], ['sh', '-c'])
        end = a.index('exec "$@"')  # the log has one line per line of the script
        script = '\n'.join(a[i + 3 : end + 1])
        self.assertIn('touch /tmp/up; exec sleep 300', script)
        self.assertIn('test -f /tmp/up', script)
        self.assertIn('-gt 7', script)
        self.assertEqual(a[end + 1 : end + 6], ['sh', 'python3', '-I', '/opt/factory/relay_client.py', 'run'])
        none = self.launch(role='reviewer', agent_servers=['db'])
        self.assertEqual(none[none.index('factory-agent:test') + 1], 'python3')  # no entry script at all

    def test_the_log_folder_is_made_under_tmpdir_even_where_a_bare_mktemp_ignores_it(self):
        """A Mac's `mktemp -d` with no template makes its folder under the user's own temporary folder and reads
        TMPDIR not at all; the stand-in does the same, and honours a template as the real one does."""
        import shutil

        bin_ = Path(tempfile.mkdtemp())
        elsewhere, mine = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        stand_in = bin_ / 'mktemp'
        stand_in.write_text(
            '#!/bin/sh\nfor a in "$@"; do case "$a" in -*) ;; *) exec %s "$@";; esac; done\n'
            'exec %s -d "%s/XXXXXX"\n' % (shutil.which('mktemp'), shutil.which('mktemp'), elsewhere)
        )
        stand_in.chmod(0o755)
        script = servers.inside_script({'db': {'start': 'sleep 0.1', 'ready': 'true'}}, ['db'])
        env = dict(os.environ, TMPDIR=str(mine), PATH='%s:%s' % (bin_, os.environ['PATH']))
        r = subprocess.run(['sh', '-c', script, 'sh', 'true'], capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p.name for p in mine.glob('*/*.log')], ['db.log'])  # under TMPDIR, as a template says
        self.assertEqual(list(elsewhere.glob('*/*.log')), [])

    def test_the_entry_script_starts_the_server_waits_for_it_then_runs_the_agent_and_says_when_it_did_not_start(self):
        out = Path(tempfile.mkdtemp())
        pids = []
        self.addCleanup(lambda: [os.kill(p, signal.SIGKILL) for p in pids if _alive(p)])
        found = {
            'db': {
                'start': 'echo $$ > %s/db.pid; touch %s/up; exec sleep 300' % (out, out),
                'ready': 'test -f %s/up' % out,
            },
            'api': {
                'start': 'echo $$ > %s/api.pid; echo $MODE > %s/mode; exec sleep 300' % (out, out),
                'ready': 'test -s %s/mode' % out,
                'needs': ['db'],
                'env': {'MODE': 'x y'},
            },
        }
        script = servers.inside_script(found, ['api'])
        before = {n for n in os.listdir('/tmp') if n.startswith('sfk-server-') and n.endswith('.log')}
        mine = Path(tempfile.mkdtemp())
        env = dict(os.environ, TMPDIR=str(mine))
        r = subprocess.run(
            ['sh', '-c', script, 'sh', 'echo', 'agent ran'], capture_output=True, text=True, timeout=30, env=env
        )
        self.assertEqual(
            {n for n in os.listdir('/tmp') if n.startswith('sfk-server-') and n.endswith('.log')} - before, set()
        )  # no fixed log name there
        self.assertEqual(sorted(p.name for p in mine.glob('*/*.log')), ['api.log', 'db.log'])  # in its own folder
        pids += [int((out / n).read_text()) for n in ('db.pid', 'api.pid') if (out / n).exists()]
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'agent ran'), r.stderr)
        self.assertTrue((out / 'up').exists())
        self.assertEqual((out / 'mode').read_text().strip(), 'x y')  # env, quoted, reached the server
        bad = {'db': {'start': 'echo boom >&2; exit 3', 'ready': 'false', 'limit_seconds': 2}}
        began = time.monotonic()
        script = servers.inside_script(bad, ['db'])
        r = subprocess.run(
            ['sh', '-c', script, 'sh', 'echo', 'never'], capture_output=True, text=True, timeout=30, env=env
        )
        self.assertEqual(r.returncode, 125)
        self.assertEqual(len(list(mine.iterdir())), 1)  # the failed script removed its own log folder
        self.assertNotIn('never', r.stdout)
        self.assertIn('factory: server db did not start', r.stderr)
        self.assertLess(time.monotonic() - began, 60, 'a limit of 2 seconds ended after a minute')


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


if __name__ == '__main__':
    unittest.main()
