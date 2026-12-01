"""sfk.answers: an owner's typed answer kept under the owner's mark, and the reading of one. A record names an
item and a version (what the answer was about, as a hash), so a change to what it was about voids it; the settings
file and an answers file never stand for one. The owner's commands call `record` after the owner has typed the
answer at a terminal (`common.owner_asks`); an agent's run refuses.

Two answers are kept here: that no command of the project can reach a cloud or a server (about the files the deploy scan
reads), and that the repeated names a plan shows are not private (about each name, so a later version of the plan
holding the same names is not asked again)."""

import hashlib

from . import approvals, common, setupstops

REACH_ITEM = 'settings/reach-answer'
REACH_TYPED = 'no, nothing here reaches a cloud'
FORMER_ITEM = 'settings/former-lander'
NAME_ITEM = 'settings/name-answer'
NAMES_TYPED = 'yes'


def name_version(name):
    """What an answer about one name or link is about: the name, in lower case, as a hash."""
    return hashlib.sha256(name.strip().lower().encode()).hexdigest()[:16]


def record(cfg, root, item, version, who='', first=False, files=None):
    """Write the owner's answer, marked, for this item and version; the owner has typed it at a terminal."""
    common.refuse_inside_agent('an answer')
    store, _ = approvals.open_store(approvals.keyed(cfg, root) if first else cfg, root)  # first: the key is made
    if store is None:
        raise common.FactoryError('approval_store is not set: there is nowhere to write the record')
    owners = [str(o) for o in cfg.get('owners') or []]
    who = (who or (owners[0] if len(owners) == 1 else '')).strip().lower()
    if why := approvals.who_problem(who, cfg):
        raise common.FactoryError(why)
    via = 'practice' if approvals.strength(cfg) == 'practice' else 'local'
    rec = {'item': item, 'version': version, 'value': 'approve', 'who': who}
    done = store.put(approvals.seal(store, dict(rec, at=common.fmt(common.now()), via=via)))
    if files is not None:
        setupstops.keep_members(store, files)  # what the version stands for, to tell later what changed
    return done


def record_former(cfg, root, account, who=''):
    """The owner's record that `account` landed work before the account that lands changed: set-up writes it, in the
    owner's own terminal. A merge by that account of what it graded is then the factory's own (`former_lander`)."""
    return record(cfg, root, FORMER_ITEM, name_version(account), who)


STRONG = {'practice': 0, 'sandboxed': 1, 'signed': 2}  # how well a record is kept from the agents, least first


def former_state(cfg, root, account):
    """'yes' when the owner's newest word on `account` is an approval, made under protection at least as strong as the
    project's now; 'weak' when it is an approval made under less (a practice record, once the project is real: the
    record's mark holds whatever its strength, so the strength it says is compared here); else '' (no store, no record,
    the newest word a hold). The settings never say it."""
    store = approvals.open_store(cfg, root)[0] if root else None
    version = name_version(account)
    mine = sorted(
        (r for r in approvals.records_of(store, cfg, FORMER_ITEM) if r['version'] == version) if store else [],
        key=lambda r: (r['at'], r['value'] != 'approve'),  # the newest decides; a hold in the same second wins
    )
    if not mine or mine[-1]['value'] != 'approve':
        return ''
    made = {'practice': 0, 'local': 1}.get(mine[-1].get('via'), 2)
    return 'yes' if made >= STRONG[approvals.strength(approvals.trusted(root, cfg))] else 'weak'


def former_lander(cfg, root, account):
    """True when the owner's record, as it stands and as strong as the project now needs, says `account` landed work
    before the account that lands changed."""
    return former_state(cfg, root, account) == 'yes'


def record_reach_no(cfg, root, who=''):
    """The owner's typed "no, nothing here reaches a cloud", for the files as they are now."""
    from freshstart import deploysigns

    common.refuse_inside_agent('an answer')
    common.owner_asks('say that no command of this project can reach a cloud or a server', REACH_TYPED)
    first = bool(approvals.FIRST.get(str(root)))  # a first set-up: the key is made, for the words typed in this run
    from freshstart import signscan

    signscan.keep_branch(root)  # the branch read for these words is the one doctor and the runner read afterwards
    with signscan.fetching():  # as for the deploy answer: what is read is as of now
        files = deploysigns.members(root, cfg)
        partly = deploysigns.cut_only(deploysigns.signs(root, cfg))  # a scan cut by its budget: the owner's own check
    return record(cfg, root, REACH_ITEM, deploysigns.head(files, partly, deploysigns.read_tip(root)), who, first, files)


def unanswered(cfg, root, text):
    """The words and links of `text` that look like names (`freshstart.namecheck`) and that the owner has not yet said
    are not private, in this or any earlier version of the plan, and that are not already in the project's files on
    main (what a change repeats from there is not new). The owner's yes is read once, not once for each name."""
    from chatstart import names
    from freshstart import namecheck

    store, last = approvals.open_store(cfg, root)[0], {}
    for r in sorted(approvals.records_of(store, cfg, NAME_ITEM) if store else [], key=lambda r: r['at']):
        last[r['version']] = r['value']  # the owner's newest word on a version decides
    asked = namecheck.candidates(text)
    known = names.known(root, 'refs/remotes/origin/' + cfg['main'], asked)
    return [n for n in asked if n not in known and last.get(name_version(n)) != 'approve']


def set_digest(left):
    """The set of names shown, as one short hash: what `factory names --yes` is typed against."""
    return hashlib.sha256('\n'.join(sorted(left)).encode()).hexdigest()[:16]
