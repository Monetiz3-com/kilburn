#!/usr/bin/env python3
"""A stand-in for a container runtime's `run`: it starts no box. It runs the tool's pre-tool hook the way the box would,
once for each call in the spec file (argument one), with the box's folders mapped to where the launcher mounted them
(`-v HOST:BOX`): a box folder that is not mounted is the box's own, thrown away at the end, as its temporary file system
is. The relay's socket is the one the launcher mounted, so a halt reaches the real relay. For the second tool it prints
a line for each call, as the tool's output would. Not the real tool and not a real box: only a real run shows those."""

import json
import os
import shutil
import subprocess
import sys
import tempfile

spec, args = json.load(open(sys.argv[1])), sys.argv[2:]
if args[:1] == ['version']:
    print('27.3.1')
if args[:1] != ['run']:
    sys.exit(0)
mounts = {}
for i, a in enumerate(args):
    if a == '-v':
        host, box = args[i + 1].split(':')[:2]
        mounts[box] = host
sys.stdin.read()
scratch = tempfile.mkdtemp()  # the box's own temporary file system


def m(box):
    for dst in sorted(mounts, key=len, reverse=True):
        if box == dst or box.startswith(dst + '/'):
            return mounts[dst] + box[len(dst) :]
    return os.path.join(scratch, box.strip('/').replace('/', '_'))


env = dict(os.environ)
for i, a in enumerate(args):
    if a == '-e' and '=' in args[i + 1]:
        env[args[i + 1].split('=', 1)[0]] = args[i + 1].split('=', 1)[1]
env.update(
    FACTORY_WORKTREE=m('/work'),
    FACTORY_RUN_DIR=m('/tmp/run'),
    FACTORY_KIT=os.path.dirname(m('/kit/scripts')),
    FACTORY_RELAY=m('/run/factory/relay.sock'),
    FACTORY_TASK_PATHS='src/**',
)
os.makedirs(env['FACTORY_RUN_DIR'], exist_ok=True)
scripts = m('/kit/scripts')
if spec['tool'] == 'claude':
    hook = [sys.executable, '-I', scripts + '/hooks/pretool']
else:
    env['CODEX_HOME'] = m('/signin')
    hook = [sys.executable, '-I', scripts + '/freshstart/codexhook.py', m('/signin')]
for n, call in enumerate(spec['calls']):
    call = dict(call, cwd=m('/work'), tool_use_id='call-%d' % n, hook_event_name='PreToolUse')
    if spec['tool'] == 'codex':
        print('exec %s (call_id=call-%d)' % (json.dumps(call['tool_input']), n))
    r = subprocess.run(hook, input=json.dumps(call), capture_output=True, text=True, env=env)
    print('call-%d exit %d %s' % (n, r.returncode, (r.stdout + r.stderr).strip()[:120]))
shutil.rmtree(scratch, ignore_errors=True)
