### Changed
- Set-up never writes the mode where a person merges on GitHub: on this computer as on the machine it writes
  `merge_mode: job` and `approval_source: records`, and always asks for the account that lands work. Landing is by the
  merge job under that account, protection restricts merging to it, and an owner's GitHub review does not count.
- Every agent run gets a home folder of its own under its run folder. The model tools' own sign-ins are linked in; no
  GitHub sign-in, git credential or key of the owner's is there, the GitHub config folder is empty, and nothing listed
  in `agent_env` can point the agent back at the owner's folders.
- `doctor` refuses when an agent could read a GitHub sign-in that is not its role's (a sign-in file in its home, or
  another role's token in its environment), once per finding, in three plain sentences. A project that sets the old
  mode by hand gets a note saying what it gives up.
- `doctor` reports in words when a model tool with no pre-tool guard (Codex, or a plain command) would run as the owner
  with a GitHub sign-in in the owner's home folder, unless the project is practice or runs in a sandbox: the new home
  folder is only an environment variable, and such a tool can read the real one by its path.
- The places a GitHub sign-in can be found include the owner's SSH keys, and the `doctor` text says a sign-in kept in
  the system keyring cannot be seen from files.
- Refusing a merge by an agent account rests on the branch protection (`protect`) having been applied; set-up and
  `doctor` check that, but a project that never ran `protect` has no such refusal.

### Tests
- `tests/test_attacks_land.py` holds H3's attacks, driven through set-up, an agent run and `doctor`.

### Practice mode, closed by structure and said in words

- The guard refuses a word with glob characters that could name a sign-in file or the approval, record or hidden-check
  folders, a run of the factory's command line with a sub-command it cannot read (a variable, a substitution), the
  owner's commands by name, and any command that names or clears the mark (`FACTORY_AGENT_RUN`) the runner sets in every
  agent's environment. The owner's commands (approve-local, resume, release-card, cutover) and `write_local` refuse when
  that mark is set, whoever started them.
- What no guard that reads commands can close (a path built up from pieces inside a program, a program the agent writes
  and runs) is said once, in the same words, by `doctor`, the page's standing line and the README: only real mode's
  container stops it; use practice mode on a practice repository only.
- Tests: `tests/test_attacks_practice_guard.py`, with a removal proof for each part; real mode's mounts are asserted
  from sandbox.py's own argument builder, and the refused start with no container is in `test_attacks_mode.py`.
- The note about a model tool with no pre-tool guard and a GitHub sign-in in the owner's home is now part of the
  practice `doctor` output (it names the side and the sign-in file); in real mode the one problem is the missing sandbox.
- Tests for the rest of the wave 16 H3/H7 line: a builder account's own merge is refused by the protection's list of
  who may merge (`tests/repo_helpers.py` now applies it), and each local-command attack runs in a context of its own and
  names its rule.
