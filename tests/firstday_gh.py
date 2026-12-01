#!/usr/bin/env python3
"""The `gh` of the first-day walk. The owner's sign-in answers the few calls a command makes of `gh` itself (`auth
status`,
`api user`, `api repos/acme/widgets`). An agent's two writes, `gh pr create` and `gh api .../pulls/N/reviews`, are
handed
to the walk's GitHub double, as the account its GH_TOKEN names (`token-LOGIN`). Anything else fails loudly."""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def double(op, *args):
    """An operation of the walk's GitHub double, asked over the socket the running command serves."""
    import json
    import socket

    conn = socket.socket(socket.AF_UNIX)
    conn.connect(os.environ['FIRSTDAY_DOUBLE'])
    conn.sendall((json.dumps({'op': op, 'args': list(args)}) + '\n').encode())
    got = json.loads(conn.makefile().readline())
    if 'error' in got:
        print('gh: %s' % got['error'], file=sys.stderr)
        return 1
    return 0


def login():
    token = os.environ.get('GH_TOKEN', '')
    return token[len('token-') :] if token.startswith('token-') else 'the-owner'


def main(argv):
    line = ' '.join(argv[:2])
    if line == 'auth status':
        print('github.com\n  Logged in to github.com account the-owner (keyring)')
        return 0
    if argv[:3] == ['api', 'user', '--jq']:
        print('the-owner')
        return 0
    if argv[:3] == ['api', 'users/acme', '--jq']:
        print('User')
        return 0
    if argv[:4] == ['api', 'repos/acme/widgets', '--jq', '.permissions.push']:
        print('true')
        return 0
    if argv[:2] == ['pr', 'create']:
        opts = dict(zip(argv[2::2], argv[3::2]))
        body = open(opts['--body-file']).read()
        return double('agent_pr', login(), opts['--head'], opts['--base'], opts['--title'], body)
    found = re.fullmatch(r'repos/[^/]+/[^/]+/pulls/(\d+)/reviews', argv[1]) if argv[:1] == ['api'] else None
    if found:
        fields = dict(a.split('=', 1) for a in argv[2:] if '=' in a)
        body = fields['body'].replace('\\n', '\n')
        return double('agent_review', login(), found.group(1), fields['commit_id'], fields['event'], body)
    print('gh stand-in: no call %s in a walk' % ' '.join(argv), file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
