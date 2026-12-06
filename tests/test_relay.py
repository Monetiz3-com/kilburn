"""Credential relay: tokens stay with the runner; push, PR, review, API and store calls go through the
agent's own socket, stamped with the identity the runner gave it; a forged agent id is ignored; the agent's
environment and files hold no token or model key."""

import copy
import http.client
import http.server
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG
from helpers import needs_sockets, repo_with_origin, sh
from sfk import adapters, relay, relay_client
from sfk.common import FactoryError

GH_SECRET = 'ghp_' + 'B' * 36
MODEL_SECRET = 'sk-ant-' + 'k' * 40
ENV = {'FACTORY_BUILDER_TOKEN': GH_SECRET, 'FACTORY_REVIEWER_TOKEN': GH_SECRET + 'r', 'ANTHROPIC_API_KEY': MODEL_SECRET}


class FakeGh:
    """Records each gh call with the account it acted as; answers like the GitHub API."""

    def __init__(self, pulls=None):
        self.calls, self.pulls = [], pulls or {}

    def __call__(self, account, args, stdin=None):
        self.calls.append((account, args, json.loads(stdin) if stdin else None))
        path = [a for a in args if a.startswith('repos/')][0]
        if '/pulls?' in path:
            return '[]'
        if path.endswith('/pulls'):
            return json.dumps({'number': 41})
        if path.endswith('/reviews'):
            return json.dumps({'id': 7, 'state': 'APPROVED'})
        if '/pulls/' in path:
            return json.dumps(self.pulls[int(path.rsplit('/', 1)[1])])
        return 'diff --git a/x b/x\n'


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGh({5: {'head': {'ref': 'task/5'}}, 6: {'head': {'ref': 'task/6'}}})
        self.relay = relay.Relay(self.cfg, self.root, environ=ENV, remote=str(self.tmp / 'origin.git'), gh_run=self.gh)

    def session(self, card, role, workdir=None):
        s = self.relay.open(card, role, workdir or self.root).__enter__()
        self.addCleanup(s.__exit__)
        return s

    @needs_sockets
    def test_identity_comes_from_the_socket_and_a_forged_agent_id_is_ignored(self):
        s = self.session(5, 'builder')
        got = relay.call(s.path, {'op': 'whoami', 'agent': 'reviewer-99', 'role': 'reviewer', 'card': 6})
        self.assertEqual(
            got['identity'],
            {'card': 5, 'role': 'builder', 'account': 'bot-build', 'agent': 'builder-5', 'branch': 'task/5'},
        )

    @needs_sockets
    def test_push_goes_to_the_agents_own_branch_only(self):
        work = self.tmp / 'work'
        sh('git', 'clone', '-q', str(self.tmp / 'origin.git'), str(work))
        sh('git', '-C', str(work), 'checkout', '-q', '-b', 'anything')
        (work / 'app.py').write_text('x = 2\n')
        sh('git', '-C', str(work), 'commit', '-qam', 'build')
        head = sh('git', '-C', str(work), 'rev-parse', 'HEAD')
        # the agent's repository tries to divert the push and to run code in the runner: neither is read
        marker = self.tmp / 'ran'
        hook = work / '.git' / 'hooks' / 'reference-transaction'
        hook.write_text('#!/bin/sh\ntouch %s\n' % marker)
        hook.chmod(0o755)
        sh('git', '-C', str(work), 'config', 'url./nowhere/.insteadOf', str(self.tmp / 'origin.git'))
        s = self.session(5, 'builder', work)
        got = relay.call(s.path, {'op': 'push', 'branch': 'main', 'agent': 'reviewer-9'})
        self.assertTrue(got['ok'], got)
        self.assertEqual((got['pushed'], got['branch']), (head, 'task/5'))
        origin = str(self.tmp / 'origin.git')
        self.assertEqual(sh('git', '--git-dir', origin, 'rev-parse', 'refs/heads/task/5'), head)
        self.assertNotEqual(sh('git', '--git-dir', origin, 'rev-parse', 'refs/heads/main'), head)
        self.assertFalse(marker.exists())
        spec = self.session(5, 'spec_writer', work)
        self.assertEqual(relay.call(spec.path, {'op': 'push'})['branch'], 'task/5.s')

    @needs_sockets
    def test_reviewers_push_nothing_and_builders_review_nothing(self):
        r = relay.call(self.session(5, 'reviewer').path, {'op': 'push'})
        self.assertEqual((r['ok'], r['error']), (False, 'the reviewer pushes nothing'))
        b = relay.call(
            self.session(5, 'builder').path, {'op': 'review', 'pr': 5, 'commit_id': 'a' * 40, 'event': 'APPROVE'}
        )
        self.assertFalse(b['ok'])

    @needs_sockets
    def test_pr_is_opened_from_the_stamped_branch_as_the_stamped_account(self):
        s = self.session(5, 'builder')
        got = relay.call(s.path, {'op': 'pr', 'title': 'Export', 'body': 'Task: 5\n', 'head': 'main', 'base': 'x'})
        self.assertEqual((got['ok'], got['pr']), (True, 41))
        account, args, body = self.gh.calls[-1]
        self.assertEqual(account, 'builder')  # the builder's token
        self.assertEqual((body['head'], body['base'], body['title']), ('task/5', 'main', 'Export'))

    @needs_sockets
    def test_review_only_of_the_agents_own_card(self):
        s = self.session(5, 'reviewer2')
        ok = relay.call(s.path, {'op': 'review', 'pr': 5, 'commit_id': 'a' * 40, 'event': 'APPROVE', 'body': 'fine'})
        self.assertTrue(ok['ok'], ok)
        self.assertEqual(self.gh.calls[-1][0], 'reviewer2')
        self.assertEqual(
            self.gh.calls[-1][2], {'commit_id': 'a' * 40, 'event': 'APPROVE', 'body': 'Factory review: reviewer2\nfine'}
        )
        other = relay.call(s.path, {'op': 'review', 'pr': 6, 'commit_id': 'a' * 40, 'event': 'APPROVE'})
        self.assertIn("is not card #5's", other['error'])
        bad = relay.call(s.path, {'op': 'review', 'pr': 5, 'commit_id': 'short', 'event': 'APPROVE'})
        self.assertFalse(bad['ok'])

    @needs_sockets
    def test_api_reads_only_this_repository(self):
        s = self.session(5, 'reviewer')
        ok = relay.call(
            s.path, {'op': 'api', 'path': 'repos/acme/widgets/pulls/5', 'accept': 'application/vnd.github.diff'}
        )
        self.assertTrue(ok['ok'], ok)
        self.assertIn('Accept: application/vnd.github.diff', self.gh.calls[-1][1])
        for path in ('repos/other/repo/pulls/1', 'user', 'repos/acme/widgets/../../other/x'):
            self.assertFalse(relay.call(s.path, {'op': 'api', 'path': path})['ok'], path)
        relay.call(s.path, {'op': 'api', 'path': 'repos/acme/widgets/x', 'method': 'DELETE'})
        self.assertNotIn('-X', self.gh.calls[-1][1])  # reads only: a method in the request is ignored

    def test_the_relay_note_in_the_agents_prompt_names_only_commands_the_client_has(self):
        import re

        client = '{client}'
        named = set(re.findall(re.escape(client) + r'\s+([a-z][a-z-]*)', relay.RELAY_NOTE))
        has = set(re.findall(r"add_parser\('([\w-]+)'", Path(relay_client.__file__).read_text()))
        self.assertTrue(named, 'the note names no command')
        self.assertEqual(named - has, set(), 'the agent is told to use a command the client does not have')

    @needs_sockets
    def test_a_closed_session_answers_nothing_more(self):
        s = self.relay.open(5, 'builder', self.root).__enter__()
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(10)
        c.connect(s.path)
        relay.call(s.path, {'op': 'whoami'})  # the server is serving
        s.__exit__(None, None, None)
        try:
            c.sendall(b'{"op": "pr", "title": "t", "body": "b"}\n')
            got = c.recv(65536)
        except OSError:
            got = b''
        c.close()
        self.assertFalse(got and json.loads(got).get('ok'), got)
        self.assertFalse([x for x in self.gh.calls if x[1][:1] == ['api']])

    @needs_sockets
    def test_missing_token_is_refused_not_passed_through(self):
        r = relay.Relay(self.cfg, self.root, environ={}, remote=str(self.tmp / 'origin.git'))
        with r.open(5, 'builder', self.root) as s:
            got = relay.call(s.path, {'op': 'pr', 'title': 't', 'body': 'b'})
        self.assertIn('FACTORY_BUILDER_TOKEN is not set', got['error'])

    @needs_sockets
    def test_garbage_and_unknown_ops_are_refused(self):
        s = self.session(5, 'builder')
        self.assertIn('unknown op', relay.call(s.path, {'op': 'merge'})['error'])
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.connect(s.path)
        c.sendall(b'not json\n')
        self.assertFalse(json.loads(c.recv(65536))['ok'])
        c.close()


class Upstream(http.server.BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        Upstream.seen.append((self.path, dict(self.headers), body))
        out = b'event: a\ndata: 1\n\nevent: b\ndata: 2\n\n'
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_POST

    def log_message(self, *a):
        pass


class ModelCallTest(unittest.TestCase):
    @needs_sockets
    def test_model_call_carries_the_runners_key_and_never_the_agents(self):
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)  # (run last: it closes the socket)
        self.addCleanup(srv.shutdown)
        cfg = copy.deepcopy(CFG)
        cfg['relay_providers'] = {'anthropic': {'upstream': 'http://127.0.0.1:%d' % srv.server_address[1]}}
        root = Path(tempfile.mkdtemp())
        with relay.Relay(cfg, root, environ=ENV).open(3, 'builder', root) as s:
            port = relay_client.listen(b'{"op": "model", "provider": "anthropic"}\n', s.path)
            c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
            c.request(
                'POST',
                '/v1/messages',
                body=b'{"q": 1}',
                headers={'x-api-key': relay.PLACEHOLDER, 'Authorization': 'Bearer stolen'},
            )
            r = c.getresponse()
            self.assertEqual((r.status, r.read()), (200, b'event: a\ndata: 1\n\nevent: b\ndata: 2\n\n'))
        path, headers, body = Upstream.seen[-1]
        self.assertEqual((path, body), ('/v1/messages', b'{"q": 1}'))
        self.assertEqual(headers['x-api-key'], MODEL_SECRET)
        self.assertNotIn('Authorization', headers)

    def raw(self, s, request):
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(10)
        c.connect(s.path)
        buf = b''
        try:
            c.sendall(b'{"op": "model", "provider": "anthropic"}\n' + request)
            c.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # the relay refused early and hung up
        try:
            while True:
                chunk = c.recv(65536)
                if not chunk:
                    break
                buf += chunk
        except OSError:
            pass
        c.close()
        return buf

    @needs_sockets
    def test_malformed_requests_never_reach_the_provider(self):
        Upstream.seen.clear()
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)  # (run last: it closes the socket)
        self.addCleanup(srv.shutdown)
        cfg = copy.deepcopy(CFG)
        cfg['relay_providers'] = {'anthropic': {'upstream': 'http://127.0.0.1:%d' % srv.server_address[1]}}
        root = Path(tempfile.mkdtemp())
        bad = [
            b'POST /v1/messages HTTP/1.1\r\nContent-Length: -1\r\n\r\n' + b'x' * 100,
            b'POST /v1/messages HTTP/1.1\r\nContent-Length: 2\r\nContent-Length: 3\r\n\r\nabc',
            b'POST /v1/messages HTTP/1.1\r\nTransfer-Encoding\x00: chunked\r\nContent-Length: 2\r\n\r\nab',
            b'POST /v1/messages HTTP/1.1\r\nX-A: 1\r\n chunked\r\nContent-Length: 2\r\n\r\nab',
            b'POST /v1/messages HTTP/1.1\r\nX-A: 1\rTransfer-Encoding: chunked\r\n\r\n',
            b'POST /v1/messages HTTP/1.1\r\nX A: 1\r\n\r\n',
            b'POST /v1/messages HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n',
            b'POST /v1/messages HTTP/1.1\r\nContent-Length: 10\r\n\r\nshort',
            b'POST /v1/messages HTTP/1.1\r\nX-Big: ' + b'a' * 9000 + b'\r\n\r\n',
            b'POST /v1/messages HTTP/1.1\r\n' + b'X-A: 1\r\n' * 200 + b'\r\n',
            b'POST /v1/m\x01 HTTP/1.1\r\n\r\n',
        ]
        with relay.Relay(cfg, root, environ=ENV).open(3, 'builder', root) as s:
            for req in bad:
                self.assertTrue(self.raw(s, req).startswith(b'HTTP/1.1 403'), req[:60])
            ok = self.raw(s, b'POST /v1/messages HTTP/1.1\r\nContent-Length: 2\r\n\r\nok')
            self.assertTrue(ok.startswith(b'HTTP/1.1 200'), ok[:80])
        self.assertEqual(len(Upstream.seen), 1)

    @needs_sockets
    def test_a_request_cut_by_session_close_is_not_forwarded(self):
        Upstream.seen.clear()
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)  # (run last: it closes the socket)
        self.addCleanup(srv.shutdown)
        cfg = copy.deepcopy(CFG)
        cfg['relay_providers'] = {'anthropic': {'upstream': 'http://127.0.0.1:%d' % srv.server_address[1]}}
        root = Path(tempfile.mkdtemp())
        s = relay.Relay(cfg, root, environ=ENV).open(3, 'builder', root).__enter__()
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(10)
        c.connect(s.path)
        c.sendall(b'{"op": "model", "provider": "anthropic"}\nGET /v1/models HTTP/1.1\r\n')
        time.sleep(0.3)  # the relay is reading headers
        s.__exit__(None, None, None)  # the run ends: its connections are cut mid-request
        time.sleep(0.3)
        c.close()
        self.assertEqual(Upstream.seen, [])
        # and a stream that simply ends without the blank line is refused, not taken as complete
        with relay.Relay(cfg, root, environ=ENV).open(3, 'builder', root) as s2:
            self.assertTrue(self.raw(s2, b'GET /v1/models HTTP/1.1\r\nX-A: 1\r\n').startswith(b'HTTP/1.1 403'))
        self.assertEqual(Upstream.seen, [])

    @needs_sockets
    def test_unknown_provider_gets_a_403(self):
        root = Path(tempfile.mkdtemp())
        with relay.Relay(copy.deepcopy(CFG), root, environ=ENV).open(3, 'builder', root) as s:
            port = relay_client.listen(b'{"op": "model", "provider": "evil"}\n', s.path)
            c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
            c.request('GET', '/')
            self.assertEqual(c.getresponse().status, 403)


AGENT = r"""
import json, os, subprocess, sys
from pathlib import Path
client = os.environ['CLIENT']
out = {'env': dict(os.environ), 'stdin': sys.stdin.read()}
out['whoami'] = subprocess.run([sys.executable, client, 'whoami'], capture_output=True, text=True).stdout
Path('app.py').write_text('x = 3\n')
subprocess.run(['git', 'commit', '-qam', 'build'], check=True)
out['push'] = subprocess.run([sys.executable, client, 'push'], capture_output=True, text=True).stdout
Path(os.environ['DUMP']).write_text(json.dumps(out))
"""


class LaunchTest(unittest.TestCase):
    """Done when: no token in the agent's environment or files; push goes through the runner socket."""

    @needs_sockets
    def test_agent_under_the_relay_has_no_token_and_pushes_through_the_socket(self):
        tmp, root = repo_with_origin()
        work = tmp / 'work'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        sh('git', '-C', str(work), 'config', 'user.email', 'kit@users.noreply.github.com')
        sh('git', '-C', str(work), 'config', 'user.name', 'Kit Test')
        script = tmp / 'agent.py'
        script.write_text(AGENT)
        dump = tmp / 'dump.json'
        cfg = copy.deepcopy(CFG)
        cfg['relay'] = True
        cfg['sandbox'] = {'model_access': 'relay'}  # the key route: placeholders and base URLs for the tool
        cfg['models']['secondary']['command'] = [sys.executable, str(script)]
        env = dict(ENV, CLIENT=str(relay.CLIENT), DUMP=str(dump))
        cfg['agent_env'] = list(cfg['agent_env']) + ['CLIENT', 'DUMP']
        rl = relay.Relay(cfg, root, environ=env, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, env):
            ok, log = relay.launcher(cfg, root, relay=rl)(cfg, 'builder', 'Build task 4.', work, root / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        out = json.loads(dump.read_text())
        self.assertEqual(json.loads(out['whoami'])['identity']['agent'], 'builder-4')
        self.assertTrue(json.loads(out['push'])['ok'], out['push'])
        self.assertEqual((out['env']['GIT_CONFIG_KEY_0'], out['env']['GIT_CONFIG_VALUE_0']), ('credential.helper', ''))
        self.assertIn('factory relay acts for you as bot-build', out['stdin'])
        self.assertEqual(out['env']['GIT_AUTHOR_NAME'], 'bot-build')
        self.assertEqual(out['env']['GIT_COMMITTER_EMAIL'], 'bot-build@users.noreply.github.com')
        head = sh('git', '-C', str(work), 'rev-parse', 'HEAD')
        self.assertEqual(sh('git', '--git-dir', str(tmp / 'origin.git'), 'rev-parse', 'refs/heads/task/4'), head)
        # no token or key anywhere the agent could read: its environment, its work directory, the socket directory
        dumped = json.dumps(out['env'])
        for secret in (GH_SECRET, MODEL_SECRET):
            self.assertNotIn(secret, dumped)
            for p in work.rglob('*'):
                if p.is_file():
                    self.assertNotIn(secret.encode(), p.read_bytes(), p)
        self.assertNotIn('GH_TOKEN', out['env'])
        self.assertEqual(out['env']['ANTHROPIC_API_KEY'], relay.PLACEHOLDER)
        self.assertTrue(out['env']['ANTHROPIC_BASE_URL'].startswith('http://127.0.0.1:'))
        self.assertIn('"op": "push"', log.read_text())

    @needs_sockets
    def test_a_runtime_declared_in_each_prompt_mode_gets_its_prompt_through_the_relay(self):
        """The documented way to add another tool works behind the relay: the prompt arrives intact whether the tool
        reads it from its input, an argument or a file, and the run's prompt file is private."""
        agent = (
            'import json, os, sys\n'
            'a = sys.argv[1:]\n'
            'inp = sys.stdin.read()\n'
            "if a[:1] == ['--prompt-file']:\n"
            "    got = open(a[1], encoding='utf-8').read(); mode = oct(os.stat(a[1]).st_mode & 0o777); path = a[1]\n"
            "elif a[:1] == ['--prompt']: got = a[1]; mode = ''; path = ''\n"
            "else: got = inp; mode = ''; path = ''\n"
            "out = {'got': got, 'mode': mode, 'stdin': inp, 'path': path}\n"
            "open(os.environ['DUMP'], 'w', encoding='utf-8').write(json.dumps(out))\n"
        )
        for mode, command in (
            ('stdin', []),
            ('arg', ['--prompt', '{prompt}']),
            ('file', ['--prompt-file', '{prompt_file}']),
        ):
            with self.subTest(mode=mode):
                tmp, root = repo_with_origin()
                work = tmp / 'work'
                sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
                script = tmp / 'agent.py'
                script.write_text(agent)
                dump = tmp / 'dump.txt'
                cfg = copy.deepcopy(CFG)
                cfg['relay'] = True
                cfg['sandbox'] = {'model_access': 'relay'}
                cfg['models']['secondary'] = dict(
                    cfg['models']['secondary'], runtime='command', command=[sys.executable, str(script)] + command,
                    prompt=mode,
                )  # fmt: skip
                env = dict(ENV, DUMP=str(dump))
                cfg['agent_env'] = list(cfg['agent_env']) + ['DUMP']
                rl = relay.Relay(cfg, root, environ=env, remote=str(tmp / 'origin.git'))
                with mock.patch.dict(os.environ, env):
                    ok, log = relay.launcher(cfg, root, relay=rl)(
                        cfg, 'builder', 'Build "task" 4.\n$HOME é', work, root / 'runs' / '4'
                    )
                self.assertTrue(ok, log.read_text())
                out = json.loads(dump.read_text(encoding='utf-8'))
                got = out['got']
                self.assertTrue(got.startswith('Build "task" 4.\n$HOME é'), got)
                self.assertIn('factory relay acts for you', got)
                self.assertEqual(out['mode'], '0o600' if mode == 'file' else '')
                self.assertEqual(out['stdin'], got if mode == 'stdin' else '')  # a tool that does not read it gets none
                if mode == 'file':
                    self.assertFalse(Path(out['path']).exists())  # the private copy does not stay after the run

    @needs_sockets
    def test_a_runtime_wired_by_a_flag_is_started_with_the_guards_hook_through_the_relay(self):
        """Without the flag a relayed Claude agent would start with no guard of the kit's."""
        tmp, root = repo_with_origin()
        work = tmp / 'work'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        script = tmp / 'agent.py'
        script.write_text(
            'import json, os, sys\nopen(os.environ["DUMP"], "w").write(json.dumps(sys.argv[1:]))\nsys.stdin.read()\n'
        )
        dump = tmp / 'dump.json'

        class Flagged(adapters.Adapter):
            name = 'test-flagged'
            default_command = [sys.executable, str(script)]
            hook_via = 'settings'

        adapters.register(Flagged)
        self.addCleanup(adapters.RUNTIMES.pop, 'test-flagged', None)
        cfg = copy.deepcopy(CFG)
        cfg['relay'] = True
        cfg['sandbox'] = {'model_access': 'relay'}
        cfg['models']['secondary'] = dict(
            cfg['models']['secondary'], runtime='test-flagged', command=[sys.executable, str(script)]
        )
        env = dict(ENV, DUMP=str(dump))
        cfg['agent_env'] = list(cfg['agent_env']) + ['DUMP']
        rl = relay.Relay(cfg, root, environ=env, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, env):
            ok, log = relay.launcher(cfg, root, relay=rl)(cfg, 'builder', 'Build.', work, root / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        argv = json.loads(dump.read_text())
        self.assertEqual(argv[0], '--settings', argv)
        self.assertIn('hooks', json.loads(argv[1]))

    @needs_sockets
    def test_the_prompt_file_does_not_stay_when_the_wrap_afterwards_fails(self):
        tmp, root = repo_with_origin()
        work = tmp / 'work'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        script = tmp / 'agent.py'
        script.write_text('import sys\nsys.stdin.read()\n')
        cfg = copy.deepcopy(CFG)
        cfg['relay'] = True
        cfg['sandbox'] = {'model_access': 'relay'}
        cfg['models']['secondary'] = dict(
            cfg['models']['secondary'], runtime='command', command=[sys.executable, str(script), '{prompt_file}'],
            prompt='file',
        )  # fmt: skip

        def wrap(argv, env, session, cwd, note, prompt_file=None):
            def done(_result):
                raise RuntimeError('the box could not be cleaned up')

            return argv, env, note, done

        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'))
        run = root / 'runs' / '4'
        with mock.patch.dict(os.environ, ENV), mock.patch('sfk.sandbox.require', lambda *a: None):
            with self.assertRaises(RuntimeError):
                relay.launcher(cfg, root, relay=rl, wrap=wrap)(cfg, 'builder', 'Build.', work, run)
        self.assertEqual(list(run.rglob('prompt.txt')), [])

    def test_card_comes_from_the_runners_log_directory(self):
        self.assertEqual(relay.card_of(Path('x/.factory/runs/12')), 12)
        with self.assertRaises(FactoryError):
            relay.card_of(Path('x/other'))

    def test_enabled_and_doctor_line(self):
        self.assertFalse(relay.enabled(CFG))
        self.assertIn('Agents keep their GitHub token', relay.status_line(CFG))
        on = dict(CFG, relay=True)
        self.assertTrue(relay.enabled(on))
        self.assertIn('not a wall', relay.status_line(on))
        # a sandbox runtime turns the relay on: the runner then always launches through the sandbox adapter
        self.assertTrue(relay.enabled(dict(CFG, sandbox={'runtime': 'docker'})))
        self.assertIn('in the sandbox', relay.status_line(dict(CFG, sandbox={'runtime': 'docker'})))

    def test_every_configured_credential_is_kept_out_whatever_its_name(self):
        cfg = copy.deepcopy(CFG)
        cfg['sandbox'] = {'model_access': 'relay'}
        cfg['tokens'] = dict(cfg['tokens'], builder='BUILD_SECRET')
        cfg['agent_env'] = list(cfg['agent_env']) + ['BUILD_SECRET', 'OPENAI_API_KEY', 'FACTORY_DATABASE_URL']
        env = {'BUILD_SECRET': GH_SECRET, 'OPENAI_API_KEY': 'sk-' + 'o' * 40, 'FACTORY_DATABASE_URL': 'postgres://x'}
        with mock.patch.dict(os.environ, env):
            got = relay.agent_env(cfg, '/s')
        self.assertNotIn('BUILD_SECRET', got)
        self.assertNotIn('FACTORY_DATABASE_URL', got)
        self.assertEqual(got['OPENAI_API_KEY'], relay.PLACEHOLDER)
        self.assertNotIn(GH_SECRET, json.dumps(got))

    def test_a_service_secret_listed_for_agents_is_kept_out_of_the_relay_environment(self):
        cfg = copy.deepcopy(CFG)
        cfg['services'] = [{'name': 'aws', 'secret': 'AWS_PROD_KEY'}]
        cfg['agent_env'] = list(cfg['agent_env']) + ['AWS_PROD_KEY', 'SOME_OTHER_VAR']
        with mock.patch.dict(os.environ, {'AWS_PROD_KEY': 'svc-' + 'v' * 20, 'SOME_OTHER_VAR': 'kept'}):
            got = relay.agent_env(cfg, '/s')
        self.assertNotIn('AWS_PROD_KEY', got)
        self.assertEqual(got['SOME_OTHER_VAR'], 'kept')


if __name__ == '__main__':
    unittest.main()


@needs_sockets
class ModelListTest(unittest.TestCase):
    """The held key signs only the requests the model tools make."""

    def go(self, requests, extra=b''):
        Upstream.seen.clear()
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        cfg = copy.deepcopy(CFG)
        cfg['relay_providers'] = {'anthropic': {'upstream': 'http://127.0.0.1:%d' % srv.server_address[1]}}
        root = Path(tempfile.mkdtemp())
        out = []
        with relay.Relay(cfg, root, environ=ENV).open(3, 'builder', root) as s:
            for r in requests:
                out.append(ModelCallTest().raw(s, r + b' HTTP/1.1\r\nContent-Length: 2\r\n' + extra + b'\r\n{}'))
            calls = list(s.calls)
        return out, calls

    def test_other_methods_and_paths_are_refused_and_never_sent_upstream(self):
        bad = [b'DELETE /v1/files/file_123', b'GET /v1/organizations/api_keys', b'POST /v1/files', b'GET /v1/messages']
        bad += [b'POST /v1/messages/batches', b'POST /v1/messages/../files', b'POST /v1/messages%2f..%2ffiles']
        out, calls = self.go(bad)
        self.assertTrue(all(o.startswith(b'HTTP/1.1 403') for o in out), out)
        self.assertEqual(Upstream.seen, [])
        said = [c['why'] for c in calls if c['op'] == 'model-refused']
        self.assertEqual(len(said), len(bad))
        self.assertIn('DELETE /v1/files/file_123', said[0])  # logged by method and path
        self.assertNotIn(MODEL_SECRET, json.dumps(calls))

    def test_a_message_and_a_token_count_still_pass_with_the_key_and_the_query_is_kept(self):
        out, _ = self.go([b'POST /v1/messages?beta=true', b'POST /v1/messages/count_tokens'])
        self.assertTrue(all(o.startswith(b'HTTP/1.1 200') for o in out), out)
        self.assertEqual([p for p, _, _ in Upstream.seen], ['/v1/messages?beta=true', '/v1/messages/count_tokens'])
        self.assertEqual(Upstream.seen[0][1]['x-api-key'], MODEL_SECRET)

    def test_only_the_listed_request_headers_are_forwarded_and_the_others_are_named_once_in_the_log(self):
        named = ['X-HTTP-Method-Override', 'X-Method-Override', 'X-Original-URL', 'X-Rewrite-URL', 'Forwarded', 'Via']
        named += ['X-Real-IP', 'X-Forwarded-For', 'OpenAI-Organization', 'X-Http-Method']
        extra = ''.join('%s: secret-value\r\n' % n for n in named)
        extra += 'anthropic-version: 2023-06-01\r\nx-stainless-lang: python\r\nUser-Agent: tool\r\n'
        out, calls = self.go([b'POST /v1/messages', b'POST /v1/messages'], extra=extra.encode())
        self.assertTrue(all(o.startswith(b'HTTP/1.1 200') for o in out), out)
        sent = {k.lower() for k in Upstream.seen[-1][1]}
        self.assertEqual(sent & {n.lower() for n in named}, set())
        self.assertLessEqual({'anthropic-version', 'x-stainless-lang', 'user-agent'}, sent)
        said = [c['header'] for c in calls if c['op'] == 'model-dropped']
        self.assertEqual(sorted(said), sorted(n.lower() for n in named))  # each name once, though sent twice
        self.assertNotIn('secret-value', json.dumps(calls))

    def test_a_model_by_id_takes_one_more_path_part_and_no_more(self):
        out, _ = self.go([b'GET /v1/models/claude-x', b'GET /v1/models/claude-x/extra', b'GET /v1/models/'])
        self.assertTrue(out[0].startswith(b'HTTP/1.1 200'), out[0][:40])
        self.assertTrue(out[1].startswith(b'HTTP/1.1 403') and out[2].startswith(b'HTTP/1.1 403'))
        self.assertEqual([p for p, _, _ in Upstream.seen], ['/v1/models/claude-x'])
