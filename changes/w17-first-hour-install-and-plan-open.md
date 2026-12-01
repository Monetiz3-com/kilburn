# The first hour works in the order the guide gives

Install writes skill folders and a map into the project, and the guide then has the owner open the plan pull request.
`plan open` used to refuse because of them. The files install writes in a project are the machine's own tooling, not a
change of the project: a new project's `.gitignore` lists `.claude/skills/`, and `plan open` does not count the skills or
a map written by install. The guide says where install puts things (some of it in the tool's folder shared by every
project on this computer), that none of it is committed, and how to take it out again by hand (there is no command).
A test-only helper (`skill_gaps`) moved from the code into its test to keep the code count level.

## Set-up run again (W17 4, 11, 28)

Set-up says "nothing to change" only when main already holds these settings; a run that stopped half way (a failed
publish, a settings branch with no pull request) goes on and opens the pull request. The status page issue carries its
own label, so a second run before the settings merge finds it again instead of making another. The oracle for what an
owner never meets in a message (`unfit`) is test-only and moved from the code into the tests.

## An interrupted plan open (W17 16)

If the push or the pull request call fails after the plan was committed on its own branch, the plan files are put back
in the working copy as the owner wrote them, and the message says so and says to run `plan open` again. Before, the
working copy was reverted to the template and the rerun said "nothing to open".

## Real work with no container named (W17 12)

Set-up refuses "real work" when the settings name no container runtime and image, with the same three sentences the
runner uses when it refuses to start an agent, instead of finishing and failing later at the first agent.

## Before the settings are merged (W17 13)

With the settings still in their pull request there is no settings file in the folder, and every command used to answer
with a list of unusable settings and "run set-up again". `doctor`, `protect`, `run` and the other commands that need
settings now say there are none yet, to merge the pull request set-up opened and pull main. The README's start section
puts the merge before `doctor`. A few helpers with a single caller were folded into it, to keep the code count level.

## Task paths in `plan check` (W17 19)

A task path such as `../x` or `/etc/passwd` passed `plan check` and opened a card that could never pass its spec.
`plan check` now uses the same rule as the card (`tasks.path_problem`, one function), and says which task and path.

## CODEOWNERS with an e-mail owner (W17 20)

An owner given as an e-mail address was written to `.github/CODEOWNERS` with an `@` in front of the address, which
GitHub cannot read. An e-mail is now written as it is; a login still gets one `@`.

## Round one of the review (W17 4, 11, 28, 16)

- A settings branch with no pull request is reused only when what it holds is set-up's own files, with the text set-up
  wrote; anything else on it (an extra file, another text) and set-up stops and says it cannot tell what is on it.
- The status page issue is adopted by label and title only when set-up's own account made it.
- The card a failed `plan open` made is closed; the rerun makes its own.
- To keep the code count level, helpers with one caller were folded into it: `decisions.lift`, `page.merge_item`,
  `tasks.task_dirs`, `learn.epoch`, `adapters.run_output` and `flow.bumps`.
