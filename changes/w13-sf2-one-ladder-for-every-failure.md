# One way out of attempts, for every cause (S-F2)

An agent that fails by itself (it changes nothing, or it crashes) used to be parked by the runner on the spot at the
side's limit, skipping the re-cut and the other model family, while the park text said both had run. The runner no
longer decides that: the card's next decision takes it up the same ladder as a change that fails its checks (the re-cut
on the build side, the other model family, the planning side's look on the spec side, then the park). A setting that
makes the other family unusable still parks the card at once with the error. The park text now says what actually ran
(`flow.ran_words`), and the note of a crashed run no longer carries the local path of its log. Tests:
`tests/test_attacks_sf2.py`; the walk waits until the card is parked before it asks the owner to choose (the offer
before that is a state that changes).

Also: the merge job reads the runner's void of an owner's record for a card with no issue of that number as no void
(`voided_on_card`), after a full suite found a task without a card.

After review of a full-suite run: the S-F2 test set the clock (`FACTORY_NOW`) without restoring it, which broke a later
page test that reads the clock; it is now patched and restored.
