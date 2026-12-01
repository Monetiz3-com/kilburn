"""What doctor says about credentials, each cause in its own sentence: a token that is not set, one that GitHub did not
accept, one for another account, one with too few permissions, one waiting for an organisation's approval and one not
yet authorised for single sign-on. Where GitHub's answer does not tell two causes apart, the sentence names both and
guesses neither. Also the note on what an agent on this computer could read, by kind of tool, and the line for an
approvals folder that is gone. It words and looks; the token checks decide nothing about what lands."""

import os
import re
from pathlib import Path

from freshstart import deny

from sfk import adapters, agents, sandbox, words
from sfk.common import FactoryError
from sfk.github import GitHub

from . import kitid

RATE = re.compile(r'rate limit|abuse|too many requests|\b429\b')
SSO = re.compile(r'saml|single sign-on|\bsso\b')
ORG = re.compile(r'forbids access|access policy|pending approval|not been approved|awaiting approval')
BAD = re.compile(r'bad credentials|\b401\b|not (?:logged|signed) in|requires authentication')
DENIED = re.compile(r'\b403\b|resource not accessible|forbidden')
MISSING = re.compile(r'\b404\b|not found')
PROBES = (  # what each role's token must be able to read, as GitHub is asked, and what is said when it may not
    ('repos/%s', 'read the repository', 'the repository'),
    ('repos/%s/pulls?per_page=1', 'read its pull requests', 'its pull requests'),
    ('repos/%s/issues?per_page=1', 'read its issues', 'its issues'),
)
KNOWN = (
    'admin',
    'maintain',
    'write',
    'triage',
    'read',
)  # the words of GitHub for a permission; 'none' is not one it is believed on


def _who(account, var):
    return 'The token for the %s account (%s)' % (account, var)


def cause(account, var, raw, what='log in'):
    """The doctor line for GitHub's own words `raw`, or '' when they match no cause the kit knows."""
    low = str(raw).lower()
    who = _who(account, var)
    if RATE.search(low):
        return words.problem(
            'GitHub is slowing this computer down, so the token for the %s account (%s) was not checked'
            % (account, var),
            'The token may be fine: nothing here says otherwise',
            'Wait a few minutes and run doctor again',
        )
    if SSO.search(low):
        return words.problem(
            who + ' has not been authorised for single sign-on',
            "The organisation's single sign-on stands between this token and the repository",
            'On GitHub open the token\'s settings, choose "Configure SSO", authorise it for the organisation, then run '
            'doctor again',
        )
    if ORG.search(low):
        return words.problem(
            who + " is waiting for an organisation's approval, or the organisation does not allow this kind of "
            'token: GitHub does not say which',
            'Nothing this role does on GitHub would go through',
            'Ask an owner of the organisation to approve the token or to allow its kind, then run doctor again',
        )
    if BAD.search(low):
        return words.problem(
            who + ' was not accepted: one of these two, it has expired or been taken back, or the text stored in '
            'that variable is not the token',
            'GitHub gives one answer for both, and nothing this role does there would go through',
            'Make a new token, store it in that variable on this computer, then run doctor again',
        )
    if DENIED.search(low):
        return words.problem(
            who + ' is missing a permission: one of these two, it lacks the permission to %s, or it waits for an '
            "organisation's approval (GitHub's answer is the same for both)" % what,
            'This role would fail at the step that needs it',
            'Give the token that permission on this repository, or ask an owner of the organisation to approve it, '
            'then run doctor again',
        )
    if MISSING.search(low) and what != 'log in':
        return words.problem(
            who + ' sees no such repository: one of these two, it was not given this repository, or the '
            'organisation has not approved it yet',
            'GitHub answers the same way for both',
            'Give the token this repository, or ask an owner of the organisation to approve it, then run doctor again',
        )
    return ''


def check(cfg, account, want, var):
    """(the doctor line, '') when this role's token fails, or ('', what the ok line says) when what could be read
    shows it does what the role needs: the login, and which reads answered. With no read answered it is `unclear`."""
    if not os.environ.get(var or ''):
        return (
            words.problem(
                _who(account, var) + ' is not set: the variable is empty on this computer',
                'Nothing this role does on GitHub would go through',
                'Store its token in that variable on this computer, then run doctor again',
            ),
            '',
        )
    gh = GitHub(cfg['repo'], var)
    try:
        got = gh.login()
    except FactoryError as e:
        return cause(account, var, getattr(e, 'detail', e)) or _unclear(account, var), ''
    except (KeyError, TypeError):  # an answer with no login in it
        return _unclear(account, var), ''
    if got.lower() != want.lower():
        return (
            words.problem(
                _who(account, var) + ' logs in as %s, not %s' % (got, want),
                'Agents would act as the wrong account',
                'Put the right token in that variable on this computer, then run doctor again',
            ),
            '',
        )
    looked = []
    for path, what, noun in PROBES:
        try:
            gh.api(path % cfg['repo'])
            looked.append(noun)
        except FactoryError as e:
            if line := cause(account, var, getattr(e, 'detail', e), what):
                return line, ''  # an answer the kit does not know says nothing: it is not counted as read
    try:
        power = gh.permission(got)
    except (FactoryError, AttributeError, TypeError):
        power = ''
    if power in ('read', 'triage'):
        return (
            words.problem(
                _who(account, var)
                + ' has too few permissions: the account %s has "%s" on the repository and this role needs "write" '
                '(to push, to review, to merge or to label)' % (got, power),
                'This role would fail at the step that needs to write',
                'Give the account write access to the repository, then run doctor again',
            ),
            '',
        )
    looked += ["the account's permission on the repository"] * (power in KNOWN)  # 'none' is no answer to believe
    if not looked:
        return _unclear(account, var), ''
    return '', 'acts as %s. Read: %s; no write was tried' % (got, ', '.join(looked))


def _unclear(account, var):
    return words.problem(
        _who(account, var) + ' could not be checked: GitHub answered in a way the kit does not know',
        'Nothing was read that shows what this role may do',
        'Run doctor again; if it stays so, check the token on GitHub',
    )


def exposure(cfg, out):
    """A note, naming the side and the sign-ins by kind, for a practice project with no sandbox whose model tool has no
    guard on each action: it runs as the owner and could read a sign-in kept in the home folder by its path. The
    folders are the ones the guard's own list knows (`freshstart.deny`). Always 0: a note, never a problem."""
    if cfg.get('mode') == 'real' or sandbox.settings(cfg)['runtime'] in ('docker', 'podman'):
        return 0
    bare = []
    for side, model in sorted((cfg.get('models') or {}).items()):
        try:
            if not adapters.for_model(model).pretool_hook:
                bare.append(side)
        except FactoryError:
            continue
    home = Path(os.environ.get('HOME') or '~').expanduser()
    kinds = [('GitHub', agents.GITHUB_SIGN_IN_PLACES)] + list(deny.HOME_FOLDERS)
    found = [(k, [n for n in names if (home / n).exists()]) for k, names in kinds]
    found = [(k, n) for k, n in found if n]
    if not bare or not found:
        return 0
    seen = '; '.join('%s: %s' % (k, ', '.join(n)) for k, n in found)
    out(
        'NOTE    '
        + words.say(
            'The %s model tool has no guard on each action it takes and runs as you, and these sign-ins are in your '
            'home folder (%s)' % (' and '.join(bare), seen),
            'It could read them and use them to act as you (a sign-in kept in the system keyring cannot be seen from '
            'files, so this check cannot clear it)',
            'Run the agents in a sandbox (real mode) or sign out of those accounts here',
        )
    )
    return 0


def records_gone(cfg, root, out):
    """1, after a problem line, when the settings point at an approvals folder that is gone and the machine's own
    ledger of decisions it acted on shows approvals were given: how many are named. Else 0 (a folder not made yet,
    on a project nobody has approved in, is no problem). It also says which kit this is (`kitid`)."""
    kitid.say(cfg, out)
    if root is None or not cfg.get('approval_store'):
        return 0
    folder = Path(root) / cfg['approval_store']
    ledger = Path(root) / (cfg.get('approval_applied') or '.factory/applied')
    n = sum(1 for p in ledger.iterdir() if p.is_file() and not p.name.startswith('.')) if ledger.is_dir() else 0
    if folder.is_dir() or not n:
        return 0
    out(
        words.problem(
            'The records folder is missing: %d earlier approval%s cannot be shown' % (n, '' if n == 1 else 's'),
            'The page would show those items as never approved, and the kit would ask again for each one still waiting',
            'Put the folder back from a copy (it should be at %s), or approve again' % cfg['approval_store'],
        )
    )
    return 1
