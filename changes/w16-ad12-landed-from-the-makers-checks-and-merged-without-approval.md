# AD12 round 3: the two checks count from the account that makes them, and a merge without approval is an owner item

`adopt` read `factory/scan` and `factory/test` from any account, so the builder could post both on its own head and
have a change the old queue merged count as landed. They are now read only from the account that makes them
(`flow.gate_login`: the runner's, or the checks machine's with `checks_on: machine`), the one function that already
names it. A factory change someone else merged still counts as landed, since it is on main; when its exact head had no
`factory/review` success from the machine's account, the page carries an owner item "merged by <who> without the
factory's approval" that stays until the owner records it handled (the machine then says so on the pull request, where
the next pass reads it). Tests: `tests/test_w14_landed_bound.py` (builder's checks, machine mode) and
`tests/test_w16_ad12_unapproved_merge.py` (through a machine pass and the page, and the owner's record). The release
module's reader of a mark by its maker is for the machine's own marks; the runner's checks are another account, so
it is `gate_login` that is used here.
