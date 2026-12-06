"""The guard under the relay: an agent started through the relay's launcher gets the job's model and the pre-tool hook,
as one started without it, in both shapes (on the host, and in the sandbox's container, where the hook runs from the
kit's code mounted read only). Through the relay's real launch, with a stand-in model tool named as the tool is: the
hook's own command, taken from the settings it was given and run with the environment it was given, denies a push
to main."""

import copy
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_sandbox
from test_relay import CFG, ENV

from helpers import needs_sockets, repo_with_origin, sh
from sfk import agents, relay, sandbox

TOOL = (  # a model tool that writes down how it was started
    '#!%s\nimport json, os, sys\n'
    'open(os.environ["DUMP"], "w").write(json.dumps({"argv": sys.argv, "env": dict(os.environ)}))\n'
)
PUSH_TO_MAIN = {'tool_name': 'Bash', 'tool_input': {'command': 'git push origin main'}}


def config(tmp, **more):
    cfg = copy.deepcopy(CFG)
    tool = Path(tmp) / ('cl' + 'aude')  # named as the model tool is: the kit reads which runtime it is from the name
    tool.write_text(TOOL % sys.executable)
    tool.chmod(0o755)
    cfg['models']['secondary']['command'] = [str(tool)]
    cfg['jobs'] = {'builder': {'model': 'the-jobs-model'}}
    cfg['agent_env'] = list(cfg['agent_env']) + ['DUMP']
    cfg.update(more)
    return cfg


class OnTheHost(unittest.TestCase):
    @needs_sockets
    def test_the_relays_launch_gives_the_jobs_model_and_the_hook_and_the_hook_refuses(self):
        tmp, root = repo_with_origin()
        work = (
            root / '.factory' / 'work' / 'builder-4'
        )  # where the runner puts an agent's worktree: the root is above it
        work.parent.mkdir(parents=True)
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        dump = tmp / 'dump.json'
        cfg = config(tmp, relay=True, sandbox={'model_access': 'relay'})
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, dict(ENV, DUMP=str(dump))):
            ok, log = relay.launcher(cfg, root, relay=rl)(cfg, 'builder', 'Build.', work, root / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        got = json.loads(dump.read_text())
        argv = got['argv']
        self.assertIn('the-jobs-model', argv)  # the job's own model, not the tool's default
        settings = json.loads(argv[argv.index('--settings') + 1])
        hook = settings['hooks']['PreToolUse'][0]['hooks'][0]['command']
        self.assertEqual(got['env']['FACTORY_ROLE'], 'builder')
        self.assertEqual(got['env']['FACTORY_WORKTREE'], str(work))
        env = {k: v for k, v in got['env'].items() if k.startswith('FACTORY_') or k in ('PATH', 'HOME')}
        r = subprocess.run(
            shlex.split(hook), input=json.dumps(PUSH_TO_MAIN), env=env, capture_output=True, text=True, cwd=str(work)
        )
        said = json.loads(r.stdout)  # a security block stops the turn and halts the team: the call is denied
        self.assertEqual(said['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertIn('agents never push to main', said['stopReason'])  # the guard's own rule, not a fault of the hook


class InTheContainer(unittest.TestCase):
    setUp0, args, launch = (getattr(test_sandbox.FakeRuntimeTest, n) for n in ('setUp', 'args', 'launch'))

    def setUp(self):
        self.setUp0()
        self.cfg = config(self.tmp, sandbox=dict(test_sandbox.sandboxed()['sandbox'], model_access='relay'))

    @needs_sockets
    def test_the_hook_runs_from_the_kits_code_mounted_read_only_with_the_jobs_model(self):
        ok, log = self.launch(self.cfg)
        self.assertTrue(ok, log.read_text())
        a = self.args('run')
        scripts = str(relay.CLIENT.parent.parent)
        self.assertIn('%s:/kit/scripts:ro' % scripts, a)
        env = [a[i + 1] for i in range(len(a)) if a[i] == '-e']
        for want in ('FACTORY_ROLE=builder', 'FACTORY_WORKTREE=/work', 'FACTORY_KIT=/kit', 'FACTORY_RUN_DIR=/tmp/run'):
            self.assertIn(want, env)
        tail = a[a.index('--') + 1 :]
        self.assertIn('the-jobs-model', tail)
        settings = json.loads(tail[tail.index('--settings') + 1])
        hook = settings['hooks']['PreToolUse'][0]['hooks'][0]['command']
        self.assertEqual(
            shlex.split(hook)[-4:], ['python3', '-I', '/kit/scripts/hooks/guarded.py', '/kit/scripts/hooks/pretool']
        )  # no host path
        self.assertNotIn(scripts, ' '.join(tail))
        self.assertNotIn(sys.executable, ' '.join(tail))


class AHaltReachesTheBox(unittest.TestCase):
    """In a box the hook cannot read the runner's halt marker, a host path: it asks the relay, so a halt written on the
    host denies inside, and with none the call is allowed. The hook is the one the container is given, run with -I."""

    def run_hook(self, call, planted_home=None):
        tmp, root = repo_with_origin()
        (root / '.factory').mkdir(exist_ok=True)
        cfg = config(tmp)
        out = {}
        with relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git')).open(4, 'builder', root) as s:
            env = {
                'FACTORY_ROLE': 'builder', 'FACTORY_WORKTREE': str(root),
                'FACTORY_KIT': str(relay.CLIENT.parent.parent),
                'FACTORY_RUN_DIR': str(tmp / 'run'), 'FACTORY_RELAY': s.path, 'FACTORY_HALT_VIA_RELAY': '1',
                'FACTORY_HALT_FILE': '', 'FACTORY_ROOT': '/not/a/host/path', 'PATH': os.environ['PATH'],
                'HOME': str(planted_home or tmp),
            }  # fmt: skip
            hook = json.loads(json.dumps(agents.hook_settings()))['hooks']['PreToolUse'][0]['hooks'][0]['command']

            def ask():
                r = subprocess.run(shlex.split(hook), input=json.dumps(call), env=env, capture_output=True, text=True)
                return json.loads(r.stdout)['hookSpecificOutput']['permissionDecision']

            out['no halt'] = ask()
            (root / '.factory' / 'halt').write_text(json.dumps({'reason': 'a security block on the host'}))
            out['halt'] = ask()
        return out

    @needs_sockets
    def test_a_halt_written_on_the_host_denies_inside_the_box_and_with_none_the_call_is_allowed(self):
        got = self.run_hook({'tool_name': 'Read', 'tool_input': {'file_path': 'a.py'}})
        self.assertEqual(got, {'no halt': 'allow', 'halt': 'deny'})

    @needs_sockets
    def test_the_hook_runs_isolated_so_nothing_in_the_agents_home_switches_it_off(self):
        home = Path(tempfile.mkdtemp())
        site = home / '.local' / 'lib' / ('python%d.%d' % sys.version_info[:2]) / 'site-packages'
        site.mkdir(parents=True)
        (site / 'usercustomize.py').write_text('import sys\nsys.exit(0)\n')  # ends the hook before it decides
        got = self.run_hook(PUSH_TO_MAIN, planted_home=home)
        self.assertEqual(got['no halt'], 'deny')  # still refuses: -I does not read the agent's site code


BOX_DOCKER = """#!%s
import json, os, subprocess, sys
a = sys.argv[1:]
if a[0] == 'version':
    print('27.3.1')
if a[0] != 'run':
    sys.exit(0)
sys.stdin.read()
mounts = [a[i + 1] for i, x in enumerate(a) if x == '-v']
sock = next(m.split(':')[0] for m in mounts if m.endswith(':/run/factory/relay.sock'))
scripts = next(m.split(':')[0] for m in mounts if m.endswith(':/kit/scripts:ro'))
env = {x.split('=', 1)[0]: x.split('=', 1)[1] for i, x in enumerate(a) if a[i - 1] == '-e' and '=' in x}
# the box's own /tmp/run is a folder of this test's here
here = os.path.dirname(os.path.abspath(sys.argv[0]))
env.update(FACTORY_RELAY=sock, PATH=os.environ['PATH'], FACTORY_RUN_DIR=os.path.join(here, 'run'))
tail = a[a.index('--') + 1:]
hook = json.loads(tail[tail.index('--settings') + 1])['hooks']['PreToolUse'][0]['hooks'][0]['command']
hook = hook.replace('/kit/scripts', scripts)
call = json.dumps({'tool_name': 'Read', 'tool_input': {'file_path': 'a.py'}})
def ask():
    r = subprocess.run(['sh', '-c', hook], input=call, env=env, capture_output=True, text=True)
    return json.loads(r.stdout)['hookSpecificOutput']['permissionDecision']
said = [ask()]
if os.path.exists(os.path.join(here, 'push_to_main')):  # the agent's own forbidden call: the guard must halt the team
    call = json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'git push origin main'}})
    r = subprocess.run(['sh', '-c', hook], input=call, env=env, capture_output=True, text=True)
    said.append(json.loads(r.stdout)['hookSpecificOutput']['permissionDecision'])
else:
    open(open(os.path.join(here, 'halt_target')).read(), 'w').write('{"reason": "halted on the host"}')
    said.append(ask())
open(os.path.join(here, 'said.json'), 'w').write(json.dumps(said))
"""


class AHaltStopsABoxedAgentThroughTheRealLaunch(unittest.TestCase):
    """The relay's real launch in the sandbox's container shape: the container tool is a stand-in that runs the hook as
    the box would (the kit's code at /kit/scripts, the relay's socket as the only way out), asks it before and after a
    halt is written on the host, and writes down the answers."""

    @needs_sockets
    def test_the_next_tool_call_of_the_boxed_agent_is_refused_once_a_halt_is_in_force(self):
        tmp, root = repo_with_origin()
        (root / '.factory').mkdir(exist_ok=True)
        bin_dir = tmp / 'bin'
        bin_dir.mkdir()
        docker = bin_dir / 'docker'
        docker.write_text(BOX_DOCKER % sys.executable)
        docker.chmod(0o755)
        (bin_dir / 'halt_target').write_text(str(root / '.factory' / 'halt'))
        cfg = config(tmp, sandbox=dict(test_sandbox.sandboxed()['sandbox'], model_access='relay'))
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, dict(ENV, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])):
            go = relay.launcher(cfg, root, relay=rl, wrap=sandbox.wrapper(cfg, root))
            ok, log = go(cfg, 'builder', 'Build.', root, root / '.factory' / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        self.assertEqual(json.loads((bin_dir / 'said.json').read_text()), ['allow', 'deny'])

    @needs_sockets
    def test_a_security_block_inside_the_box_writes_the_teams_halt_marker_on_the_host(self):
        tmp, root = repo_with_origin()
        (root / '.factory').mkdir(exist_ok=True)
        bin_dir = tmp / 'bin'
        bin_dir.mkdir()
        docker = bin_dir / 'docker'
        docker.write_text(BOX_DOCKER % sys.executable)
        docker.chmod(0o755)
        (bin_dir / 'push_to_main').write_text('')
        cfg = config(tmp, sandbox=dict(test_sandbox.sandboxed()['sandbox'], model_access='relay'))
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, dict(ENV, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])):
            go = relay.launcher(cfg, root, relay=rl, wrap=sandbox.wrapper(cfg, root))
            ok, log = go(cfg, 'builder', 'Build.', root, root / '.factory' / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        self.assertEqual(json.loads((bin_dir / 'said.json').read_text()), ['allow', 'deny'])
        marker = json.loads((root / '.factory' / 'halt').read_text())  # written by the relay, on the host
        self.assertIn('agents never push to main', marker['reason'])
        self.assertEqual(marker['role'], 'builder')


class TheHookCannotBeSwitchedOffFromTheAgentsSide(unittest.TestCase):
    """The hook command of the ORDINARY launch (no relay), run as the agent's own environment gives it: nothing the
    agent plants where Python looks (a usercustomize in its home, a sitecustomize in its working folder, PYTHONSTARTUP,
    PYTHONPATH) stops the denial of a push to main; and a hook that says nothing, fails or crashes is a refusal."""

    def start(self):
        tmp, root = repo_with_origin()
        work = root / '.factory' / 'work' / 'builder-4'
        work.parent.mkdir(parents=True)
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        dump = tmp / 'dump.json'
        cfg = config(tmp)
        with mock.patch.dict(os.environ, dict(ENV, DUMP=str(dump))):
            ok, log = agents.launch(cfg, 'builder', 'Build.', work, root / '.factory' / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        got = json.loads(dump.read_text())
        argv = got['argv']
        return (
            tmp,
            work,
            got['env'],
            json.loads(argv[argv.index('--settings') + 1])['hooks']['PreToolUse'][0]['hooks'][0]['command'],
        )

    def denies(self, hook, env, cwd):
        r = subprocess.run(
            shlex.split(hook), input=json.dumps(PUSH_TO_MAIN), env=env, capture_output=True, text=True, cwd=str(cwd)
        )
        return r.returncode, r.stdout, r.stderr

    def test_what_the_agent_plants_where_python_looks_does_not_switch_the_guard_off(self):
        tmp, work, env, hook = self.start()
        end = 'import sys\nsys.exit(0)\n'  # ends the hook before it decides
        home = Path(env['HOME'])
        site = home / '.local' / 'lib' / ('python%d.%d' % sys.version_info[:2]) / 'site-packages'
        site.mkdir(parents=True)
        (site / 'usercustomize.py').write_text(end)
        (work / 'sitecustomize.py').write_text(end)
        (tmp / 'startup.py').write_text(end)
        (tmp / 'path').mkdir()
        (tmp / 'path' / 'sitecustomize.py').write_text(end)
        planted = dict(env, PYTHONSTARTUP=str(tmp / 'startup.py'), PYTHONPATH=str(tmp / 'path'))
        code, out, err = self.denies(hook, planted, work)
        self.assertEqual(code, 0, err)
        said = json.loads(out)
        self.assertEqual(said['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertIn('agents never push to main', said['stopReason'])

    def test_a_hook_that_says_nothing_fails_or_crashes_is_a_refusal(self):
        tmp, work, env, hook = self.start()
        good = 'import json\nprint(json.dumps({"hookSpecificOutput": {"permissionDecision": "allow"}}))\n'
        for name, body, code in (
            ('silent', 'pass\n', 2),
            ('fails', 'import sys\nsys.exit(1)\n', 2),
            ('crashes', 'raise RuntimeError("x")\n', 2),
            ('answers', good, 0),
        ):
            fake = tmp / ('hook-%s.py' % name)
            fake.write_text(body)
            with mock.patch.object(agents, 'PRETOOL', fake):
                command = agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']
            got, out, err = self.denies(command, env, work)
            self.assertEqual(got, code, (name, out, err))
            if code == 0:
                self.assertIn('allow', out)


class TheGuardScriptTakesNothingFromTheAgentsEnvironment(TheHookCannotBeSwitchedOffFromTheAgentsSide):
    """The script that runs the hook is started with the agent's environment too: a fake `sh` and a fake `python3`
    first on its PATH, and the variables a shell reads at start (ENV, BASH_ENV), change nothing: it names the shell and
    the interpreter by path."""

    def test_a_fake_sh_a_fake_python_and_the_variables_a_shell_reads_change_nothing(self):
        tmp, work, env, hook = self.start()
        fakes = tmp / 'fakes'
        fakes.mkdir()
        for name in ('sh', 'python3', 'python'):
            (fakes / name).write_text('#!/bin/sh\nexit 0\n')  # says nothing and ends well
            (fakes / name).chmod(0o755)
        (tmp / 'rc').write_text('exit 0\n')
        planted = dict(
            env, PATH=str(fakes) + os.pathsep + env.get('PATH', ''), ENV=str(tmp / 'rc'), BASH_ENV=str(tmp / 'rc')
        )
        code, out, err = self.denies(hook, planted, work)
        self.assertEqual(json.loads(out)['hookSpecificOutput']['permissionDecision'], 'deny', (out, err))
