# The card keeps every refused change, and a refusal never says where on this computer

The runner replaced the remembered refused change with the latest, so the page showed one of several; and the refusals
of the kinds kit, factory-files, outside-worktree and unknown-target carried the raw local path in their line. The card
now keeps the last five distinct lines and the page row shows them all; those four kinds leave the path out. Tests:
`tests/test_attacks_sf7.py`, through the runner step and the page's card rows; removing the path strip in
`hook.refusals`, or the list in the runner, fails the matching test.
