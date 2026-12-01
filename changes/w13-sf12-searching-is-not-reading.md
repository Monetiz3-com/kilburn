# Searching for a secret's name is not reading it, and a secret block stops one run (S-F12)

A harmless search for a word that looks like a secret's name (`grep -rn 'API_TOKEN' src`) halted the whole team. The
guard now takes out of a command the words a search looks for (grep, rg, ag, ack, `git grep`) when the shell would not
expand them (single-quoted, or with no `$` or backtick), so it blocks reading the file or printing the value, not a
search for the name; a path that holds credentials, `"$TOKEN"` in double quotes and `printenv` are still refused. A
block of this kind has the new severity `stop`: it ends that one run and parks its card, and halts no other agent; the
other deterministic security rules still halt the team, and a project can set any rule's severity. Test:
`tests/test_attacks_sf12.py`.
