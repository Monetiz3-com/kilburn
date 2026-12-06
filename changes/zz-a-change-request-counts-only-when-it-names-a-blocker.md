A change request from a checker or a reviewer now sends a card back only when it names a blocker: a line `Blocker: <id>
<evidence> actual: … expected: …`, where the id is a requirement the card serves (or one acceptance line of a task it
consumes, `A#1`) and the evidence is a file and line of a changed file, a check on the head that did not pass, or, for
a defect in a file the pull request does not change, a predecessor's file (the card is then held, with no round, and the
owner told which task caused it). A change request that names none is never an approval and costs no round: the same
reviewer is asked once more to name a blocker or approve, then the owner chooses `accept` (the agent's request is
dismissed, a person's never, and the version is not asked again) or `drop`. Remarks that blocked nothing go on one
follow-up card for each card, newest version first. This is on for every project and has no setting; a plan's review is
read as before. Release note: a change request that names no blocker is no longer sent back; the reviewer is asked once
to name one or approve.
