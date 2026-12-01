"""Real mode runs on the model tools' own subscription sign-ins (no API key): each agent's container holds a copy of
its own tool's sign-in and nothing else of the owner's; the API-key relay is an option that mounts no sign-in at all.
Through the real entries: the relay launcher with the sandbox wrapper (the sandbox's argument builder), the runner's
tick and doctor. No real container and no real model tool runs: the arguments and the mounts are what is asserted."""

import copy
import json
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from reporting import accessline
from test_sandbox import ENV, FAKE_RT, GH_SECRET, MODEL_SECRET

from fake import CFG
from helpers import fake_bin, needs_sockets, repo_with_origin
from sfk import agents, relay, runner, sandbox

SIGNIN_A = '{"oauth": {"accessToken": "OWN-A", "refreshToken": "REFRESH-A"}}'
SIGNIN_B = '{"tokens": {"access_token": "OWN-B", "refresh_token": "REFRESH-B"}, "last_refresh": "2026"}'

A = sandbox.tool_of(CFG, 'builder')  # the builder's model tool and the reviewer's: what each knows of its sign-in
B = sandbox.tool_of(CFG, 'reviewer')
DIR_A, DIR_B = A.signin_dir.split('/')[-1], B.signin_dir.split('/')[-1]
STATE_A = next(iter(A.signin_stub))


def cfg_real(**sb):
    cfg = copy.deepcopy(CFG)
    cfg['mode'] = 'real'
    cfg['sandbox'] = dict({'runtime': 'docker', 'image': 'factory-agent:test'}, **sb)
    return cfg


class RealOnSubscriptions(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        (self.home / DIR_A).mkdir()
        (self.home / DIR_A / A.signin_file).write_text(SIGNIN_A)
        (self.home / DIR_A / 'history.jsonl').write_text('the owner private history')
        (self.home / STATE_A).write_text('{"projects": "the owner private projects"}')
        (self.home / DIR_B).mkdir()
        (self.home / DIR_B / B.signin_file).write_text(SIGNIN_B)
        (self.home / '.config' / 'gh').mkdir(parents=True)
        (self.home / '.config' / 'gh' / 'hosts.yml').write_text('oauth_token: GH-OWN')
        (self.home / '.git-credentials').write_text('token=GH-OWN')
        self.log = str(self.tmp / 'rt')
        bin_ = fake_bin(self.tmp, 'docker', FAKE_RT.replace('{log}', self.log))
        env = dict(ENV, HOME=str(self.home), PATH=bin_ + os.pathsep + os.environ['PATH'])
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        for var in (A.signin_dir_env, B.signin_dir_env, A.signin_token_env):
            os.environ.pop(var, None)

    def args(self, verb='run'):
        return Path('%s.%s' % (self.log, verb)).read_text().splitlines()

    def launch(self, cfg, role='builder'):
        rl = relay.Relay(cfg, self.root, remote=str(self.tmp / 'origin.git'))
        go = relay.launcher(cfg, self.root, relay=rl, wrap=sandbox.wrapper(cfg, self.root))
        return go(cfg, role, 'Build it.', self.root, self.root / '.factory' / 'runs' / '4')

    def mounts(self):
        a = self.args()
        return [a[i + 1] for i in range(len(a)) if a[i] == '-v'], [a[i + 1] for i in range(len(a)) if a[i] == '-e'], a

    @needs_sockets
    def test_with_no_api_key_an_agent_starts_with_its_own_tools_sign_in_and_nothing_else(self):
        os.environ.pop('ANTHROPIC_API_KEY')  # no key at all: real mode works on the sign-in
        cfg = cfg_real()
        ok, log = self.launch(cfg)  # the builder runs on the secondary side
        self.assertTrue(ok, log.read_text())
        mounts, env, a = self.mounts()
        self.assertEqual(
            len(mounts), 7, mounts
        )  # box, socket, client, the sign-in folder, the run folder (the guard's), the kit's code (ro), the names (ro)
        folder, dest = mounts[3].rsplit(':', 1)
        self.assertEqual(dest, '/signin')
        self.assertIn('%s=/signin' % A.signin_dir_env, env)
        joined = '\n'.join(mounts + env) + ' '.join(a)
        for other in (B.signin_dir_env, DIR_B, B.signin_file, 'GH-OWN', 'hosts.yml', '.git-credentials', GH_SECRET):
            self.assertNotIn(other, joined)
        for place in (str(self.home), str(self.root / '.factory'), str(self.root / '.factory' / 'records')):
            self.assertFalse(any(m.split(':')[0] == place for m in mounts), (place, mounts))
        # the folder held exactly the one tool's file and a stand-in state file, never the owner's other files
        self.assertTrue(folder.startswith(str(self.root / '.factory' / 'signin')))
        self.assertFalse(Path(folder).exists())  # removed after the run
        # no key or relay model route: the tool talks to its own service
        self.assertNotIn('ANTHROPIC_BASE_URL', joined)
        self.assertNotIn(relay.PLACEHOLDER, joined)

    @needs_sockets
    def test_the_folder_holds_the_own_tools_file_without_its_refresh_token_and_nothing_of_the_owners(self):
        seen = {}
        real = sandbox.signin_copy

        def spy(root, name, tool, copy=True, folder=''):
            d = real(root, name, tool, copy, folder)
            seen['files'] = sorted(p.name for p in d.iterdir())
            seen['text'] = {p.name: p.read_text() for p in d.iterdir()}
            return d

        with mock.patch.object(sandbox, 'signin_copy', spy):
            self.launch(cfg_real())
        self.assertEqual(seen['files'], sorted([STATE_A, A.signin_file]))
        creds = json.loads(seen['text'][A.signin_file])
        self.assertEqual(creds['oauth']['accessToken'], 'OWN-A')  # what the tool needs to work for a while
        self.assertNotIn('REFRESH', json.dumps(seen['text']))  # it cannot renew, so it cannot spend the owner's
        self.assertNotIn('private', json.dumps(seen['text']))
        self.assertIn('REFRESH-A', (self.home / DIR_A / A.signin_file).read_text())  # the owner's own file is as it was

    @needs_sockets
    def test_the_other_family_gets_codex_and_only_codex(self):
        cfg = cfg_real()
        ok, log = self.launch(cfg, role='reviewer')  # the primary side
        self.assertFalse(ok)  # this stand-in prints no call lines: for Codex the canary cannot tell, and says so
        self.assertIn('could not tell whether the hook ran', log.read_text())
        mounts, env, a = self.mounts()
        self.assertIn('%s=/signin' % B.signin_dir_env, env)
        joined = '\n'.join(mounts + env)
        for other in (A.signin_dir_env, DIR_A, A.signin_file, 'GH-OWN'):
            self.assertNotIn(other, joined)

    @needs_sockets
    def test_the_proxy_reaches_the_runs_own_tool_hosts_and_no_other(self):
        cfg = cfg_real(network_allow=['pypi.org'])
        rl = relay.Relay(cfg, self.root)
        self.assertTrue(relay.host_allowed(cfg, 'pypi.org', 443))
        self.assertFalse(relay.host_allowed(cfg, A.signin_hosts[0], 443))  # no tool's host unless it is the run's
        tool_a = sandbox.tool_of(cfg, 'builder')
        tool_b = sandbox.tool_of(cfg, 'reviewer')
        self.assertTrue(relay.host_allowed(cfg, A.signin_hosts[0], 443, tool_a.signin_hosts))
        self.assertFalse(relay.host_allowed(cfg, B.signin_hosts[0], 443, tool_a.signin_hosts))
        self.assertTrue(relay.host_allowed(cfg, B.signin_hosts[0], 443, tool_b.signin_hosts))
        self.assertFalse(relay.host_allowed(cfg, A.signin_hosts[0], 443, tool_b.signin_hosts))
        self.assertFalse(relay.host_allowed(cfg, 'github.com', 443, tool_a.signin_hosts))
        seen = []
        real = rl.open

        def open_(card, role, wd, family=''):
            s = real(card, role, wd, family)
            seen.append(s)
            return s

        rl.open = open_
        go = relay.launcher(cfg, self.root, relay=rl, wrap=sandbox.wrapper(cfg, self.root))
        go(cfg, 'builder', 'x', self.root, self.root / '.factory' / 'runs' / '4')
        self.assertEqual(tuple(seen[0].hosts), tuple(tool_a.signin_hosts))

    @needs_sockets
    def test_a_connect_through_a_session_follows_its_hosts(self):
        cfg = cfg_real()
        rl = relay.Relay(cfg, self.root)
        with rl.open(4, 'builder', self.root) as s:
            s.hosts = (A.signin_hosts[0],)
            c = socket.socket(socket.AF_UNIX)
            c.connect(s.path)
            c.sendall(b'CONNECT github.com:443 HTTP/1.1\r\n\r\n')
            self.assertIn(b'403', c.recv(200))
            c.close()

    @needs_sockets
    def test_with_the_relay_option_and_a_key_no_sign_in_is_mounted_and_the_relay_carries_the_key(self):
        cfg = cfg_real(model_access='relay')
        ok, log = self.launch(cfg)
        self.assertTrue(ok, log.read_text())
        mounts, env, a = self.mounts()
        self.assertEqual(
            len(mounts), 6, mounts
        )  # box, socket, client, the run folder (the guard's), the kit's code (ro), the names (ro): no sign-in
        joined = '\n'.join(mounts + env) + ' '.join(a)
        for none in (DIR_A, DIR_B, A.signin_dir_env, B.signin_dir_env, MODEL_SECRET, GH_SECRET):
            self.assertNotIn(none, joined)
        self.assertIn('ANTHROPIC_API_KEY=' + relay.PLACEHOLDER, env)
        self.assertIn('FACTORY_RELAY_MODELS', joined)
        rl = relay.Relay(cfg, self.root)
        self.assertEqual(rl.environ['ANTHROPIC_API_KEY'], MODEL_SECRET)  # the relay holds the key
        self.assertNotIn(sandbox.SIGNIN_IN, [m.rsplit(':', 1)[1] for m in mounts])  # no sign-in folder at all
        self.assertFalse(Path(self.root / '.factory' / 'signin').exists())

    @needs_sockets
    def test_the_github_side_is_the_same_on_both_routes(self):
        for sb in ({}, {'model_access': 'relay'}):
            cfg = cfg_real(**sb)
            with relay.Relay(cfg, self.root).open(4, 'builder', self.root) as s:
                env = relay.agent_env(cfg, s.path)
                self.assertNotIn('GH_TOKEN', env)
                self.assertEqual((env['GIT_CONFIG_KEY_0'], env['GIT_CONFIG_VALUE_0']), ('credential.helper', ''))
                self.assertEqual(s.ident.branch, 'task/4')

    @needs_sockets
    def test_the_owners_sign_in_file_is_never_written_by_a_run(self):
        src = self.home / DIR_A / A.signin_file
        real = sandbox.signin_copy

        def spy(root, name, tool, copy=True, folder=''):
            d = real(root, name, tool, copy, folder)
            (d / tool.signin_file).write_text('{"renewed": 1}')  # what an agent or a renewing tool might leave
            return d

        with mock.patch.object(sandbox, 'signin_copy', spy):
            self.launch(cfg_real())
        self.assertEqual(src.read_text(), SIGNIN_A)

    @needs_sockets
    def test_the_long_lived_token_is_the_first_route_and_travels_by_name_to_its_own_tool_only(self):
        os.environ[A.signin_token_env] = 'LONG-LIVED-TOKEN'  # the file exists too: the token is still the first route
        seen = {}
        real = sandbox.signin_copy

        def spy(root, name, tool, copy=True, folder=''):
            d = real(root, name, tool, copy, folder)
            seen['files'] = sorted(p.name for p in d.iterdir())
            return d

        with mock.patch.object(sandbox, 'signin_copy', spy):
            ok, log = self.launch(cfg_real())
        mounts, env, a = self.mounts()
        self.assertIn(A.signin_token_env, env)  # by name: the value is not in the argument list
        self.assertNotIn('LONG-LIVED-TOKEN', ' '.join(a))
        self.assertEqual(seen['files'], [STATE_A])  # nothing of the sign-in file is copied
        self.launch(cfg_real(), role='reviewer')  # the other tool never gets it
        mounts, env, a = self.mounts()
        self.assertNotIn(A.signin_token_env, env)
        cfg = cfg_real()  # and an agent's own environment never lists it, even when named in agent_env
        cfg['agent_env'] = list(cfg['agent_env']) + [A.signin_token_env]
        self.assertNotIn(A.signin_token_env, relay.agent_env(cfg, '/s'))

    def test_a_mac_with_no_file_and_no_token_is_a_doctor_problem(self):
        (self.home / DIR_A / A.signin_file).unlink()
        problem, text = accessline.access_line(cfg_real(), {})
        self.assertTrue(problem)
        self.assertIn('no sign-in was found', text)

    @needs_sockets
    def test_no_host_path_of_a_tools_folder_enters_a_container_and_each_agent_gets_only_its_own_variable(self):
        os.environ[B.signin_dir_env] = str(self.home / DIR_B)  # the owner's own setting, listed for agents by mistake
        cfg = cfg_real()
        cfg['agent_env'] = list(cfg['agent_env']) + [A.signin_dir_env, B.signin_dir_env]
        ok, log = self.launch(cfg)  # the builder, whose tool is A
        mounts, env, a = self.mounts()
        self.assertIn('%s=/signin' % A.signin_dir_env, env)
        self.assertFalse([e for e in env if e.startswith(B.signin_dir_env + '=')], env)
        self.assertNotIn(str(self.home), '\n'.join(env))

    @needs_sockets
    def test_the_runners_tick_starts_the_agent_on_the_sign_in(self):
        """The runner's own launch hookup (runner.loop) builds the launcher with the sandbox wrapper."""
        cfg = cfg_real()
        got = {}

        def tick(gh, c, root, card=None, **kw):
            got['launch'] = kw['launch']
            return []

        with mock.patch.object(runner, 'tick', tick), mock.patch.object(runner, 'after_pass', lambda *a, **k: None):
            runner.loop(object(), cfg, self.root, once=True, out=lambda s: None, budget=object())
        ok, log = got['launch'](cfg, 'builder', 'x', self.root, self.root / '.factory' / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        self.assertEqual(len(self.mounts()[0]), 7)

    def test_doctor_says_in_one_line_which_route_the_project_uses(self):
        problem, text = accessline.access_line(cfg_real())
        self.assertFalse(problem)
        self.assertIn('on the subscription sign-ins', text)
        self.assertIn('an agent that set out to could read it', text)
        self.assertIn('signed in with an API key keeps that key in the same file', text)
        for tool in (A, B):  # the hosts each tool is let reach are named in the one line
            self.assertIn(', '.join(tool.signin_hosts), text)
        self.assertIn('a copy of its sign-in file without the refresh token', text)
        self.assertIn('its long-lived token', accessline.access_line(cfg_real(), {A.signin_token_env: 'x'})[1])
        os.environ['OPENAI_API_KEY'] = 'sk-' + 'o' * 40
        problem, text = accessline.access_line(cfg_real(model_access='relay'))
        self.assertFalse(problem)
        self.assertIn('through the relay with API keys', text)
        os.environ.pop('OPENAI_API_KEY', None)
        problem, text = accessline.access_line(cfg_real(model_access='relay'))
        self.assertTrue(problem)
        self.assertIn('OPENAI_API_KEY is not set', text)
        (self.home / DIR_B / B.signin_file).unlink()
        problem, text = accessline.access_line(cfg_real())
        self.assertTrue(problem)
        self.assertIn('no sign-in was found', text)

    def test_doctor_prints_that_line_once(self):
        out = []
        offline = mock.Mock(side_effect=agents.FactoryError('offline'))
        with mock.patch.object(setup.shutil, 'which', lambda c: '/bin/' + c):
            with mock.patch.object(setup.GitHub, 'login', offline):
                setup.doctor(cfg_real(), out=out.append)
        mine = [ln for ln in out if 'model calls:' in ln]
        self.assertEqual(len(mine), 1, out)
        self.assertTrue(mine[0].startswith('ok      model calls: on the subscription'), mine)

    def test_the_setting_is_checked(self):
        from sfk.common import kind_problems

        self.assertTrue(any('model_access must be' in b for b in kind_problems(cfg_real(model_access='keys'))))
        self.assertEqual(kind_problems(cfg_real(model_access='relay')), [])


if __name__ == '__main__':
    unittest.main()
