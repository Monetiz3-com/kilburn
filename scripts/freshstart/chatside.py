"""Set-up says the chat side's words where it asks (the opening, the deploy question, the private names, what the chat
states of itself); `chatstart` holds the sentences. It decides nothing. Its `chatstart` imports are made at the call."""

import sys

from chatstart import answers

from sfk.common import FactoryError

from . import deploysigns, signkinds, signscan

RELEASE_TYPED = 'none: nothing goes live from here'
RELEASE_Q = (
    'Nothing here connects a release yet, so a merge in this new home goes live nowhere. Do you want to say that '
    'nothing goes live from here? yes or no; you type the words at a terminal (%s), and no leaves release not set up'
    % RELEASE_TYPED
)

TYPE_YN = 'Please type y or n (n stops set-up).'  # the remote question: n refuses, and nothing is written
TYPE_LIVE = 'Please type y or n (n says nothing goes live here; not sure counts as yes).'
TYPE_REACH = 'Please type y or n (n says nothing here reaches a cloud or a server; not sure counts as yes).'
DEPLOY = (
    'When a change is merged here, does anything build or go live by itself? yes, no, or not sure; not sure counts as '
    'yes'
)


VOUCH_ASK = (
    'This project is larger than the scan reads (it read %d of the %d files that might say whether anything goes '
    'live). '
    'I do not know what is in the rest, so I do not know that nothing goes live. If you have checked yourself, type: '
    '%s. Press Enter to keep "not sure"'
)
VOUCH_BAD = 'type exactly the words above, or press Enter to keep "not sure"'


def _plain(v):
    return ' '.join(str(v).lower().replace(':', ' ').split())


def deploy_answer(a, root):
    """yes, no or unsure: asked in the chat's words, pre-filled from the scan. A "no" over signs is the owner's typed
    words only: from a file it is refused here, and at a terminal it is held until `settle` has them typed."""
    signs = deploysigns.signs(root)
    if deploysigns.cut_only(signs) and (getattr(a, 'ask', None) is not input or sys.stdin.isatty()):
        done = signscan.COUNTS  # asked once, early, before the long questions: the owner's own check, or "not sure"
        raw = a(
            'deploy_vouch',
            VOUCH_ASK % (done['read'], done['of'], deploysigns.VOUCH),
            '',
            lambda v: None if not str(v).strip() or _plain(v) == _plain(deploysigns.VOUCH) else VOUCH_BAD,
        )
        if _plain(raw) == _plain(deploysigns.VOUCH):
            a.vouched = True
            a.out('Your own check is kept as "partly read": it is recorded when you say yes to writing.')
            return 'no'
    if signs:
        named = signkinds.said(signs)
        a.out(
            'Files that can put this project live: %s.' % named
            if named
            else 'No file is named as a sign yet, but some places were not read, so there may be some: %s.' % signs[0]
        )

    def check(v):  # "not sure" is an answer: it counts as yes
        return None if 'sure' in str(v).lower() else answers.check(v)

    raw = a('deploy_goes_live', DEPLOY, 'yes' if signs else 'no', check, blank=TYPE_LIVE)
    said = {True: 'yes', False: 'no'}.get(answers.yes(raw), 'unsure')
    if why := answers.live_no_refused(raw, signs, 'deploy_goes_live' in a.asked):  # typed at the terminal, here
        raise FactoryError('setup: ' + why)
    if said == 'no' and signs:
        a.out(
            'When you say yes to writing, I ask you to type: %s. Nothing is recorded before that.' % deploysigns.TYPED
        )
    return said


def release_answer(a, body):
    """In a new home with no release connected: whether the owner says "none: nothing goes live from here", pending the
    words typed at the terminal (`settle`). An answers file never gives it."""
    if not body.get('new_home') or (body.get('production_cmd') and body.get('verify_cmd')):
        return {}
    a.typed.add('release_none')  # asked at the terminal, whatever a file says
    a.extra.add('release_none')  # and asked: the kit does not answer a question of the owner's own for them
    if a.file and (a.answers or {}).get('release_none'):
        raise FactoryError('setup: release_none: this answer must be typed by you, the owner: a file cannot give it')
    return {'release_none': answers.yes(a('release_none', RELEASE_Q, 'no', answers.check)) is True}


def record_release_none(cfg, root, who=''):
    """The owner's typed words that nothing goes live from here, recorded as the deploy answer is."""
    from sfk import answers as store
    from sfk import common, release

    common.refuse_inside_agent('release answer')
    common.owner_asks('say that nothing goes live from here', RELEASE_TYPED)  # a terminal, the owner's own words
    return store.record(cfg, root, *release.none_key(cfg), who)


def settle(body, root, out, vouched=False):
    """After the owner's yes to writing: a "no" about a deploy over signs, and a "no" about reaching a cloud, are
    believed only as the owner's typed words, recorded through the one function that does each; otherwise the answer is
    kept as "not sure", and said. True when the body changed."""
    from sfk import answers as typed
    from sfk import approvals
    from sfk.common import DEFAULTS, merge

    # what main does not hold yet (a first set-up, or an older one's settings) is read from what set-up proposes, for
    # the owner's words typed in this run; main's own word comes first (`approvals.trusted`)
    approvals.FIRST[str(root)] = {k: body[k] for k in approvals.KEYS_FROM_MAIN if k in body}
    owners, changed = body.get('owners') or [], False
    if body.get('release_none') is True:  # "nothing goes live from here" stands only as the owner's typed words
        try:
            record_release_none(merge(DEFAULTS, body), root, owners[0] if owners else '')
            out('Your words that nothing goes live from here are recorded.')
        except FactoryError as e:
            body['release_none'], changed = False, True
            out('%s\nRelease stays not set up until you type it yourself.' % e)
    for key, record, needs_signs, said in (
        ('deploy_goes_live', deploysigns.record_deploy_no, True, 'that nothing goes live here'),
        ('destructive_reach', typed.record_reach_no, False, 'that nothing here reaches a cloud'),
    ):
        if body.get(key) != 'no' or (needs_signs and not deploysigns.signs(root)):
            continue
        try:
            if key == 'deploy_goes_live':
                record(merge(DEFAULTS, body), root, owners[0] if owners else '', vouched=vouched)
            else:
                record(merge(DEFAULTS, body), root, owners[0] if owners else '')
            out('Your words %s are recorded.' % said)
        except FactoryError as e:
            body[key], changed = 'unsure', True
            out('%s\nI keep your answer as "not sure", which counts as yes, until you type it yourself.' % e)
    return changed
    owners = body.get('owners') or []
    try:
        deploysigns.record_deploy_no(merge(DEFAULTS, body), root, owners[0] if owners else '')
        out('Your words that nothing goes live here are recorded.')
    except FactoryError as e:
        body['deploy_goes_live'] = 'unsure'
        out('%s\nI keep your answer as "not sure", which counts as yes, until you type it yourself.' % e)
        return True
    return False


REACH = (
    "Can this project's own commands reach a cloud account or a server, where they could change or delete something? "
    'yes, no, or not sure; not sure counts as yes (type one: Enter alone asks again)'
)
TOOL = (
    'Which tool is this chat, claude or codex? It is kept as you say it, never measured; Enter if you do not know. '
    'When two model families are required (set-up writes that, unless you allow one family for both), every plan check '
    'is then refused until you answer; when one family is allowed, nothing is refused for it'
)
FROM_FILE = 'A "no" given in a file is kept as "not sure": type it yourself at a terminal.'


def reach_answer(a):
    """yes, no or unsure: asked in plain words. A "no" the owner did not type at a terminal (a file's) is kept as
    "not sure" and said; one typed is held until the yes to writing, where `settle` has the typed words."""
    raw = a(
        'destructive_reach',
        REACH,
        '',
        lambda v: None if not v or 'sure' in str(v).lower() else answers.check(v),
        blank=TYPE_REACH,
    )
    said = {True: 'yes', False: 'no'}.get(answers.yes(raw), 'unsure' if raw else '')
    if said == 'no' and 'destructive_reach' not in a.asked:
        a.out(FROM_FILE)
        return 'unsure'
    return said


def tool_answer(a, default):
    """The family the chat says it is ('claude' or 'codex'), or '' when it is not said."""
    from chatstart import family

    return (
        family.parse(
            a('tool', TOOL, default, lambda v: None if not v or family.parse(v) else 'say claude or codex, or Enter')
        )
        or ''
    )


NOT_GITHUB = (
    'This is not a GitHub address. The kit works with pull requests and protections on GitHub only, so on this '
    'address most of what it does would not work. Is origin, %s, the address you mean? (y or n)'
)


def same_repository(a, root, repo):
    """The owner's typed yes that `origin` is the project's address, whatever the host: asked with the address in full
    (the repository named when it is a GitHub address, a plain warning when it is not); a no stops set-up."""
    from . import older

    if not older.address(root):
        return
    github = older.normal(older.address(root)).startswith('github.com/')
    a.extra.add('repo_same')
    question = older.repo_question(root, repo) if github else NOT_GITHUB % older.shown(older.address(root))
    if not answers.yes(a('repo_same', question, 'n', answers.check, blank=TYPE_YN)):
        raise FactoryError('setup: you said the remote is not the repository you named: nothing was written')
