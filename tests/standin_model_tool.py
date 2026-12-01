#!/usr/bin/env python3
"""A stand-in for a model tool's one request: `--model NAME` picks how it answers (ok, refuse, chat, slow, nokey)."""

import os
import sys
import time

KEYS = (  # whatever could bill an account other than the subscription
    'ANTHROPIC_API_KEY',
    'ANTHROPIC_AUTH_TOKEN',
    'OPENAI_API_KEY',
    'CODEX_API_KEY',
    'AWS_SECRET_ACCESS_KEY',
    'CLAUDE_CODE_USE_BEDROCK',
    'ANTHROPIC_BASE_URL',
    'GOOGLE_APPLICATION_CREDENTIALS',
)
name = sys.argv[sys.argv.index('--model') + 1]
sys.stdin.read()
if name == 'ok':
    print('ok.')
elif name == 'refuse':
    print('model not available on your plan', file=sys.stderr)
    sys.exit(1)
elif name == 'chat':
    print('Sure! I would be happy to help you with that today.')
elif name == 'slow':
    time.sleep(30)
elif name == 'signedout':
    print('Please run /login', file=sys.stderr)
    sys.exit(1)
elif name == 'nokey':
    bad = [k for k in KEYS if os.environ.get(k)]
    print('key seen' if bad else 'ok')
