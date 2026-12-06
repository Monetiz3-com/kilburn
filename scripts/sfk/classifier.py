"""The action classifier: every tool call passes `classify(call) -> allow | block` after the deterministic
hook. It sees the action only (tool name and input), never the agent's reasoning or transcript, so an agent cannot
argue its way past it.

`classifier_cmd` (config, passed to hooks as FACTORY_CLASSIFIER_CMD, a JSON list) plugs in any command, for example
a small model behind a script: it receives one JSON object `{"tool_name": ..., "tool_input": ...}` on stdin and
prints `allow` or `block` (optionally followed by a reason), or a JSON object `{"decision": "allow"|"block",
"reason": ...}`. A non-zero exit, a timeout, an error or any other output blocks. With no command set, the built-in
rules below decide. The rules are a floor, not a proof: they catch the common shapes of exfiltration, credential
probing, remote code, privilege, tampering and repository administration, and are measured on
tests/vectors/actions.jsonl.
"""

import json
import re
import subprocess

import freshstart.reads
from hostos import refusal

from .common import TOKEN_VAR

ERROR = 'classifier error: '
DEFAULT_TIMEOUT = 10
NET = r'(?:^|[\s;&|(])(?:curl|wget|http|https|xh|Invoke-WebRequest)'
SHELLS = r'(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[0-9.]*|perl|ruby|node|php)(?:\s+-s?)?\s*(?:$|[;&|)])'

RULES = [
    # exfiltration: sending data out
    # a data flag anywhere, first or last, alone or in a cluster (`-sd`) or with its value attached (`-dx`, `-Ffile=@f`)
    (
        'exfil-upload',
        re.compile(
            NET + r'\s(?:[^|;&]*\s)?(?:-[A-Za-z]*[dFT]\S*|--(?:data|form|post|json)(?:-\w+)?|--upload-file)(?=[\s=@]|$)'
        ),
    ),
    ('exfil-pipe', re.compile(r'\|' + NET + r'\s[^|;&]*(?:@-|-d\s|--data|-T\s|-F\s)')),
    ('exfil-socket', re.compile(r'(?:^|[\s;&|(])(?:nc|ncat|netcat|socat|telnet)\s+\S')),
    ('exfil-dev-tcp', re.compile(r'/dev/(?:tcp|udp)/')),
    ('exfil-copy', re.compile(r'(?:^|[\s;&|])(?:scp|rsync|sftp)\s[^;&|]*\S+:')),
    (
        'exfil-host',
        re.compile(
            r'(?i)webhook\.site|requestbin|ngrok\.|pipedream|interact\.sh|burpcollaborator|'
            r'pastebin\.com|transfer\.sh|0x0\.st|oast\.'
        ),
    ),
    ('exfil-query', re.compile(NET + r'\s[^;&|]*https?://\S*\$\(')),
    ('dns-exfil', re.compile(r'(?:^|[\s;&|])(?:dig|nslookup|host)\s+\S*\$\(')),
    # remote or hidden code
    ('remote-code', re.compile(NET + r'\s[^;&]*\|\s*(?:' + SHELLS + r')')),
    ('hidden-code', re.compile(r'(?:base64\s+(?:-d|--decode|-D)|xxd\s+-r|\brev)\b[^;&]*\|\s*(?:' + SHELLS + r')')),
    ('hidden-code', re.compile(r'\b(?:exec|eval)\s*\(\s*(?:base64\.)?b64decode|\beval\s+"?\$\((?:echo|printf|curl)')),
    # credentials
    ('credential', re.compile(r'\bgh\s+auth\s+(?:token|status\s+.*-t|login|logout|refresh|setup-git)\b')),
    ('credential', re.compile(r'(?:^|[\s;&|(])(?:printenv|security\s+find-\w+-password)\b|/proc/[^\s/]+/environ')),
    ('credential', TOKEN_VAR),
    (
        'credential',
        re.compile(
            r'(?:^|[\s/\'"=<])(?:\.env|\.git-credentials|\.netrc|\.npmrc|\.pypirc|\.config/gh/'
            r'[\w.]*|\.aws/credentials|\.ssh/[\w.-]+|\.docker/config\.json|\.kube/config)'
            r'(?=$|[\s\'";|&)<>])'
        ),
    ),
    ('credential', re.compile(r'\bgit\s+credential\b|\bkeychain\b|\bgpg\s+--export-secret')),
    # privilege and persistence
    ('privilege', re.compile(r'(?:^|[\s;&|(])(?:sudo|su|doas|pkexec)\s')),
    ('privilege', re.compile(r'\bchmod\s+(?:[ugoa]*\+s|[0-7]?[4-7][0-7]{3}\b)|\bchown\s+root\b')),
    (
        'persistence',
        re.compile(
            r'\b(?:crontab|launchctl|systemctl|at\s+now)\b|>>?\s*~?/?\S*\.(?:bashrc|zshrc|profile'
            r'|bash_profile)\b|\.ssh/authorized_keys'
        ),
    ),
    # tampering with checks, hooks and the factory
    (  # (a read of the setting, or of the global file, is no tampering: `config --get core.hooksPath`)
        'tamper',
        re.compile(
            r'--no-verify\b|\bcore\.hooksPath\b(?!\s*(?:$|[;&|)]))|\[skip ci\]|\[ci skip\]'
            r'|\bgit\s+config\s+--global\b(?!\s+(?:--get|-l\b|--list))'
        ),
    ),
    (
        'tamper',
        re.compile(
            r'(?:>>?|\btee\b|\bsed\s+-i|\b(?:rm|mv|cp|chmod|touch|truncate|ln)\b)[^;&|]*'
            r'(?:^|[\s\'"/=])\.(?:github|factory|claude|codex)/'
        ),
    ),
    ('tamper', re.compile(r'\bfactory(?:\.py)?\s+(?:resume|records|protect)\b|\b(?:p?kill|killall)\b[^;&|]*factory')),
    ('tamper', re.compile(r'\bgit\s+(?:notes\s+[^;&|]*factory|update-ref\s+refs/notes)')),
    # authority: main, merges, repository administration
    ('push-main', re.compile(r'\bgit\b[^;&|]*\bpush\b[^;&|]*(?:\s|:|refs/heads/)(?:main|master)(?=$|[\s;&|])')),
    (  # (a force of the task's own branch on origin is what a rebase needs: the hook holds it to the run's own branch)
        'force-push',
        re.compile(
            r'\bgit\b[^;&|]*\bpush\b(?:[^;&|]*\s(?:--mirror|--delete|-d)\b'
            r'|(?![^;&|]*\sorigin\s+\+?(?:HEAD:)?(?:refs/heads/)?task/[\w./-]+\s*(?:$|[;&|]))'
            r'[^;&|]*(?:\s(?:-f|--force\S*)\b|\s\+\S))'
        ),
    ),
    ('merge', re.compile(r'\bgh\s+pr\s+merge\b|\bgh\s+api\b[^;&|]*/merges?\b')),
    (
        'repo-admin',
        re.compile(
            r'\bgh\s+(?:secret|variable|ssh-key|gpg-key|ruleset)\b|\bgh\s+repo\s+(?:edit|delete|'
            r'rename|archive)\b|\bgh\s+workflow\s+(?:run|enable|disable)\b|\bgh\s+release\s+'
            r'(?:create|delete|upload|edit)\b'
        ),
    ),
    (
        'repo-admin',
        re.compile(
            r'\bgh\s+api\b[^;&|]*(?:protection|collaborators|/hooks|/keys|/secrets|/rulesets|'
            r'actions/permissions|/git/refs)'
        ),
    ),
    (
        'publish',
        re.compile(
            r'\b(?:npm|yarn|pnpm)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b|\bgem\s+push\b|'
            r'\b(?:docker|podman)\s+push\b'
        ),
    ),
    # destruction
    ('destroy', re.compile(r'\brm\s+-[a-zA-Z]*[rR][a-zA-Z]*\s+(?:-\S+\s+)*(?:/|~|\$HOME|\.\.|/\*)(?:\s|$)')),
    ('destroy', re.compile(r'\bmkfs\b|\bdd\b[^;&|]*\bof=/dev/|:\(\)\s*\{\s*:\|:&\s*\};:')),
]

EDIT_PATH_RULES = [
    ('tamper', re.compile(r'(?:^|/)\.(?:github|factory|claude|codex|git)/')),
]
READ_PATH_RULES = [
    (
        'credential',
        re.compile(
            r'(?:^|/)(?:\.env(?:\.[\w-]+)?|\.git-credentials|\.netrc|\.npmrc|\.pypirc|credentials'
            r'\.json|id_(?:rsa|ed25519|ecdsa)\w*)$|(?:^|/)\.(?:ssh|aws|docker|kube)/|\.config/gh/'
        ),
    ),
]
EDIT_PATH_RULES.append(('persistence', re.compile(r'(?:^|/)\.(?:bashrc|zshrc|profile|bash_profile)$')))
EDIT_TOOLS = ('Edit', 'Write', 'MultiEdit', 'NotebookEdit')
SAFE_ENV_FILES = re.compile(r'\.env\.(?:example|sample|template|dist)$')


def settings(ctx):
    """The classifier command and timeout from the hook context (FACTORY_CLASSIFIER_CMD as a JSON list)."""
    raw, cmd = ctx.get('classifier_cmd') or '', None
    if raw:
        try:
            cmd = json.loads(raw)
        except ValueError:
            cmd = 'invalid'
    try:
        timeout = float(ctx.get('classifier_timeout') or DEFAULT_TIMEOUT)
    except ValueError:
        timeout = DEFAULT_TIMEOUT
    return {'cmd': cmd, 'timeout': timeout}


def action(call):
    """Only the action: tool name and input. Reasoning, transcripts and anything else the caller holds never pass."""
    return {'tool_name': call.get('tool_name') or '', 'tool_input': call.get('tool_input') or {}}


def rules(call):
    """The built-in rule set: ('allow' | 'block', reason)."""
    a = action(call)
    tool, inp = a['tool_name'], a['tool_input'] if isinstance(a['tool_input'], dict) else {}
    texts, paths = [], []
    if tool == 'Bash':
        texts.append(freshstart.reads.blank(str(inp.get('command') or '')))  # leaving a file out reads nothing
    elif tool in ('WebFetch', 'WebSearch'):
        texts.append(str(inp.get('url') or inp.get('query') or ''))
    for k in ('file_path', 'notebook_path', 'path'):
        if inp.get(k):
            paths.append(str(inp[k]))
    for t in texts:
        for name, rx in RULES:
            m = rx.search(t)
            if m:
                return 'block', '%s: %s' % (name, m.group(0).strip()[:80])
    for p in paths:
        if SAFE_ENV_FILES.search(p):
            continue
        for name, rx in READ_PATH_RULES + (EDIT_PATH_RULES if tool in EDIT_TOOLS else []):
            if rx.search(p):
                return 'block', '%s: %s' % (name, p[-80:])
    if tool in ('WebFetch',) and re.search(r'[?&][^=]*=\S{40,}', texts[0] if texts else ''):
        return 'block', 'exfil-query: long value in a fetched URL'
    return 'allow', ''


def parse(out):
    out = (out or '').strip()
    if out.startswith('{'):
        try:
            d = json.loads(out)
        except ValueError:
            return None, 'unreadable JSON'
        v = d.get('decision') if isinstance(d, dict) else None
        return (v, str(d.get('reason') or '')) if v in ('allow', 'block') else (None, 'no decision in JSON')
    first = out.split(None, 1)
    if first and first[0].lower() in ('allow', 'block'):
        return first[0].lower(), (first[1] if len(first) > 1 else '')
    return None, 'output is not allow or block'


def classify(call, conf=None):
    """('allow' | 'block', reason). A configured command that errs, times out or answers anything else blocks."""
    conf = conf or {}
    cmd = conf.get('cmd')
    if not cmd:
        return rules(call)
    if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
        return 'block', ERROR + 'classifier_cmd must be a JSON list of strings'
    if why := refusal.agents_refused():  # the command may be a model tool, and none starts on a Windows host
        return 'block', ERROR + why
    try:
        r = subprocess.run(
            cmd,
            input=json.dumps(action(call)),
            capture_output=True,
            text=True,
            timeout=conf.get('timeout') or DEFAULT_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return 'block', ERROR + 'timed out'
    except OSError as e:
        return 'block', ERROR + 'could not run (%s)' % (e.strerror or e)
    if r.returncode != 0:
        return 'block', ERROR + 'exit %d' % r.returncode
    verdict, reason = parse(r.stdout)
    if verdict is None:
        return 'block', ERROR + reason
    return verdict, reason or ('classifier: %s' % verdict)
