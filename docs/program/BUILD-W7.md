# Build wave 7: set-up, install and learning

This is a plan, as of 25 November 2026, for wave 7 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Steps 0 and 13 of the [Master PRD](PRD.md). The same rules as [wave 2](BUILD-W2.md): test first, standard library
only, every subprocess through `common.run`, fail closed, settings that judge a change read from main, one change
note, all three checks clean before the commit. A task may be adjusted when the wave before it lands; the coordinator
edits this file, not the builder.

## T26. Set-up: the nine questions

- **Why:** a project starts from one conversation, and every answer must end up in one file on main.
- **What:** `factory setup` asks the nine set-up questions of the Master PRD, each with a default, in a terminal or
  from an answers file (the chat writes the answers file). It checks: at least two different agent accounts, and the
  builder account is not the reviewer account; with one model family on both sides it says in plain words what is lost
  and goes on only on a yes. It writes the config, the plan templates, an empty lessons file, and the owner section of
  the README between markers. Run again, it shows only what would change.
- **Where:** `scripts/sfk/wizard.py`, `setup.py`.
- **Done when:** each of the nine answers is in the written config; one account for both roles is refused; a second
  run with the same answers changes nothing; text outside the markers in the README is untouched.
- **Not building:** creating accounts or cloud resources.

## T27. The model for each job

- **Why:** the owner agreed which model does which job, and it must be a setting, not code.
- **What:** a `jobs` table in config: for the spec writer, the checkers, the plain builder, the risky builder, the
  planner and the reviewer, which side runs it and which model. A risky task is built by the risky builder. Each model
  tool is started with the model the job names. `doctor` shows the table in one line per job and refuses a job with no
  model tool behind it.
- **Where:** `scripts/sfk/common.py`, `agents.py` (`runtime`), `adapters.py`.
- **Done when:** a plain task starts the plain builder's model and a risky one the risky builder's; changing the table
  changes the command with no code change; a job that names an unknown side is refused.
- **Not building:** any new model tool.

## T28. Install into both model tools

- **Why:** the skills and the short map must be in place in each tool before the first run.
- **What:** `factory install --tool NAME` copies the flow skills into that tool's skills folder in the form it reads,
  and writes a map of at most one hundred lines between markers in the tool's instruction file. Where each tool keeps
  its skills is a table with a default that config may override. It never changes text outside its markers and never
  deletes a file it did not write. `doctor` says for each tool whether every skill is in place and at the version of
  the kit.
- **Where:** a new `scripts/sfk/install.py`; `adapters.py` (the table).
- **Done when:** installing twice changes nothing; a skill edited by hand is reported, not overwritten, unless asked;
  an instruction file with its own text keeps it; `doctor` reports a missing skill by name.
- **Not building:** publishing to any tool's store.

## T29. Every role reads its skill, and the skills match the build

- **Why:** a skill nobody is told to read does nothing, and one that describes last month's process misleads.
- **What:** each role's prompt names its skill and includes it, read from main as lessons are. The sixteen skills are
  brought into line with what waves 2 to 6 built: approvals are records, waits are not attempts, the ladder and its
  choices, retired cases, lessons approved by the owner. A test ties them together: every role has a skill, every
  skill is used by a role or named as a chat skill, every `factory` command a skill mentions exists.
- **Where:** `scripts/sfk/agents.py`, `skills/flow/`, `tests/test_flow_skills.py`.
- **Done when:** a role with no skill fails the test; a skill that names a command that does not exist fails it; a
  skill changed on a branch is not what an agent on that branch reads.
- **Not building:** new skills.

## T30. Learning: a lesson needs the same miss twice

- **Why:** step 13. Lessons that are written after one miss, or never checked, become noise.
- **What:** `factory learn` reads what the gate and the checkers refused on landed and parked cards, groups the
  refusals by their reason, and for a reason seen on two different cards proposes one line in the agreed form as a
  pull request of kind `lessons`, which lands only with the owner's approval. Each line counts how often it was shown
  and how often it was followed by the same miss; a line shown many times that never matched is proposed for removal.
  The file is capped at one hundred lines by the grade.
- **Where:** a new `scripts/sfk/learn.py`; `mergejob.py` (the kind and the cap).
- **Done when:** one miss proposes nothing and the same miss on a second card proposes one line; a lessons change
  without the owner's approval does not land; line one hundred and one is refused.
- **Not building:** lessons written by a model on its own.
