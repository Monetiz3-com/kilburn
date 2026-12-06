A plan of a project with no landed build (or one whose `docs/plan/requirement.md` already holds the section) now needs a
`## Goal contract` in that file: Prohibited outcome, Environment, Final observer and Deciding observation (what the final
observer sees that decides pass or fail), and optionally a Number, which holds a digit. `factory plan check`, `factory plan
open` and the plan card's gate ask for it, in one plain sentence when the section is missing and a line for each field that is
empty or a placeholder; the queue's pass never asks, so cards already open keep running, and a project with a landed build
and no section is not asked. The new-plan template carries the section, the plan-intake skill asks for it, and the build skill
tells the builder to stop and name an assumption that blocks it before writing code. A contract in the Master PRD or inside a
fenced block counts for nothing.
