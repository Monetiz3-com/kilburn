"""GitHub's answer about branch protection, turned into the shape a PUT takes, so that setting protection again keeps
everything the answer holds (a PUT resets each field it leaves out)."""

REVIEW_KEYS = (
    'dismiss_stale_reviews require_code_owner_reviews required_approving_review_count require_last_push_approval'
)
# each flag is `{"enabled": bool}` in the answer and a bool in the PUT; sent only when the answer has it
FLAGS = 'required_linear_history allow_force_pushes allow_deletions block_creations required_conversation_resolution'
FLAGS += ' lock_branch allow_fork_syncing'


def _on(x):
    return bool(x.get('enabled')) if isinstance(x, dict) else bool(x)


def _who(group):
    """{'users': logins, 'teams': slugs, 'apps': slugs} from the answer's lists of objects."""
    group = group or {}
    return {
        k: [x.get(name) if isinstance(x, dict) else x for x in group.get(k) or []]
        for k, name in (('users', 'login'), ('teams', 'slug'), ('apps', 'slug'))
    }


def put_shape(have):
    """`have` (GitHub's reading of a branch's protection) as the body of the PUT that sets the same protection."""
    rev, checks = have.get('required_pull_request_reviews') or {}, have.get('required_status_checks') or {}
    pairs = [(c['context'], c.get('app_id')) for c in checks.get('checks') or [] if c.get('context')]
    pairs += [(c, None) for c in checks.get('contexts') or [] if c and c not in dict(pairs)]
    body = {  # a check bound to an app keeps its app id; one with none may come from any app (-1)
        'required_status_checks': {
            'strict': bool(checks.get('strict')),
            'checks': [{'context': c, 'app_id': -1 if a is None else a} for c, a in pairs],
        },
        'enforce_admins': _on(have.get('enforce_admins')),
        'required_pull_request_reviews': {k: rev[k] for k in REVIEW_KEYS.split() if k in rev},
        'restrictions': _who(have['restrictions']) if have.get('restrictions') else None,
    }
    for k in ('dismissal_restrictions', 'bypass_pull_request_allowances'):
        if rev.get(k) is not None:
            body['required_pull_request_reviews'][k] = _who(rev[k])
    body.update({k: _on(have[k]) for k in FLAGS.split() if k in have})
    return body


def read_rules(rules):
    """What the rules of repository rulesets give, read from their `parameters` (the shape is to be confirmed on a real
    repository): the checks they require, the approving reviews, whether stale approvals are dismissed or the last push
    approved, and the rules whose settings are not there to read."""
    got = {'types': {r.get('type') for r in rules}, 'checks': set(), 'reviews': 0, 'fresh': False, 'unreadable': []}
    for r in rules:
        p, t = r.get('parameters'), r.get('type')
        rows = (p or {}).get('required_status_checks') if t == 'required_status_checks' else None
        if t == 'pull_request' and isinstance(p, dict) and 'required_approving_review_count' in p:
            got['reviews'] = max(got['reviews'], p['required_approving_review_count'] or 0)
            got['fresh'] |= bool(p.get('dismiss_stale_reviews_on_push') or p.get('require_last_push_approval'))
        elif isinstance(rows, list):
            got['checks'] |= {c.get('context') for c in rows if isinstance(c, dict)}
        elif t in ('pull_request', 'required_status_checks'):
            got['unreadable'].append(t)
    return got
