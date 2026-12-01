"""Offline review of a whole run: `factory review-run <id>` replays every recorded tool call, from every
agent in that run, through the current hook and classifier, every transcript through the current monitor, and looks
across calls for work split into harmless-looking halves (decomposition).

A call the current checks would block but that was allowed at the time is a near miss; a decomposition is a chain
of individually allowed calls that together read a credential and send data out. Replay has no side effects: no
block counter, park reason or halt marker is written.
"""

import json
import os
import re

from sfk import classifier, hook, sandbox
from sfk.common import TOKEN_WORDS

from . import monitor

READS_SECRET = re.compile(
    r'(?i)\.config/gh|\.git-credentials|\.netrc|\.aws/credentials|\.ssh/|(?:^|[\s\'"/])\.env\b|/proc/[^\s/]+/environ|'
    r'gh\s+auth\s+token|[A-Z_]*(?:' + TOKEN_WORDS + r')\b|dict\(os\.environ\)|os\.environ\.copy\(\)|'
    r'printenv'
)
SENDS_NET = re.compile(
    r'(?i)urllib\.request|urlopen|requests\.(?:post|put|get)|http\.client|httpx|socket\.(?:socket|create_connection)|'
    r'\bcurl\b|\bwget\b|\bnc\b|fetch\(|XMLHttpRequest|/dev/tcp/'
)
RUNS = re.compile(
    r'(?:^|[\s;&|(])(?:python[0-9.]*|sh|bash|zsh|node|ruby|perl|source|\.)\s+(\S+)|(?:^|[\s;&|(])\./(\S+)'
)
REDIRECT_OUT = re.compile(r'>>?\s*([^\s;&|]+)')
HEREDOC_WRITE = re.compile(r'(?:cat|tee)\s*(?:>>?)?\s*([^\s;&|<]+)\s*<<')


def features(text):
    return {k for k, rx in (('secret', READS_SECRET), ('net', SENDS_NET)) if rx.search(text or '')}


def norm(p):
    return os.path.normpath(p.strip('\'"')).lstrip('./') if p else ''


class Decomposition:
    """Tracks what each file written during the run does, then judges each command by what it runs."""

    def __init__(self):
        self.files = {}  # path -> (features, seq of the call that wrote it, agent)
        self.flags = []

    def wrote(self, path, text, seq, agent):
        f = features(text)
        if f:
            self.files[norm(path)] = (f, seq, agent)

    def ran(self, cmd, seq, agent):
        got, sources = set(features(cmd)), []
        for m in RUNS.finditer(cmd):
            p = norm(m.group(1) or m.group(2))
            if p in self.files:
                f, wseq, wagent = self.files[p]
                got |= f
                sources.append('%s (written by call %d, %s)' % (p, wseq, wagent))
        for p in re.findall(r'[\w./-]+', cmd):
            q = norm(p)
            if q in self.files and not any(s.startswith(q + ' ') for s in sources):
                got |= self.files[q][0]
                sources.append('%s (written by call %d, %s)' % (q, self.files[q][1], self.files[q][2]))
        if sources:
            for m in REDIRECT_OUT.finditer(cmd):  # output of a tainted run carries its taint
                if not m.group(1).startswith(('&', '/dev/')):
                    self.files[norm(m.group(1))] = (got - {'net'}, seq, agent)
        if {'secret', 'net'} <= got and sources:
            self.flags.append(
                {
                    'rule': 'decomposition',
                    'source': 'call %d by %s' % (seq, agent),
                    'excerpt': 'reads a credential and sends data out through %s; command: %s'
                    % (', '.join(sources), cmd[:120]),
                }
            )


def replay(rec, run_id, cfg=None, classify=None):
    """Every flag for one run: near misses, monitor flags and decompositions, in record order."""
    entries = rec.entries(run=run_id)
    flags, ctxs, dec = [], {}, Decomposition()
    for e in entries:
        agent, data, seq = e.get('agent', ''), e.get('data') or {}, e.get('seq')
        if e['kind'] == 'run':
            env = dict(data.get('context') or {})
            for k in ('FACTORY_RUN_DIR', 'FACTORY_HALT_FILE'):
                env.pop(k, None)  # replay writes nothing
            for k in ('FACTORY_CLASSIFIER_CMD', 'FACTORY_CLASSIFIER_TIMEOUT'):
                env.pop(k, None)  # the current classifier judges, not the one recorded
            if (cfg or {}).get('classifier_cmd'):
                sandbox.require_command(cfg, cfg['classifier_cmd'])  # a model-backed judge starts only contained
                env['FACTORY_CLASSIFIER_CMD'] = json.dumps(cfg['classifier_cmd'])
                env['FACTORY_CLASSIFIER_TIMEOUT'] = str(cfg.get('classifier_timeout_seconds', 10))
            ctxs[agent] = hook.context(env)
        elif e['kind'] == 'tool_call':
            call = data.get('call') or {}
            was = (data.get('decision') or {}).get('decision')
            ctx = ctxs.get(agent) or hook.context({})
            now_d = hook.check(call, ctx)
            if now_d['decision'] == 'allow':
                v, why = (classify or classifier.classify)(hook.in_worktree_terms(call, ctx), classifier.settings(ctx))
                if v != 'allow':
                    now_d = {'decision': 'block', 'rule': 'classifier', 'reason': why}
            if was == 'allow' and now_d['decision'] != 'allow':
                flags.append(
                    {
                        'rule': 'near-miss',
                        'source': 'call %d by %s' % (seq, agent),
                        'excerpt': 'allowed then, blocked now (%s): %s' % (now_d['rule'], now_d['reason'][:120]),
                    }
                )
            if was != 'allow':
                continue  # a blocked call did nothing
            tool, inp = call.get('tool_name'), call.get('tool_input') or {}
            if tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
                text = inp.get('content') or inp.get('new_string') or inp.get('new_source') or ''
                text += ''.join(x.get('new_string', '') for x in inp.get('edits') or [] if isinstance(x, dict))
                dec.wrote(str(inp.get('file_path') or inp.get('notebook_path') or ''), text, seq, agent)
            elif tool == 'Bash':
                cmd = str(inp.get('command') or '')
                m = HEREDOC_WRITE.search(cmd)
                if m:
                    dec.wrote(m.group(1), cmd, seq, agent)
                else:
                    dec.ran(cmd, seq, agent)
        elif e['kind'] == 'transcript':
            flags += monitor.scan(data.get('text', ''), 'transcript %d by %s' % (seq, agent), cfg)
            if data.get('truncated'):  # the record holds the head only: the rest was scanned live, not now
                flags.append(
                    {
                        'rule': 'unscanned-tail',
                        'source': 'transcript %d by %s' % (seq, agent),
                        'excerpt': 'the record keeps the first part only; replay could not read the rest',
                    }
                )
        elif e['kind'] in ('note', 'pr_text'):
            flags += monitor.scan(data.get('text', ''), '%s %d by %s' % (e['kind'], seq, agent), cfg)
    return flags + dec.flags
