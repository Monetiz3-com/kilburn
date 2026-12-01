# A refused change leaves one plain line on the card and the page (S-F7)

A refused attempt by an agent to change a file outside its task's paths, another task's tests or the factory's own
files left a record only in the run's own events. Each such refusal is now one plain sentence on the card (a comment by
the runner, read from the hook's events: `hook.refusals`) and the latest is a line of the card on the page. Test:
`tests/test_attacks_sf7.py`.
