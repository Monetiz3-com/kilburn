"""One step every demo walk ends with: two forgeries put to the reader, with the owner's checks as they run for a person
(`_paths.real_owner_checks`, put on round the whole of each walk). Where the project's approvals are signed, a record in
the owner's name that the approval function never signed, and a signed one that carries the mark of the owner's local
command (a signed project never writes one); where they are not, a record with no mark and one with a wrong mark. Each
is refused.

Which route each walk presses the owner's yes through: while the project has no key on main (the half-built walk, until
its settings change lands) the owner's own command with its mark (the local route, `Walk.local_record`); once it has
one, the approval function, which signs with a key the machine never holds (the machine route, `Walk.signed_press`).
The infrastructure step of the new project's walk writes its records with the owner's own command (`walk_infra`).
Neither route's checks are switched off for any walk."""

from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import approvals
from sfk.common import fmt, now

ITEM = {'card/9999': {'version': '9' * 40, 'values': ['approve']}}


def a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused(walk):
    cfg = walk.p.cfg()
    store, ledger = approvals.open_store(cfg, getattr(walk, 'root', None) or walk.p.root)
    rec = {'item': 'card/9999', 'version': '9' * 40, 'value': 'approve', 'who': cfg['owners'][0], 'via': 'page'}
    rec['at'] = fmt(now())
    if cfg.get('approval_public_key'):  # the machine route: a record is believed by its signature
        signed = dict(rec, sig=walk.sign(approvals.signed_text(rec).encode()))
        forgeries = (
            ('a record nobody signed', rec, 'no signature'),
            ('a signed record with a mark', dict(signed, mark='0' * 64), approvals.NOT_OWNERS),
        )
    else:  # the local route: a record is believed by the mark of the owner's own command
        local = dict(rec, via='local')
        forgeries = (
            ('a record with no mark', local, approvals.NOT_OWNERS),
            ('a record with a wrong mark', dict(local, mark='0' * 64), approvals.NOT_OWNERS),
        )
    for what, forged, why in forgeries:
        name = store.put(forged)
        try:
            good, bad = approvals.read(store, ledger, cfg, ITEM)
        finally:
            Path(store.dir, name).chmod(0o644)
            Path(store.dir, name).unlink()
        if good or not any(why in reason for _, reason in bad):
            raise AssertionError('%s was not refused as "%s": %s' % (what, why, bad))
