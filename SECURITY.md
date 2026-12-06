# Security policy

## Reporting a vulnerability

Please report security issues privately through GitHub's **Report a vulnerability** button: open this repository on
GitHub, click the **Security** tab, then **Report a vulnerability** (the page is the repository's address followed by
`/security/advisories/new`). Do not open a public issue, and do not include real secrets, tokens or personal data in
the report.

If the button is not there (private reporting is turned off), open a public issue that says only that you have a
security report and asks for a private way to send it, with no detail of the problem and no names. We will answer there with one.

We aim to acknowledge reports within 5 working days and to agree a fix and disclosure date with you.

## Supported versions

Only the latest version on the default branch is supported: fixes go there, and older versions get none. The version
in use is in `pyproject.toml` and printed by `python3 scripts/factory.py --version`.

## Scope

In scope:

- the runner crediting evidence it should not: a review from the wrong account or an old commit, a check on another
  commit, a merge by an agent account treated as done, or a state comment written by someone other than the runner;
- any check that fails open: a missing token, an unreadable GitHub response or a failed scan that lets a card pass;
- the privacy and secret scan missing a class of data it claims to catch;
- `init`, set-up or `protect` writing outside the target repository, or changing settings they do not list;
- an approval record, or a status posted by an agent account, being counted as the owner's decision;
- a secret, a hidden check or a settings file that judges a change reaching an agent, a log, a pull request or a
  file the agent can edit;
- `install` or set-up writing into a project's own files after the project said not to.

Out of scope, because the kit does not claim to stop them (the [threat model](THREAT_MODEL.md#out-of-scope) gives the
full list and the reasons):

- a compromised owner account, a compromised GitHub, or a compromised machine the runner runs on;
- an agent in practice mode reaching what your own account can reach: practice mode runs the agents as you, and is a
  guard, not a wall ([practice mode and real mode](README.md#practice-mode-and-real-mode));
- a build written to forge the test runner's own report from inside the run, where the runner and the code share one
  process (your approval and, for a risky build, the other model family's review stand against it);
- per-call controls for a model tool the kit wires no pre-tool hook for (Codex: the kit's hook is wired and tested with a stand-in, and not yet run against a real Codex, so its guard for Codex rests on Codex's own sandbox and approval settings until then; [what each tool enforces](docs/CODEX.md)).
