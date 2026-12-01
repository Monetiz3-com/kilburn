"""twoaccounts: with `accounts_pool: two` the keys' powers keep reviewing and landing apart; each is tried first
(the words of the refusals and the try of the reviewing key; what refuses is `sfk/accounts.py`)."""

import secrets

from sfk.common import FactoryError

TOO_MUCH = (
    'the reviewing key can do more than review: make a new one that may only read code and write reviews (it can %s)'
)
NO_PAGE = 'the page is not made yet: finish set-up; nothing starts until the keys were tested'
NO_KEY = (
    'the reviewing key is not set on this computer (%s is empty): no reviewer starts here until it is set and has been '
    'tried; put the key in that variable, then run doctor'
)
UNSURE = (
    'the %s key is not proven: no agent starts until GitHub has shown what it may do. The test "%s" got an answer '
    'Kilburn does not know (GitHub said: %s). Try again later; if it stays, the key may be worded in a way Kilburn '
    'does not know: tell us the words'
)


READ = 'read the code'  # the name of the first try: the key must be able to do it


def tried(gh, cfg):
    """(what, outcome) for each try on GitHub, as it is made and no more once the caller stops asking: outcome None is
    a try that went through (a probe that did is undone before it is told; a status cannot be: it is on main's tip, no
    change's head, and says it is a probe), else the error GitHub gave; the read gives the sha of main's tip, or the
    error. What each means, and the refusal, are `sfk/accounts.py`."""
    sha, page = [], cfg.get('page_issue') or 0
    e = _call(lambda: sha.append(gh.branch_sha(cfg['main'])) or gh.open_prs())
    yield READ, e or sha[0]
    ref, c = 'kilburn-probe/' + secrets.token_hex(4), {}
    status = (sha[0], 'kilburn-probe (a test of the reviewing key)', 'success', 'probe')
    for what, call, undo in (  # what can be undone first, and none after the first that goes through
        ('make a branch', lambda: gh.create_branch(ref, sha[0]), lambda: gh.delete_branch(ref)),
        ('write on the page', lambda: c.update(gh.comment(page, 'kilburn probe')), lambda: gh.delete_comment(c['id'])),
        ('post a status', lambda: gh.post_status(*status), None),  # it cannot be undone: it runs last
    ):
        e = _call(call)
        if e is None and undo:
            undo()
        yield what, e


def _call(call):
    """None when the call went through, else the error GitHub gave."""
    try:
        call()
    except FactoryError as e:
        return e


def unsure(what, e=None):
    """The sentence for a try that proved nothing: which try, and about eighty characters of GitHub's own words."""
    said = ' '.join(str(getattr(e, 'detail', '') or e or '').split())
    said = said if len(said) <= 80 else said[:80].rsplit(' ', 1)[0] + ' ...'
    return [UNSURE % ('reviewing', what, said or 'nothing')]
