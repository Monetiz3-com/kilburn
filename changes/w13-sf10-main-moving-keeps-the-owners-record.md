# Main moving keeps the owner's record for an unrelated card (S-F10)

Main moving cancelled the owner's approval of unrelated cards, so a normal press was often lost: the record named the
exact version, and bringing the branch up to date with main made a new one. The merge job now counts an owner's record
for an earlier version of the card when that version reaches the present head only by clean merges of main that leave
the pull request's own diff as it was: the same rule (`carry.carried_from`) that carries reviews. A record for a version
a changed requirement voided never carries, and a change to the card's own files does not either. Test:
`tests/test_attacks_sf10.py`, through the merge job.

The machine's own account is no longer counted among the writers of a card whose text nobody may edit (it opens the
queue's cards and the plans): `selfreport.untrusted_writers` leaves it out, so the check of S-F11 does not stop them.
