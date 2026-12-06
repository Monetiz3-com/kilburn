"""What GitHub's REST answers look like, for the in-memory GitHub (tests/fake.py): the fields the documentation gives
for each kind of object, which of them are null or absent where, so a test cannot pass on an answer GitHub would not
give. A list of pull requests is the "simple" form (no `merged_by`, `mergeable`, `additions`, `deletions`); one pull
request read by number is the full form (`mergeable` is null until GitHub has worked it out). Written from the
documented shapes, not from a run: the fields marked UNSURE in the comments are on the real-run list."""

import copy
import functools

LIST_ONLY_ABSENT = ('merged_by', 'mergeable', 'mergeable_state', 'merged', 'additions', 'deletions', 'changed_files')
USER = {'type': 'User', 'site_admin': False}


class Frozen(dict):
    """A read's answer. It is a copy of what the fake holds, so a change to it changes nothing the fake answers next:
    a test that tries gets this error at its own line, and changes the store (`gh.stored(n)`, `gh.statuses_`...)."""

    def refuse(self, *a, **k):
        raise TypeError(
            'this is what the fake answered, a copy: change what the fake holds (gh.stored(n), gh.statuses_, '
            'gh.comments_, gh.issues_ ...) or use a planting method of the fake'
        )

    __setitem__ = __delitem__ = update = pop = popitem = clear = setdefault = __ior__ = refuse

    def __reduce__(self):  # a copy of an answer is a plain dict, which a caller may change
        return dict, (thaw(self),)


class FrozenList(list):
    refuse = Frozen.refuse
    __setitem__ = __delitem__ = append = extend = insert = pop = remove = clear = sort = reverse = refuse
    __iadd__ = __imul__ = refuse

    def __reduce__(self):
        return list, (thaw(self),)


def read(method):
    """A read of the fake: what it answers (a list, a mapping, and everything in them) refuses to be changed. The
    wrapper says so (`is_read`), which `tests/test_gh_shapes.py` checks of every read of every kind of fake."""

    @functools.wraps(method)
    def answer(*a, **k):
        got = method(*a, **k)
        return got if isinstance(got, (Frozen, FrozenList)) or not isinstance(got, (list, dict)) else frozen(got)

    answer.is_read = True
    return answer


def frozen(x):
    """`x` with every dict and list in it refusing to be changed."""
    if isinstance(x, dict):
        return Frozen({k: frozen(v) for k, v in x.items()})
    if isinstance(x, (list, tuple)):
        return FrozenList(frozen(v) for v in x)
    return x


def thaw(x):
    if isinstance(x, dict):
        return {k: thaw(v) for k, v in x.items()}
    if isinstance(x, list):
        return [thaw(v) for v in x]
    return x


def user(login):
    return dict(USER, login=login, id=abs(hash(login)) % 10**7, node_id='U_' + login)


def pull(pr, full, repo='acme/widgets'):
    """A pull request as GitHub answers it: the list form (`full` False) or the one read by number."""
    out = copy.deepcopy(pr)
    n, merged = out['number'], out.get('merged_at') is not None
    out.setdefault('id', 5000 + n)
    out.setdefault('node_id', 'PR_%d' % n)
    out.setdefault('locked', False)
    out.setdefault('title', 'Pull request %d' % n)
    out.setdefault('labels', [])
    out.setdefault('assignees', [])
    out.setdefault('requested_reviewers', [])
    out.setdefault('created_at', '2026-11-22T00:00:00Z')
    out.setdefault('updated_at', out['created_at'])
    out.setdefault('closed_at', None if out.get('state', 'open') == 'open' else out['updated_at'])
    out.setdefault('merged_at', None)
    out.setdefault(
        'merge_commit_sha', None
    )  # null until a merge (or a test merge commit): UNSURE for a closed unmerged PR
    out.setdefault('draft', False)
    out.setdefault('auto_merge', None)
    out.setdefault('author_association', 'MEMBER')
    out['body'] = out.get('body') or None  # an empty body is null, not ''
    out['user'] = dict(user(out['user']['login']), **out['user']) if out.get('user') else user('ghost')
    head = out.setdefault('head', {})
    head.setdefault('ref', 'branch')
    head.setdefault('sha', '0' * 40)
    head.setdefault('label', 'acme:' + head['ref'])
    head.setdefault(
        'repo', {'full_name': repo, 'fork': False}
    )  # null when the fork was deleted: UNSURE for a closed PR
    none = out.get('base') == {}  # an empty base given is GitHub saying none (a test makes it: the answer was lost)
    base = out.setdefault('base', {})
    if not none:
        base.setdefault('ref', 'main')
        base.setdefault('sha', '1' * 40)
        base.setdefault('label', 'acme:' + base['ref'])
        base.setdefault('repo', {'full_name': repo, 'fork': False})
    if full:
        out['merged'] = merged
        out.setdefault('merged_by', None)
        out.setdefault('mergeable', None)  # null while GitHub works it out after a push
        out.setdefault('mergeable_state', 'unknown')
        out.setdefault('rebaseable', None)
        for k in ('additions', 'deletions', 'changed_files', 'commits', 'comments', 'review_comments'):
            out.setdefault(k, 0)
    else:
        for k in LIST_ONLY_ABSENT:
            out.pop(k, None)
    return frozen(out)


def issue(i):
    out = copy.deepcopy(i)
    out.setdefault('id', 9000 + out['number'])
    out.setdefault('node_id', 'I_%d' % out['number'])
    out.setdefault('state', 'open')
    out.setdefault('created_at', '2026-11-22T00:00:00Z')
    out.setdefault('updated_at', out['created_at'])
    out.setdefault('closed_at', None if out['state'] == 'open' else out['updated_at'])
    out.setdefault('comments', 0)
    out.setdefault('assignees', [])
    out.setdefault('author_association', 'MEMBER')
    out['body'] = out.get('body') or None
    out['user'] = dict(user(out['user']['login']), **out['user']) if out.get('user') else user('ghost')
    return frozen(out)


def comment(c, n):
    out = dict(c)
    out.setdefault('node_id', 'IC_%s' % out['id'])
    out.setdefault('updated_at', out.get('created_at'))
    out.setdefault('author_association', 'MEMBER')
    out.setdefault('issue_url', 'https://api.github.com/repos/acme/widgets/issues/%d' % n)
    out['user'] = dict(user(out['user']['login']), **out['user'])
    return frozen(out)


def review(r, i):
    out = dict(r)
    out.setdefault('id', 7000 + i)
    out.setdefault('node_id', 'PRR_%d' % i)
    out.setdefault('submitted_at', None if out.get('state') == 'PENDING' else '2026-11-22T00:00:00Z')
    out.setdefault('body', '')
    out['user'] = dict(user(out['user']['login']), **out['user'])
    return frozen(out)


def status(s, i):
    out = dict(s)
    out.setdefault('id', 3000 + i)
    out.setdefault('updated_at', out.get('created_at'))
    out.setdefault('target_url', None)
    out.setdefault('description', None)  # the description is optional: null when none was given
    if out.get('creator'):
        out['creator'] = dict(user(out['creator']['login']), **out['creator'])
    return frozen(out)


def check_run(c, sha, i):
    out = dict(c)
    out.setdefault('id', 4000 + i)
    out.setdefault('head_sha', sha)
    out.setdefault('status', 'completed')
    out.setdefault('started_at', '2026-11-22T00:00:00Z')
    out['completed_at'] = out.get('completed_at') or ('2026-11-22T00:01:00Z' if out['status'] == 'completed' else None)
    if out['status'] != 'completed':
        out['conclusion'] = None  # null until the run completes
    else:
        out.setdefault('conclusion', 'success')
    out.setdefault('app', {'slug': 'github-actions', 'id': 15368})
    return frozen(out)


def workflow_run(w, sha, i):
    out = dict(w)
    out.setdefault('id', 6000 + i)
    out.setdefault('name', 'CI')
    out.setdefault('head_sha', sha)
    out.setdefault('run_attempt', 1)
    out.setdefault('event', 'pull_request')
    out.setdefault('status', 'completed')
    if out['status'] != 'completed':
        out['conclusion'] = None
    else:
        out.setdefault('conclusion', 'success')
    out.setdefault('created_at', '2026-11-22T00:00:00Z')
    out.setdefault('updated_at', out['created_at'])
    return frozen(out)
