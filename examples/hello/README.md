# hello: the kit's example project

A project small enough to take through the whole loop in a few minutes: one issue asks for `src/greet.py`, and the
factory writes the spec, builds it, reviews it and lands it. It is the fixture behind the runner's launch test; to see the
flow run `python3 scripts/factory.py demo`, and to start for real read [FIRST_HOUR](../../docs/FIRST_HOUR.md).

- `factory.json` is the example's `.factory/config.json`. Both model commands run `agent.py`.
- `agent.py` is a scripted stand-in for a model CLI: it reads the prompt and does what it asks, with fixed content
  for this one issue, through `git` and `gh` like a real agent. It costs nothing and needs no model account. Swap
  the two commands for real ones (`claude -p`, `codex exec -`) to let models do the same work.
- `ISSUE.md` is the body of the card to file, titled "Greet someone by name". The project starts empty: `init` and this config are all it needs.
- The kit's test `tests/test_example.py` runs this exact project from issue to landed with a local git remote and
  a GitHub stand-in, so the example cannot drift from the kit.

The hello example runs with `owner_approval: every` (the default) and approval by a GitHub review: when the build is
checked, the owner approves its pull request on GitHub, and the merge account then lands it. The owner's login must
not be one of the agents' accounts or the merge account (`factory doctor` refuses it), so the example needs three
logins: put the owner's own in `owners` and the merge account's in `accounts.merger`.
