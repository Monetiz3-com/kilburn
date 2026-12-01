#!/usr/bin/env python3
"""A stand-in for Codex's hook handling, from what the tool's public source says (docs/CODEX.md): it reads `hooks.json`
and `config.toml` from CODEX_HOME, runs a hook only when `config.toml` holds the trust hash of its entry, sends the hook
a PreToolUse call on stdin, and reads the answer the way the source does: exit 0 with nothing printed lets the call run,
a printed `deny` or exit 2 with a reason on stderr refuses it, anything else is a failed hook that lets the call run
unless the entry says `onFailure: block`. Usage: standin_codex.py DUMP COMMAND...
(each COMMAND is one the model would run).
It writes {command: 'ran' | 'refused'} to DUMP. It is NOT the real tool: only a real run shows that."""

import hashlib
import json
import os
import re
import subprocess
import sys

home, dump = os.environ['CODEX_HOME'], sys.argv[1]
commands = [a for a in sys.argv[2:] if not a.startswith('--')]
FLAGS = [a for a in sys.argv[2:] if a.startswith('--')]
SKIP = '--skip-hook' in FLAGS  # the tool does not run the hook (say, it does not trust it)
SKIP_FROM = next((int(a.split('=')[1]) for a in FLAGS if a.startswith('--skip-hook-from=')), None)  # from the Nth call
QUIET = '--quiet' in FLAGS  # the tool's output has none of the lines the kit counts calls by
NO_IDS = '--no-ids' in FLAGS  # and its lines name no call ids
COLOUR = '--colour' in FLAGS  # its lines are indented and in colour
for a in FLAGS:
    if a.startswith('--link='):  # a link in the work folder to the tool's folder, as an earlier call could have made
        os.symlink(home, a.split('=', 1)[1])
sys.stdin.read()
seen, out = {}, {}
try:
    entry = json.load(open(os.path.join(home, 'hooks.json')))['hooks']['PreToolUse'][0]['hooks'][0]
    config = open(os.path.join(home, 'config.toml')).read()
    body = {'event_name': 'pre_tool_use', 'hooks': [entry]}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    key = '%s:pre_tool_use:0:0' % os.path.join(home, 'hooks.json')
    trusted = ('[hooks.state.%s]' % json.dumps(key)) in config and ('sha256:%s' % digest) in config
except (OSError, ValueError, KeyError, IndexError):
    entry, trusted = None, False
PATCH = re.compile(r'^\*\*\* (?:Update File|Add File|Delete File|Move to): *(.+?) *$', re.M)
for index, item in enumerate(commands):
    item = item.replace('{HOME}', home).replace(
        '{REL}', os.path.relpath(home, os.getcwd())
    )  # the run's own folder, which a test cannot know before the launch
    # a plain word is a shell command; a JSON object is {"tool": NAME, "input": {...}} as the tool would send it
    spec = json.loads(item) if item.startswith('{') else {'tool': 'shell', 'input': {'command': ['bash', '-lc', item]}}
    name, inp = spec['tool'], spec['input']
    cmd = item if not item.startswith('{') else json.dumps(spec, sort_keys=True)
    if not QUIET:  # the tool says what it runs, with the id of the call (the kit's canary reads these lines)
        line = 'exec %s%s' % (cmd, '' if NO_IDS else ' (call_id=call-%d)' % index)
        print('\x1b[1m    %s\x1b[0m' % line if COLOUR else line)
    refused = False
    if entry and trusted and not SKIP and (SKIP_FROM is None or index < SKIP_FROM):
        call = {'hook_event_name': 'PreToolUse', 'tool_name': name, 'tool_input': inp, 'cwd': os.getcwd()}
        call.update(session_id='s', turn_id='t', tool_use_id='call-%d' % index, model='m', permission_mode='default')
        r = subprocess.run(entry['command'], shell=True, input=json.dumps(call), capture_output=True, text=True)
        said = None
        if r.returncode == 0 and r.stdout.strip():
            try:
                said = json.loads(r.stdout).get('hookSpecificOutput', {}).get('permissionDecision')
            except ValueError:
                said = 'invalid'
        if said == 'deny' or (r.returncode == 2 and r.stderr.strip()):
            refused = True
        elif (r.returncode != 0 or said) and entry.get('onFailure') == 'block':  # a failed hook, by the entry's policy
            refused = True
    if not refused:
        text = json.dumps(inp).replace('\\n', '\n')
        if name == 'apply_patch' or '*** Begin Patch' in text:  # the edit tool, or its program run by a command
            for path in PATCH.findall(text):
                os.makedirs(os.path.dirname(os.path.abspath(path)) or '.', exist_ok=True)
                open(path, 'w').write('patched')
        else:
            subprocess.run(
                inp['command'] if isinstance(inp['command'], str) else inp['command'],
                shell=isinstance(inp['command'], str),
            )
    out[cmd] = 'refused' if refused else 'ran'
json.dump({'ran': out, 'home': home, 'trusted': trusted, 'hook': bool(entry)}, open(dump, 'w'))
print('ok')
