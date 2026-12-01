"""What GitHub shows went wrong on a failed head, as plain records for a writer's retry. Which conclusions count as a
failure is `sfk/evidence.FAILED`, in the core; this only lays the records out."""

import json

from sfk.evidence import FAILED

RETRY_LIMIT = 12000  # characters of retry detail a builder's prompt carries at most


def _cut(text, n):
    text = (text or '').strip()
    return text if len(text) <= n else text[:n] + '\n[cut at %d characters]' % n


def retry_items(gh, pr):
    """What GitHub shows went wrong on a failed head, as plain records for a writer's retry: each failing check run
    (its summary and the tail of its Actions log), each failing commit status, each changes-requested review and
    each inline comment on that head. Every field is text other people and tools wrote: the prompt passes it as
    untrusted data (prompting.layout.untrusted_section), never as instructions. [] when GitHub shows nothing more."""
    n, head = pr['number'], pr['head']
    out = []
    for r in gh.check_runs(head) or []:
        if r.get('conclusion') not in FAILED:
            continue
        o = r.get('output') or {}
        item = {'source': 'check run', 'name': r.get('name'), 'conclusion': r.get('conclusion')}
        summary = '\n'.join(x for x in (o.get('title'), o.get('summary'), o.get('text')) if x)
        if summary:
            item['summary'] = _cut(summary, 3000)
        if (r.get('app') or {}).get('slug') == 'github-actions' and r.get('id'):
            tail = gh.job_log_tail(r['id'])
            if tail:
                item['log_tail'] = _cut(tail, 6000)
        out.append(item)
    seen = set()
    for s in gh.statuses(head) or []:  # newest first: the latest state per context
        if s.get('context') in seen:
            continue
        seen.add(s.get('context'))
        if s.get('state') in FAILED:
            out.append(
                {
                    'source': 'commit status',
                    'name': s.get('context'),
                    'state': s.get('state'),
                    'description': s.get('description') or '',
                    'url': s.get('target_url') or '',
                }
            )
    latest = {}
    for r in gh.reviews(n) or []:
        if r.get('commit_id') == head and r.get('state') in ('CHANGES_REQUESTED', 'APPROVED', 'DISMISSED'):
            latest[(r.get('user') or {}).get('login', '')] = r
    for who, r in sorted(latest.items()):
        if r['state'] == 'CHANGES_REQUESTED':
            out.append(
                {'source': 'review', 'author': who, 'state': 'changes requested', 'text': _cut(r.get('body'), 4000)}
            )
    for c in gh.review_comments(n) or []:
        if c.get('commit_id') == head:
            out.append(
                {
                    'source': 'inline comment',
                    'author': (c.get('user') or {}).get('login', ''),
                    'path': c.get('path'),
                    'line': c.get('line') or c.get('original_line'),
                    'text': _cut(c.get('body'), 1500),
                }
            )
    kept, size = [], 0
    for item in out:  # the prompt carries at most RETRY_LIMIT characters of it
        size += len(json.dumps(item))
        if size > RETRY_LIMIT:
            kept.append(
                {
                    'source': 'runner',
                    'note': '%d more item(s) cut at %d characters' % (len(out) - len(kept), RETRY_LIMIT),
                }
            )
            break
        kept.append(item)
    return kept
