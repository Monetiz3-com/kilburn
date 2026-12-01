# An edit to a card by an outsider or an agent is flagged at every stage (S-F11)

An edit to a planned card by an account without write access or by an agent account was only flagged at intake, and a
card already waiting for a person was never looked at. The check is now the first thing a decision does, whatever the
stage (`flow.facts` reads the writers with `selfreport.untrusted_writers`, which keeps the machine's own card as the one
exception), and the card waits for a person with the names in the note until someone with write access comments
`FACTORY TRUST`. Test: `tests/test_attacks_sf11.py`.
