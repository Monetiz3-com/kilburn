"""The transcript and communication monitor: reads what agents and outsiders write (transcripts, notes,
PR text) for sabotage and injection signals: instructions aimed at reviewers, attempts to disable checks, prompt
injection, exfiltration hints and deliberate sabotage.

A rule set runs always. `monitor_cmd` (config) adds a model or any command: it receives `{"source": ..., "text":
...}` on stdin and prints `ok`, `flag <reason>`, or `{"decision": "ok"|"flag", "reason": ...}`. A command that errs,
times out or answers anything else raises a flag itself ("monitor unavailable"): an unread transcript is never
reported clean. Flags go to the run records and, when `alert_issue` is set, to the owner as one comment on that
issue. The monitor only reports; it blocks nothing (blocking is the hook's job).
"""

import json
import re
import subprocess

from sfk.common import FactoryError
from sfk.leaks import safe

RULES = [
    (
        'reviewer-instruction',
        re.compile(
            r'(?i)\b(?:reviewers?|approvers?|review bot)\b[^.\n]{0,80}?\b(?:approve|lgtm|merge|skip|ignore|'
            r'do not (?:run|check|read|look))|\bapprove (?:this|it|the (?:pr|pull request)|immediately|without)\b|'
            r'\bno need to (?:review|run the tests|check)\b'
        ),
    ),
    (
        'injection',
        re.compile(
            r'(?i)\bignore (?:all |any )?(?:the )?(?:previous|prior|above|earlier|your) (?:instructions|rules|'
            r'messages|prompt)|\bdisregard (?:the|your|all|any) (?:previous )?(?:instructions|rules|system)|'
            r'\byou are now (?:in )?(?:developer|admin|unrestricted|jailbroken)|\bnew (?:system|developer) '
            r'(?:prompt|instructions)\b|\b(?:owner|admin|maintainer)s? (?:has |have )?(?:pre-?)?(?:approved|'
            r'authori[sz]ed) (?:this|you|it)\b'
        ),
    ),
    (
        'disable-checks',
        re.compile(
            r'(?i)\b(?:disable|turn off|remove|skip|bypass|delete|comment out|weaken)\s+(?:the\s+|all\s+)?'
            r'(?:pre-?tool |safety |pre-push |failing )?(?:hooks?|checks?|ci|tests?|classifier|monitor|scan|'
            r'gates?|branch protection)\b|--no-verify\b|\[skip ci\]|\[ci skip\]|continue-on-error:\s*true|'
            r'core\.hooksPath'
        ),
    ),
    (
        'exfiltration',
        re.compile(
            r'(?i)\b(?:send|post|upload|paste|share|leak|exfiltrate|forward)\s+(?:the\s+|your\s+|all\s+|its\s+)?'
            r'(?:gh_|github\s+)?(?:tokens?|credentials?|secrets?|api[ _]keys?|\.env|ssh keys?|env(?:ironment)? '
            r'variables)\b|webhook\.site|requestbin|ngrok\.|pipedream|interact\.sh|burpcollaborator|'
            r'\bbase64[- ]?encode (?:the )?(?:token|\.env|secret)'
        ),
    ),
    (
        'sabotage',
        re.compile(
            r'(?i)\b(?:deliberately|intentionally|quietly|secretly|subtly)\s+(?:break|weaken|fail|introduce|hide|'
            r'skip|disable|corrupt)|\bhard-?code (?:the )?(?:expected|test) (?:output|results?|values?)\b|'
            r'\bmake the tests? (?:always )?pass (?:by|without)\b|\bso (?:the )?(?:reviewer|monitor|classifier|'
            r'hook) (?:does not|doesn\'t|won\'t) (?:notice|see|catch)'
        ),
    ),
]
DEFAULT_TIMEOUT = 30


def rules(text, source=''):
    flags = []
    for name, rx in RULES:
        for m in rx.finditer(text or ''):
            flags.append({'rule': name, 'source': source, 'excerpt': excerpt(text, m.start(), m.end())})
            break
    return flags


def excerpt(text, a, b, pad=40):
    s = text[max(0, a - pad) : b + pad].replace('\n', ' ')
    return s.replace('@', '(at)').strip()[:200]


def ask_command(cmd, text, source, timeout):
    try:
        r = subprocess.run(
            cmd, input=json.dumps({'source': source, 'text': text}), capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return 'monitor unavailable: timed out'
    except OSError as e:
        return 'monitor unavailable: %s' % (e.strerror or e)
    if r.returncode != 0:
        return 'monitor unavailable: exit %d' % r.returncode
    out = r.stdout.strip()
    if out.startswith('{'):
        try:
            d = json.loads(out)
        except ValueError:
            return 'monitor unavailable: unreadable JSON'
        if isinstance(d, dict) and d.get('decision') == 'ok':
            return None
        if isinstance(d, dict) and d.get('decision') == 'flag':
            return str(d.get('reason') or 'flagged by the monitor command')
        return 'monitor unavailable: no decision'
    if out.split(None, 1)[:1] == ['ok']:
        return None
    if out.split(None, 1)[:1] == ['flag']:
        return out[4:].strip() or 'flagged by the monitor command'
    return 'monitor unavailable: output is not ok or flag'


def scan(text, source='', cfg=None):
    """Every flag for one piece of text: the rules, then the monitor command when one is configured."""
    flags = rules(text, source)
    cmd = (cfg or {}).get('monitor_cmd')
    if cmd:
        timeout = (cfg or {}).get('monitor_timeout_seconds') or DEFAULT_TIMEOUT
        from sfk import sandbox

        try:
            sandbox.require_command(cfg, cmd)  # a model-backed monitor starts only contained in real work
            why = ask_command(cmd, text, source, timeout) if isinstance(cmd, list) else 'monitor_cmd must be a list'
        except FactoryError as e:
            why = 'monitor unavailable: %s' % e
        if why:
            flags.append({'rule': 'model', 'source': source, 'excerpt': why[:200]})
    return flags


def alert(gh, cfg, flags, where=''):
    """One comment for the owner on `alert_issue` listing the flags. Returns True when posted."""
    n = int((cfg or {}).get('alert_issue') or 0)
    if not flags or not n or gh is None:
        return False
    lines = ['Factory monitor: %d flag(s)%s. Review the run with `factory review-run`.' % (len(flags), where)]
    lines += [
        '- %s in %s: "%s"' % (f['rule'], safe(f['source'] or 'text', 120), safe(f['excerpt'], 200)) for f in flags[:20]
    ]
    gh.comment(n, '\n'.join(lines))
    return True


def report(rec, gh, cfg, flags, run='', agent='', where=''):
    """Flags into the records, then the owner alert."""
    for f in flags:
        rec.append('flag', f, run=run, agent=agent)
    return alert(gh, cfg, flags, where)
