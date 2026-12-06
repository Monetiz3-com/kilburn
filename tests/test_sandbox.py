"""Sandbox adapter and reference container runner. Unit tests use a fake runtime; the container test runs
only where docker or podman answers and the test image can be had, and skips cleanly elsewhere."""

import copy
import json
import os
import shutil
import socket
import socketserver
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from helpers import fake_bin, needs_sockets, repo_with_origin
from sfk import relay, relay_client, sandbox
from sfk.common import FactoryError

GH_SECRET = 'ghp_' + 'C' * 36
MODEL_SECRET = 'sk-ant-' + 'm' * 40
ENV = {'FACTORY_BUILDER_TOKEN': GH_SECRET, 'ANTHROPIC_API_KEY': MODEL_SECRET}
FAKE_RT = """
printf '%s\\n' "$@" > "{log}.$1"
case "$1" in
  version) echo 27.3.1 ;;
  run) cat > /dev/null; echo ran ;;
esac
"""


def sandboxed(runtime='docker', **over):
    cfg = copy.deepcopy(CFG)
    cfg['sandbox'] = dict({'runtime': runtime, 'image': 'factory-agent:test'}, **over)
    return cfg


class SettingsTest(unittest.TestCase):
    def test_none_is_the_default_and_doctor_says_so(self):
        self.assertEqual(sandbox.runtime(CFG), 'none')
        self.assertIsNone(sandbox.wrapper(CFG, '/x'))
        problem, line = sandbox.level(CFG)
        self.assertFalse(problem)
        self.assertIn('Agents run as you', line)

    def test_unknown_runtime_and_a_root_user_are_refused(self):
        from sfk.common import kind_problems  # the one judgement of the container tool's name is the settings check

        self.assertTrue(any('sandbox.runtime must be' in b for b in kind_problems(sandboxed('lxc'))))
        with self.assertRaises(FactoryError):
            sandbox.user_spec(sandbox.settings(sandboxed(user='0:0')))
        for bad in ('00:0', 'root', 'agent', '1000', '1000:x', '-1:0'):
            with self.assertRaises(FactoryError, msg=bad):
                sandbox.user_spec(sandbox.settings(sandboxed(user=bad)))
        self.assertEqual(sandbox.user_spec(sandbox.settings(sandboxed(user='01000:100'))), '1000:100')
        self.assertEqual(sandbox.user_spec(sandbox.settings(sandboxed()), uid=0, gid=0), '65534:65534')
        self.assertEqual(sandbox.user_spec(sandbox.settings(sandboxed()), uid=1001, gid=118), '1001:118')

    def test_limits_follow_the_agent_budget(self):
        cfg = sandboxed()
        cfg['agent_budget'] = {'memory_mb': 3072, 'cpus': 2, 'disk_mb': 0}
        s = sandbox.settings(cfg)
        self.assertEqual((s['memory_mb'], s['cpus'], s['disk_mb']), (3072, 2, 4096))


class FakeRuntimeTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.log = str(self.tmp / 'rt')
        self.bin = fake_bin(self.tmp, 'docker', FAKE_RT.replace('{log}', self.log))
        p = mock.patch.dict(os.environ, dict(ENV, PATH=self.bin + os.pathsep + os.environ['PATH']))
        p.start()
        self.addCleanup(p.stop)

    def args(self, verb):
        return Path('%s.%s' % (self.log, verb)).read_text().splitlines()

    def launch(self, cfg, role='builder', card=4):
        rl = relay.Relay(cfg, self.root, remote=str(self.tmp / 'origin.git'))
        go = relay.launcher(cfg, self.root, relay=rl, wrap=sandbox.wrapper(cfg, self.root))
        return go(cfg, role, 'Build it.', self.root, self.root / '.factory' / 'runs' / str(card))

    @needs_sockets
    def test_a_service_secret_listed_for_agents_never_enters_the_container(self):
        cfg = sandboxed(model_access='relay')
        cfg['services'] = [{'name': 'aws', 'secret': 'AWS_PROD_KEY'}]
        cfg['agent_env'] = list(cfg['agent_env']) + ['AWS_PROD_KEY', 'SOME_OTHER_VAR']
        value = 'svc-' + 'v' * 20
        with mock.patch.dict(os.environ, {'AWS_PROD_KEY': value, 'SOME_OTHER_VAR': 'kept'}):
            ok, log = self.launch(cfg)
        self.assertTrue(ok, log.read_text())
        a = self.args('run')
        self.assertNotIn(value, ' '.join(a))
        self.assertNotIn('AWS_PROD_KEY', ' '.join(a))
        self.assertIn('SOME_OTHER_VAR=kept', a)  # the nearest ordinary variable still passes

    @needs_sockets
    def test_the_container_reaches_only_the_box_the_socket_and_the_client(self):
        cfg = sandboxed(network_allow=['pypi.org'], model_access='relay')  # the key route: no sign-in mounted
        ok, log = self.launch(cfg)
        self.assertTrue(ok, log.read_text())
        a = self.args('run')
        flags = {a[i]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith('--')}
        self.assertEqual(flags['--network'], 'none')
        self.assertEqual(flags['--cap-drop'], 'ALL')
        self.assertEqual(flags['--security-opt'], 'no-new-privileges')
        self.assertIn('--read-only', a)
        self.assertEqual((flags['--memory'], flags['--memory-swap'], flags['--cpus']), ('2048m', '2048m', '1.0'))
        self.assertEqual(flags['--pids-limit'], '512')
        self.assertNotEqual(flags['--user'].split(':')[0], '0')
        mounts = [a[i + 1] for i in range(len(a)) if a[i] == '-v']
        self.assertEqual(len(mounts), 6, mounts)  # the run's own folder (the guard's records) and the deploy names
        box = mounts[0].split(':')[0]
        self.assertTrue(box.startswith(str(self.root / '.factory' / 'boxes' / 'factory-builder-4-')), mounts)
        self.assertEqual(mounts[0].split(':')[1], '/work')
        self.assertTrue(mounts[1].endswith(':/run/factory/relay.sock'))
        self.assertEqual(mounts[2], '%s:/opt/factory/relay_client.py:ro' % relay.CLIENT)
        # the kit's code, read only, so the guard's hook can run inside (never writable: it is the guard)
        self.assertTrue(
            mounts[3].endswith(':/tmp/run'), mounts
        )  # the run's own folder: what the guard writes in the box
        self.assertEqual(mounts[4], '%s:/kit/scripts:ro' % relay.CLIENT.parent.parent)
        # never the project root, the store, a sibling worktree or the kit's folder writable
        for m in mounts:
            src = m.split(':')[0]
            self.assertNotIn(src, (str(self.root), str(self.root / '.factory'), str(relay.CLIENT.parent)))
        env = [a[i + 1] for i in range(len(a)) if a[i] == '-e']
        joined = '\n'.join(env)
        for secret in (GH_SECRET, MODEL_SECRET):
            self.assertNotIn(secret, joined)
            self.assertNotIn(secret, ' '.join(a))
        self.assertIn('FACTORY_RELAY=/run/factory/relay.sock', env)
        self.assertIn('HOME=/tmp/home', env)
        # git trusts exactly the box, which the runner's uid owns, and commits as the role's account
        # (the helper, then the two no-tidying settings, then the trust of /work)
        self.assertIn('GIT_CONFIG_COUNT=4', env)
        self.assertIn('GIT_CONFIG_KEY_1=gc.auto', env)
        self.assertIn('GIT_CONFIG_KEY_2=maintenance.auto', env)
        self.assertIn('GIT_CONFIG_KEY_3=safe.directory', env)
        self.assertIn('GIT_CONFIG_VALUE_3=/work', env)
        self.assertIn('GIT_AUTHOR_NAME=bot-build', env)
        self.assertNotIn('PATH=%s' % os.environ['PATH'], env)
        self.assertEqual(
            a[a.index('factory-agent:test') :][:5],
            ['factory-agent:test', 'python3', '-I', '/opt/factory/relay_client.py', 'run'],
        )
        # after the run: the container is removed even if the client died, and the box is gone
        self.assertEqual(self.args('rm')[:2], ['rm', '-f'])
        self.assertFalse(Path(box).exists())
        self.assertIn('python3 /opt/factory/relay_client.py push', log.read_text())

    @needs_sockets
    def test_podman_keeps_the_users_id(self):
        shutil.copy(str(Path(self.bin) / 'docker'), str(Path(self.bin) / 'podman'))
        self.launch(sandboxed('podman'))
        a = self.args('run')
        self.assertEqual(a[0], 'run')
        self.assertIn('keep-id', a)

    def test_doctor_prints_the_isolation_level(self):
        lines = []
        offline = mock.Mock(side_effect=FactoryError('offline'))
        with mock.patch.object(setup.shutil, 'which', lambda c: '/bin/' + c):
            with mock.patch.object(setup.GitHub, 'login', offline):
                setup.doctor(sandboxed(network_allow=['pypi.org']), out=lines.append)
        iso = [ln for ln in lines if 'isolation' in ln]
        self.assertEqual(len(iso), 1, lines)
        self.assertTrue(iso[0].startswith('ok      isolation: container (docker 27.3.1'), iso)
        self.assertIn('HTTPS to pypi.org', iso[0])
        self.assertIn('memory 2048 MB, cpus 1.0, disk 4096 MB', iso[0])

    def test_doctor_flags_a_missing_runtime_or_image(self):
        with mock.patch.dict(os.environ, {'PATH': '/nonexistent'}):
            problem, line = sandbox.level(sandboxed())
        self.assertTrue(problem)
        self.assertIn('docker is not installed', line)
        problem, line = sandbox.level(sandboxed(image=''))
        self.assertTrue(problem)
        self.assertIn('sandbox.image is not set', line)

    def test_a_box_over_its_disk_budget_is_stopped(self):
        box = self.tmp / 'box'
        box.mkdir()
        (box / 'big').write_bytes(b'0' * (3 * 1024 * 1024))
        w = sandbox.Watch('docker', 'factory-x', box, 1, every=0.05).start()
        deadline = time.time() + 5
        while w.over is None and time.time() < deadline:
            time.sleep(0.05)
        w.stop()
        self.assertEqual(w.over, 3)
        self.assertEqual(self.args('kill'), ['kill', 'factory-x'])

    def test_low_free_disk_stops_the_container_too(self):
        # a file unlinked but kept open is not in the box's listing; the disk's free space still falls
        box = self.tmp / 'box'
        box.mkdir()
        with mock.patch.object(sandbox, 'free_mb', return_value=100):
            w = sandbox.Watch('docker', 'factory-y', box, 4096, every=0.05, min_free_mb=1024).start()
            deadline = time.time() + 5
            while w.over is None and time.time() < deadline:
                time.sleep(0.05)
            w.stop()
        self.assertEqual(w.low, 100)
        self.assertEqual(self.args('kill'), ['kill', 'factory-y'])

    def test_box_permissions_follow_no_link_and_keep_executables(self):
        outside = self.tmp / 'outside.txt'
        outside.write_text('host file\n')
        os.chmod(str(outside), 0o600)
        work = self.tmp / 'w'
        subprocess.run(['git', 'clone', '-q', str(self.tmp / 'origin.git'), str(work)], check=True)
        os.symlink(str(outside), str(work / 'link'))
        (work / 'build.sh').write_text('#!/bin/sh\n')
        os.chmod(str(work / 'build.sh'), 0o755)
        g = ['git', '-C', str(work), '-c', 'user.name=t', '-c', 'user.email=t@users.noreply.github.com']
        subprocess.run(g + ['add', 'link', 'build.sh'], check=True)
        subprocess.run(g + ['commit', '-qm', 'link'], check=True)
        s = sandbox.settings(sandboxed(user='%d:%d' % (os.getuid() + 1, os.getgid())))
        box = sandbox.make_box(self.root, work, 'factory-perm', s)
        self.assertEqual(os.stat(str(outside)).st_mode & 0o777, 0o600)  # the link's target is untouched
        self.assertTrue(os.path.islink(str(box / 'link')))
        self.assertEqual(os.stat(str(box / 'build.sh')).st_mode & 0o777, 0o777)


class Echo(socketserver.BaseRequestHandler):
    def handle(self):
        data = self.request.recv(1024)
        self.request.sendall(b'echo:' + data)


class AllowlistTest(unittest.TestCase):
    """The only way out of the container is the relay: an HTTPS proxy that reaches allowlisted hosts and ports."""

    def setUp(self):
        self.srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Echo)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.port = self.srv.server_address[1]
        self.root = Path(tempfile.mkdtemp())

    def connect(self, cfg, host, port):
        with relay.Relay(cfg, self.root, environ={}).open(4, 'builder', self.root) as s:
            p = relay_client.listen(b'', s.path)
            c = socket.create_connection(('127.0.0.1', p), timeout=10)
            c.sendall(('CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n\r\n' % (host, port, host, port)).encode())
            head = c.recv(4096)
            if b' 200 ' in head.split(b'\r\n')[0]:
                c.sendall(b'hi')
                head += c.recv(4096)
            c.close()
            return head.decode(), list(s.calls)

    @needs_sockets
    def test_allowlisted_host_and_port_pass(self):
        cfg = sandboxed(network_allow=['127.0.0.1'], network_ports=[self.port])
        head, calls = self.connect(cfg, '127.0.0.1', self.port)
        self.assertTrue(head.startswith('HTTP/1.1 200'), head)
        self.assertTrue(head.endswith('echo:hi'), head)
        self.assertEqual(calls[0]['op'], 'connect')

    @needs_sockets
    def test_other_hosts_and_ports_are_refused(self):
        cfg = sandboxed(network_allow=['*.example.org'], network_ports=[443])
        for host, port in (('127.0.0.1', self.port), ('example.com', 443), ('api.example.org', 80)):
            head, _ = self.connect(cfg, host, port)
            self.assertTrue(head.startswith('HTTP/1.1 403'), (host, port, head))
        self.assertTrue(relay.host_allowed(cfg, 'a.example.org', 443))
        self.assertFalse(relay.host_allowed(cfg, 'example.org.evil.com', 443))
        for bad in (
            '127.0.0.1\x00.example.org',
            'a.example.org\r\nx',
            'a b.example.org',
            'a.example.org:1',
            '-.example.org',
        ):
            self.assertFalse(relay.host_allowed(cfg, bad, 443), bad)
        head, _ = self.connect(cfg, '127.0.0.1\x00.example.org', 443)
        self.assertTrue(head.startswith('HTTP/1.1 403'), head)

    @needs_sockets
    def test_plain_http_proxying_is_refused(self):
        cfg = sandboxed(network_allow=['127.0.0.1'], network_ports=[self.port])
        with relay.Relay(cfg, self.root, environ={}).open(4, 'builder', self.root) as s:
            c = socket.create_connection(('127.0.0.1', relay_client.listen(b'', s.path)), timeout=10)
            c.sendall(b'GET http://127.0.0.1:%d/ HTTP/1.1\r\n\r\n' % self.port)
            self.assertTrue(c.recv(4096).startswith(b'HTTP/1.1 4'))
            c.close()


PROBE = r"""
import json, os, socket, subprocess, sys
paths = json.loads(sys.argv[1])
out = {'uid': os.getuid(), 'seen': [p for p in paths if os.path.exists(p)]}
try:
    socket.create_connection(('1.1.1.1', 443), timeout=5).close()
    out['direct'] = 'open'
except OSError as e:
    out['direct'] = 'blocked'
proxy = os.environ.get('HTTPS_PROXY', '')
out['proxy'] = proxy
try:
    host, port = proxy.rsplit('/', 1)[-1].split(':')
    c = socket.create_connection((host, int(port)), timeout=10)
    c.sendall(b'CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n')
    out['connect'] = c.recv(200).decode(errors='replace').split('\r\n')[0]
    c.close()
except Exception as e:
    out['connect'] = 'error %s' % e
who = subprocess.run([sys.executable, '/opt/factory/relay_client.py', 'whoami'], capture_output=True, text=True)
out['whoami'] = who.stdout
out['tokens'] = [k for k, v in os.environ.items() if 'ghp_' in v or 'sk-ant-' in v]
if subprocess.run(['sh', '-c', 'command -v git'], capture_output=True).returncode:
    out['git'] = 'absent'
else:
    open('probe.txt', 'w').write('x')
    g = subprocess.run('git add probe.txt && git commit -qm probe && git status --porcelain', shell=True,
                       capture_output=True, text=True)
    out['git'] = 'ok' if g.returncode == 0 else 'error ' + g.stderr
try:  # the kit's scripts are mounted for the guard's hook, read only: the box may read them, never change them
    open('/kit/scripts/probe.txt', 'w').close()
    out['kit_write'] = 'written'
except OSError:
    out['kit_write'] = 'refused'
print('PROBE ' + json.dumps(out))
"""


def container_runtime():
    image = os.environ.get('FACTORY_TEST_IMAGE', 'python:3.12-slim')
    for rt in ('docker', 'podman'):
        if not shutil.which(rt):
            continue
        try:
            if subprocess.run([rt, 'info'], capture_output=True, timeout=60).returncode != 0:
                continue
            if subprocess.run([rt, 'image', 'inspect', image], capture_output=True, timeout=60).returncode != 0:
                if subprocess.run([rt, 'pull', '-q', image], capture_output=True, timeout=600).returncode != 0:
                    continue
        except (OSError, subprocess.TimeoutExpired):
            continue
        return rt, image
    return None, None


RUNTIME, IMAGE = container_runtime() if os.environ.get('FACTORY_SKIP_CONTAINER') != '1' else (None, None)


@unittest.skipUnless(RUNTIME, 'no container runtime (docker or podman) with the test image: container test skipped')
class ContainerTest(unittest.TestCase):
    """Done when: inside it a non-allowlisted host, a sibling worktree, the store file and the kit are
    unreachable, and the uid is not 0."""

    def test_inside_the_reference_container(self):
        tmp, root = repo_with_origin()
        store = root / '.factory' / 'factory.db'
        sibling = root / '.factory' / 'work' / 'task-9'
        for p in (store, sibling / 'app.py'):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('private\n')
        kit = relay.CLIENT.parent
        cfg = sandboxed(RUNTIME, image=IMAGE)
        paths = [str(store), str(sibling), str(kit), str(kit / 'relay.py'), str(root), str(tmp / 'origin.git')]
        cfg['models']['secondary']['command'] = ['python3', '-c', PROBE, json.dumps(paths)]
        with mock.patch.dict(os.environ, ENV):
            rl = relay.Relay(cfg, root, remote=str(tmp / 'origin.git'))
            go = relay.launcher(cfg, root, relay=rl, wrap=sandbox.wrapper(cfg, root))
            ok, log = go(cfg, 'builder', 'probe', root, root / '.factory' / 'runs' / '4')
        text = log.read_text()
        self.assertTrue(ok, text)
        line = [ln for ln in text.splitlines() if ln.startswith('PROBE ')]
        self.assertTrue(line, text)
        out = json.loads(line[0][6:])
        self.assertNotEqual(out['uid'], 0)
        # store, sibling worktree, project root, origin: none reachable. The kit's own path is rewritten to its place
        # in the box, where its scripts are mounted read only for the guard's hook (the mount test above): seen, and
        # never writable
        inside = sandbox.KIT_IN + '/scripts/' + kit.name
        self.assertEqual(out['seen'], [inside, inside + '/relay.py'])
        self.assertEqual(out['kit_write'], 'refused')
        self.assertEqual(out['direct'], 'blocked')
        self.assertTrue(out['proxy'].startswith('http://127.0.0.1:'), out)
        self.assertTrue(out['connect'].startswith('HTTP/1.1 403'), out)  # example.com is not allowlisted
        self.assertEqual(json.loads(out['whoami'])['identity']['agent'], 'builder-4')
        self.assertEqual(out['tokens'], [])
        self.assertIn(out['git'], ('ok', 'absent'))  # where the image has git, it works in a box another uid owns


if __name__ == '__main__':
    unittest.main()
