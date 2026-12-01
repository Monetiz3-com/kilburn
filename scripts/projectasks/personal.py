"""A repository that is not the usual shape, read and said for set-up (nothing here decides): whether it is a person's
own and not an organisation's, whether it is empty, and which typed owner names GitHub can vouch for. Set-up calls
`shape_question`, `codeowners_owners`, `closing_step` and `first_commit_question`."""

import os

from sfk import common
from sfk.common import FactoryError, git

INVITE = (
    "This repository is on a person's own account, where GitHub does not let me say who may merge: invite the builder, "
    'the reviewers and the merge account as collaborators with write access (on the repository page, under '
    'Collaborators), and nobody else.'
)
WRITERS = ('write', 'maintain', 'admin')
EMPTY = (
    'This repository has no commit yet, so there is no %s branch to protect. May I make its first commit, an empty one '
    'that changes no file, and send only that to the remote? Your own commits here are not sent. Nothing is committed '
    'until you type its name at a terminal.'
)


def _read(gh, tail, pages=False):
    try:
        return (
            gh.api('repos/%s%s' % (gh.repo, tail), paginate=True)
            if pages
            else gh.api('repos/%s%s' % (gh.repo, tail), ok404=True)
        )
    except FactoryError:
        return None


def facts(gh):
    """{'personal': the owner is a person's account, 'empty': the repository lists no branch}, read from GitHub;
    a reading that fails says neither."""
    row, branches = _read(gh, ''), _read(gh, '/branches?per_page=1')
    return {
        'personal': isinstance(row, dict) and (row.get('owner') or {}).get('type') == 'User',
        'empty': isinstance(branches, list) and not branches,
    }


def shape_question(gh):
    """(the answer to offer for `personal_repo`, the sentence to ask with): asked early, before anything is written."""
    personal = facts(gh)['personal']
    return personal, 'Does this repository belong to an organisation, and not to one person? I read: %s.' % (
        'a person' if personal else 'an organisation or not known'
    )


def closing_step(cfg):
    """The closing step for the owner on a personal repository, else ''."""
    return INVITE if cfg.get('personal_repo') else ''


AFTER = (
    'Your own commits were not sent. To put them on top of the first commit (this rewrites them: new ids, and merges '
    'are flattened), run `git fetch origin && git rebase origin/%(b)s && git push -u origin HEAD:%(b)s`. To send them '
    'exactly as they are (a merge joins the two histories), run `git pull --no-rebase --no-edit --allow-unrelated-'
    'histories origin %(b)s && git push -u origin HEAD:%(b)s`.'
)
NONE_YET = 'You have no commits of your own yet: run `git pull origin %s` to fetch the first commit.'


def remote_is_empty(root):
    """Raises a sentence when the folder has no `origin`, the remote cannot be asked, or it already holds a branch."""
    if git(root, 'remote', 'get-url', 'origin', check=False).returncode:
        raise FactoryError(
            'this folder has no remote called origin: add it with `git remote add origin <address>`, then '
            'run set-up again. Nothing was committed or sent'
        )
    try:
        held = git(root, 'ls-remote', '--heads', 'origin').stdout.strip()
    except FactoryError as e:
        raise FactoryError(
            'I could not ask the remote what it holds (%s). Nothing was committed or sent' % str(e)[:120]
        ) from None
    if held:
        raise FactoryError('the remote already holds a branch, so it is not empty. Nothing was committed or sent')


def first_commit(root, branch):
    """The first commit of an empty repository: a commit on the empty tree, sent to `branch` and nothing else (never
    HEAD, so the owner's own commits here stay here). The remote must be empty when asked and again after the owner
    has typed the name, and the commit is made only then (no caller can pass a yes; an agent's run is refused). Returns
    the sentence that says the owner's own commits were not sent and the commands that send them."""
    common.refuse_inside_agent('the first commit')
    remote_is_empty(root)
    common.owner_asks('make the first commit of this repository', 'first commit')
    remote_is_empty(root)  # a branch may have appeared while the owner was typing
    tree = git(root, 'hash-object', '-w', '-t', 'tree', os.devnull).stdout.strip()
    sha = git(root, 'commit-tree', tree, '-m', 'First commit [skip ci]').stdout.strip()
    try:
        git(root, 'push', '-q', 'origin', '%s:refs/heads/%s' % (sha, branch))
    except FactoryError as e:
        raise FactoryError(
            'the remote did not accept the first commit (%s). Nothing was changed here' % str(e)[-120:]
        ) from None
    mine = git(root, 'rev-parse', '-q', '--verify', 'HEAD', check=False).returncode == 0
    return (AFTER if mine else NONE_YET) % ({'b': branch} if mine else branch)


def first_commit_question(gh, cfg):
    """The sentence that offers the first commit of an empty repository, else '' (nothing is empty)."""
    return EMPTY % cfg['main'] if facts(gh)['empty'] else ''


def writes(row):
    """Whether a collaborator row (GitHub's) gives write access: a read-only account is not an owner."""
    can = row.get('permissions') or {}
    return bool(can.get('push') or can.get('maintain') or can.get('admin') or row.get('role_name') in WRITERS)


def verified_logins(gh):
    """(the logins GitHub vouches for as having write access, whether they could all be read): the account set-up is
    signed in as, when the repository says it may push, and the collaborators with write access, every page of them."""
    try:
        me = gh.login()
    except (FactoryError, TypeError, KeyError):  # GitHub said nothing usable of the signed-in account
        me = None
    repo, rows = _read(gh, ''), _read(gh, '/collaborators?per_page=100', pages=True)
    mine = [me] if me and writes(repo or {}) else []
    return mine + [
        r['login'] for r in rows or [] if isinstance(r, dict) and r.get('login') and writes(r)
    ], rows is not None


UNREAD = 'I could not read who has write access to the repository'
OWNERS_LIST = 'owners must be a list of GitHub names, such as ["olive"], not one piece of text'


def codeowners_owners(gh, cfg):
    """(the owners CODEOWNERS may be written from, the warning or ''): only a login with write access is written. When
    who has write access could not be read, the warning says that and not that the name is a stranger's."""
    from sfk.setupstops import codeowners_login

    if not isinstance(cfg.get('owners') or [], list):  # one piece of text would be read letter by letter
        return [], OWNERS_LIST
    known, read = verified_logins(gh)
    kept, dropped = codeowners_login(cfg.get('owners') or [], known)
    if not dropped:
        return kept, ''
    names = ', '.join(dropped)
    if not read:
        return kept, (UNREAD + ', so CODEOWNERS is not written from %s: run set-up again when GitHub answers' % names)
    one = len(dropped) == 1
    return kept, (
        '%s %s I can vouch for as having write access, so CODEOWNERS is not written from %s: type your GitHub name, '
        'or give %s write access'
        % (
            names,
            'is not an account' if one else 'are not accounts',
            'it' if one else 'them',
            'that account' if one else 'those accounts',
        )
    )
