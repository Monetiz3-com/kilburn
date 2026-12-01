#!/usr/bin/env python3
"""The agent's side of the factory relay. Standard library only and importing nothing from the kit: the
sandbox mounts this one file into the agent's container, never the kit.

  relay_client.py whoami
  relay_client.py push
  relay_client.py pr --title TITLE --body-file FILE
  relay_client.py review --pr N --head SHA --event APPROVE|REQUEST_CHANGES|COMMENT --body-file FILE
  relay_client.py api PATH [--accept TYPE]
  relay_client.py run -- COMMAND [ARGS...]   start the model CLI with loopback listeners for its provider calls

The socket is $FACTORY_RELAY. The relay decides who the caller is from the socket it was given; nothing sent here
can change that."""

import argparse
import json
import os
import socket
import subprocess
import sys
import threading


def _connect(path=None):
    path = path or os.environ.get('FACTORY_RELAY')
    if not path:
        sys.exit('relay_client: FACTORY_RELAY is not set')
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(path)
    return s


def call(req):
    s = _connect()
    try:
        s.sendall((json.dumps(req) + '\n').encode())
        buf = b''
        while not buf.endswith(b'\n'):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    finally:
        s.close()
    return json.loads(buf or b'{}')


def _pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s, how in ((dst, socket.SHUT_WR), (src, socket.SHUT_RD)):
            try:
                s.shutdown(how)
            except OSError:
                pass


def splice(a, b):
    """Copy both ways until both sides finish, then close both."""
    t = threading.Thread(target=_pipe, args=(b, a), daemon=True)
    t.start()
    _pipe(a, b)
    t.join()
    a.close()
    b.close()


def serve(listener, first_line, path):
    """Accept loopback connections; each one becomes a relay connection that starts with `first_line`."""
    while True:
        try:
            conn, _ = listener.accept()
        except OSError:
            return

        def one(conn=conn):
            try:
                up = _connect(path)
                up.sendall(first_line)
            except OSError:
                conn.close()
                return
            splice(conn, up)

        threading.Thread(target=one, daemon=True).start()


def listen(first_line, path=None):
    path = path or os.environ.get('FACTORY_RELAY')
    if not path:
        sys.exit('relay_client: FACTORY_RELAY is not set')
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    s.listen(64)
    threading.Thread(target=serve, args=(s, first_line, path), daemon=True).start()
    return s.getsockname()[1]


def run(cmd):
    """Point each model provider's base URL at a loopback listener that forwards to the relay, then run `cmd`."""
    env = dict(os.environ)
    models = json.loads(env.get('FACTORY_RELAY_MODELS') or '{}')
    for name, m in models.items():
        port = listen((json.dumps({'op': 'model', 'provider': name}) + '\n').encode())
        env[m['env']] = 'http://127.0.0.1:%d%s' % (port, m.get('path', ''))
    if env.get('FACTORY_RELAY_PROXY'):  # in the sandbox: HTTPS goes out only through the relay's allowlist
        port = listen(b'')
        for k in ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'):
            env[k] = 'http://127.0.0.1:%d' % port
        env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    if env.get('HOME') and not os.path.isdir(env['HOME']):
        os.makedirs(env['HOME'], exist_ok=True)
    return subprocess.call(cmd, env=env)


def main(argv=None):
    p = argparse.ArgumentParser(prog='relay_client.py')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('whoami')
    sub.add_parser('push')
    s = sub.add_parser('pr')
    s.add_argument('--title', required=True)
    s.add_argument('--body-file', required=True)
    s = sub.add_parser('review')
    s.add_argument('--pr', type=int, required=True)
    s.add_argument('--head', required=True)
    s.add_argument('--event', required=True)
    s.add_argument('--body-file', required=True)
    s = sub.add_parser('api')
    s.add_argument('path')
    s.add_argument('--accept')
    s = sub.add_parser('run')
    s.add_argument('args', nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    if a.cmd == 'run':
        cmd = a.args[1:] if a.args[:1] == ['--'] else a.args
        return run(cmd)
    if a.cmd == 'pr':
        req = {'op': 'pr', 'title': a.title, 'body': open(a.body_file).read()}
    elif a.cmd == 'review':
        body = open(a.body_file).read()
        req = {'op': 'review', 'pr': a.pr, 'commit_id': a.head, 'event': a.event, 'body': body}
    elif a.cmd == 'api':
        req = {'op': 'api', 'path': a.path, 'accept': a.accept}
    else:
        req = {'op': a.cmd}
    res = call(req)
    if a.cmd == 'api' and res.get('ok'):
        sys.stdout.write(res.get('body', ''))
    else:
        print(json.dumps(res, indent=2))
    return 0 if res.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
