# Research: how teams get very large agent work done in days, and what it means for the kit

This is a record of 26 November 2026: research into how teams get very large agent work done in days, read from public pages, and what it meant for the kit. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Written 26 Nov 2026. Method: web search plus fetching the primary pages. Facts below were read on the page named unless marked "search summary only" or "not found". Some hosts could not be opened from this session (listed at the end); anything that rests on those is marked.

---

## PART 1. Which project did the owner mean?

**Plain answer.** Nothing is literally "a Riemann hypothesis project done in two to three days". The best match is Anthropic's own post about Claude and the Riemann zeta function (10 Aug 2026). In it, one stretch of work lasted "a day and a half", run by one Claude coordinating about 60 helper agents. That is the closest thing to "days, not months". Confidence that this is the project meant: about 70 percent. The wording "code effectively" fits less well, because that work was mathematics with some Python, not a software build. The nearest match for software is the C compiler post (Candidate 4). The owner's own wording was unclear, so this should be confirmed with them.

### Candidates

**1. "Claude has improved on a longstanding lower bound for the fraction of zeros of the Riemann zeta function…" (best fit)**
- Link: https://www.anthropic.com/research/riemann-zeta . Date 10 Aug 2026, updated 13 Aug 2026. Written by Anthropic's Science team.
- What was done (page read): an unreleased research Claude raised the known share of zeta zeros proven to lie on the critical line from 41.6% to 67.2%. It did not prove the Riemann hypothesis, and the post says so. An Anthropic staff member who is not a mathematician asked Claude to "take a real stab" at it.
- How long and how many (page read): two Claude Code sessions, about 31 million output tokens. The first pass tried 650 ideas, "none of which worked". After a retry prompt, Claude spent "a day and a half" coordinating about 60 subagents that ran 2,400 shell commands and wrote hundreds of Python scripts. The footnote's role split: 2 developed the key ideas, 13 contributed ideas, 30 tried and failed, 13 validated arguments, 2 helped write the first paper.
- How it was checked (page read): subagents refereed each other, searched for counterexamples, and re-proved the result from scratch. Claude downloaded 54 arXiv papers to check novelty. Two Anthropic mathematicians (Levent Alpöge, Ralph Furman) validated the paper. Two outside experts (Brian Conrey, Dan Goldston) read it. A Lean formalisation was made (repo named on the page: github.com/anthropics/zeta-23-lean). The human's input was "mostly limited" to encouragement.
- Cost in money: not found. Only tokens are stated.
- Related paper: an arXiv write-up of the same work (arxiv.org/pdf/2608.13637) and a later independent paper (arxiv.org/pdf/2609.02882, Lamzouri). Search summary only; arxiv.org could not be opened.

**2. Levent Alpöge's claimed proof of the Riemann hypothesis in Lean (20 Nov 2026)**
- Not an Anthropic post. Reported by SiliconANGLE (https://siliconangle.com/2026/11/20/anthropic-researcher-claims-to-have-proven-riemann-hypothesis-using-claude/), Scientific American, and the Lean community blog (https://leanprover-community.github.io/blog/posts/riemann-hypothesis/). Search summary only: none of these could be opened here.
- What the search summaries say: Alpöge released a Lean library on 20 Nov; the Lean FRO and Mathlib Initiative certified the statement and proof on 21 Nov; it is about 17 million lines; he published no human-readable paper; the work took "roughly six weeks", with Claude doing much of the technical work. Other reports say independent checks were still in progress. Treat as unverified by me. Six weeks does not match "two to three days".
- I found no Anthropic page for this. Not found.

**3. "AI Agent Swarms as Researchers: Progress, Challenges, and Open Questions"**
- https://arxiv.org/pdf/2609.35719 . Appeared in the search; could not be opened. Contents not verified. Listed only so it can be read.

**4. "Building a C compiler with a team of parallel Claudes" (best fit for "code")**
- https://www.anthropic.com/engineering/building-c-compiler . 5 Feb 2026. Nicholas Carlini, Safeguards team.
- Done (page read): 16 parallel Claude agents wrote a Rust C compiler from scratch, about 100,000 lines, that builds Linux 6.9 on x86, ARM and RISC-V. About 99% pass on most compiler test suites. Nearly 2,000 Claude Code sessions over about two weeks; about 2 billion input and 140 million output tokens; "just under $20,000". Not days: two weeks.
- Public code: github.com/anthropics/claudes-c-compiler (named in search results; not opened).

**5. "Long-running Claude for scientific computing"**
- https://www.anthropic.com/research/long-running-claude . 23 Mar 2026. Siddharth Mishra-Sharma, Discovery team.
- Done (page read): a frontier model in Claude Code built a differentiable cosmology solver in JAX "over a few days", reaching sub-percent agreement with a reference C code. Cost not reported. Failures listed: weak early tests, elementary errors, not production grade.

**6. "Harness design for long-running application development"**
- https://www.anthropic.com/engineering/harness-design-long-running-apps . Page says 24 Mar 2026, Prithvi Rajasekaran, Anthropic Labs. (A search snippet showed a different date, 13 Oct 2026; the fetched page said March. Unresolved.)
- Done (page read): a retro game maker took 20 minutes and $9 solo, versus 6 hours and $200 with the full planner/generator/evaluator harness; a music workstation app took about 3 h 50 min and $124.70.

**7. Rakuten and vLLM example in Anthropic's 2026 agentic coding trends report**
- https://claude.com/resources/guides/2026-agentic-coding-trends-report/capability-trends-what-agents-can-do . Undated page, © 2026.
- Page says Claude Code did a complex implementation in the vLLM codebase (12.5 million lines) in one seven-hour autonomous run with 99.9% numerical accuracy against a reference. This is a customer example in a company report; the multi-day claims there are forecasts.

**8. Cursor, "Scaling long-running autonomous coding" (not Anthropic, not Claude-specific)**
- https://cursor.com/blog/scaling-agents , Jan 2026, Wilson Lin. Search summary only; could not be opened. Reported: hundreds of workers pushing to one branch, a browser of over a million lines in about a week (secondary coverage, figures unconfirmed).

**9. "How we built our multi-agent research system"** (not a days-versus-months story, but the main Anthropic account of an orchestrator with workers): https://www.anthropic.com/engineering/multi-agent-research-system , 13 Jun 2025.

---

## PART 2. Primary sources: what they recommend

### Anthropic

**A. Building effective agents** https://www.anthropic.com/engineering/building-effective-agents , 19 Dec 2024, Erik S. and Barry Zhang.
- "find the simplest solution possible, and only increase complexity when needed."
- Patterns: parallelization (sectioning and voting), orchestrator-workers ("dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results"), evaluator-optimizer (works when there are clear evaluation criteria).
- Treat the tool interface with the care of a human interface; testing tools on many inputs; making mistakes harder (absolute file paths fixed errors in their coding-agent work).

**B. Effective harnesses for long-running agents** https://anthropic.com/engineering/effective-harnesses-for-long-running-agents , 26 Nov 2025, Justin Young.
- Initializer agent on the first context window: writes `init.sh`, a progress file and a first git commit.
- Feature list in JSON, over 200 features, all starting as failing, each with steps and a `passes` field; later agents may only change `passes`. "It is unacceptable to remove or edit tests." JSON chosen because the model is less likely to overwrite it than Markdown.
- One feature per session; commit with clear messages; leave the code "appropriate for merging to a main branch".
- Start-of-session routine: read git log and progress file, read the feature list, pick the top unfinished feature, start the app with `init.sh`, run a basic end-to-end test before new work.
- Test like a user (browser automation); unit tests and curl missed end-to-end faults.
- Failure modes named: declaring victory too early, leaving undocumented bugs, marking features done too soon.

**C. Harness design for long-running apps** (link in Part 1, item 6).
- Separate generator and evaluator; the standalone evaluator is easier to tune to be sceptical.
- Planner turns 1-4 sentences into a product spec; the generator works in sprints; before each sprint they agree what "done" means (sprint contract), through files.
- Context reset (clean slate plus handoff) versus compaction. Reset was essential for an earlier model ("context anxiety"); a later model removed that need; with a later one still the sprint construct was dropped and the evaluator moved to one final pass. The planner stayed.
- Principle: each harness part encodes an assumption about model weakness; re-test the assumptions when models improve.
- Evaluator criteria with hard thresholds; calibrate the evaluator with examples and by reading logs where it differs from the human.

**D. Building a C compiler with parallel Claudes** (link in Part 1, item 4). The richest account of many agents on one codebase.
- Loop: a bash `while true` starts a fresh Claude Code session each time one ends; progress logged per commit.
- Collision control: shared bare git repo; each agent in its own container; an agent claims a task by writing a lock file into `current_tasks/`; git sync makes a second claimant choose another. No orchestrator; agents pick "the next most obvious" problem. Merge conflicts frequent, handled by Claude. After finishing: pull, merge, push, remove lock.
- Tests as the oracle: the verifier "had to be nearly perfect, or Claude would solve the wrong problem". Late regressions led to a stricter CI. A `--fast` mode runs a deterministic-per-agent sample (1% or 10%) so each agent can still catch regressions without hours of testing.
- When all agents hit the same bug (the Linux kernel), parallelism stalled; fix was a known-good oracle (GCC compiles random files, Claude's compiler the rest) so agents could work on different files, plus delta debugging.
- Agents keep READMEs and progress files; a running list of failed approaches; short test output, full logs in files, errors tagged for grep, summary stats precomputed; "time blindness" handled by printing progress rarely.
- Specialised roles: de-duplication, performance, design critique, documentation.
- Failures: new features often broke old ones; no 16-bit code generator; assembler and linker buggy; output less efficient than GCC without optimisation. Author worried that passing tests can make unfinished work look finished.

**E. Long-running Claude for scientific computing** (link in Part 1, item 5).
- A test oracle (the reference code) and instruction to run and expand unit tests against it.
- `CHANGELOG.md` as "portable long-term memory": status, completed tasks, failed approaches and why, accuracy tables, limits. Recording failures stops later sessions repeating dead ends.
- Commit and push after each meaningful unit; `pytest tests/ -x -q` before every commit (written in CLAUDE.md).
- Run in tmux under a 48-hour scheduler job; a loop re-prompts the agent when it claims to be done ("agentic laziness"; example `--max-iterations 20`).

**F. Claude's Riemann zeta result** (link in Part 1, item 1). Practices visible in the page: restart after a failed first pass; many idea-generating subagents and separate validating subagents; agents refereeing each other; independent re-derivation; novelty check against the literature; a human expert and a formal checker at the end. The post gives no formal list of lessons.

**G. How we built our multi-agent research system** (link above), 13 Jun 2025, Hadfield, Zhang, Lien, Scholz, Fox, Ford.
- Lead agent plans and spawns subagents in parallel; a separate citation agent. Early agents over-spawned (50 subagents for a simple query), so effort rules were put in the prompt (1 agent for a fact; 2-4 for a comparison; 10+ for hard research).
- Vague subtask instructions caused duplicated work; each subagent needs an objective, output format, tool guidance and boundaries.
- Lead saves its plan to memory because context is cut off beyond 200,000 tokens; agents summarise finished phases, write outputs to storage and pass references back.
- Cost: about 4x the tokens of chat for an agent, about 15x for multi-agent; token use explained 80% of variance on one benchmark. Worth it only for high-value, parallel work.
- Parallel tool calls cut research time "up to 90%". Resume from checkpoints rather than restart. Evaluate the end state, not the exact path; start with about 20 test queries; human testing caught what the automatic grader missed. Synchronous subagent waiting was a bottleneck.

**H. Effective context engineering for AI agents** https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents , 29 Sep 2025, Rajasekaran, Dixon, Ryan, Hadfield.
- Compaction (tool-result clearing is "one of the safest lightest touch forms"); structured note-taking to a file outside the window; sub-agents in clean windows returning condensed summaries; just-in-time retrieval with lightweight references (file paths, queries); small, clear tool sets.

**I. Writing effective tools for agents** https://www.anthropic.com/engineering/writing-tools-for-agents , 11 Sep 2025, Ken Aizawa. Prototype, then evaluate with realistic multi-step tasks with checkable outcomes; read transcripts; few well-chosen tools over thin wrappers; concise/detailed response formats; truncation with helpful notes; actionable error messages; namespaced tool names.

**J. Demystifying evals for AI agents** https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents , 9 Jan 2026. Combine code, model and human graders; "grade what the agent produced, not the path it took"; start with 20-50 tasks from real failures; a good task is one where "two domain experts would independently reach the same pass/fail verdict"; pass@k versus pass^k; read transcripts ("You won't know if your graders are working well unless you read the transcripts and grades from many trials").

**K. Scaling Managed Agents** https://www.anthropic.com/engineering/managed-agents , 8 Apr 2026, Martin, Cemaj, Cohen. The session is "the append-only log of everything that happened", outside the model's context; the harness holds no essential state and can be replaced and resumed from the log; sandboxes are disposable ("The container became cattle"); credentials stay out of the sandbox.

**L. Claude Code best practices** https://code.claude.com/docs/en/best-practices (undated docs page; the old engineering URL redirects here).
- Give Claude a check to run; "Claude said it was done and it wasn't quite, usually because it had no way to check its own work."
- Keep CLAUDE.md short; only write what Claude cannot find in the repo (the page's table says do not describe your architecture and file layout in it).
- Write a SPEC.md, then build from it in a fresh session.
- Rules that cannot bend belong in hooks, not in instructions; a Stop hook sends Claude back to work when a check fails.
- Review by a fresh subagent or second session that has not seen how the code was written; tell it to skip style or it "will always find something".
- Worktrees give each parallel session its own checkout; `/batch` splits one big mechanical change into 5 to 30 units, each in its own worktree.
- Subagents cost tokens; use them for parallel work, noisy output and independent review. Handing the same task to a subagent does not make the answer better.

**M. Set up Claude Code in a monorepo or large codebase** https://code.claude.com/docs/en/large-codebases (undated). Per-directory CLAUDE.md loaded on demand; exclude other areas' files; deny reads of generated and vendored code; language-server plugin to find definitions instead of scanning files; sparse worktrees for subagents; per-directory skills; plan mode writes the plan to a file that is re-injected after each compaction; keep a whole cross-package change in one session.

**N. How Claude Code works in large codebases** https://claude.com/resources/articles/how-claude-code-works-in-large-codebases-best-practices-and-where-to-start , 14 May 2026. Claude navigates by search and reading, not by a pre-built index (avoids stale indexes); works best when it knows where to look; keep root CLAUDE.md to pointers and gotchas; a read-only subagent can map a subsystem and write findings to a file; assign an owner for the setup; review configuration every three to six months.

**O. Orchestrate teams of Claude Code sessions (agent teams)** https://code.claude.com/docs/en/agent-teams (undated; experimental, off by default).
- Shared task list with pending / in progress / completed, dependencies, and "file locking to prevent race conditions" when claiming.
- "Start with 3-5 teammates"; "5-6 tasks per teammate"; tasks neither too small nor too large; "Break the work so each teammate owns a different set of files."
- Hooks `TaskCompleted`, `TeammateIdle` can block with feedback. Known limits: task status can lag; teammates sometimes stop early; no session resume for in-process teammates.
- Best for research, review and independent modules; poor for sequential or same-file work. Starting with review and research is advised.

### Contrast sources (outside Anthropic)

**P. Cursor, "Scaling long-running autonomous coding"** https://cursor.com/blog/scaling-agents (Jan 2026). Search summary only (page not opened). Reports: flat peer agents avoided hard tasks and made small safe edits; fix was planners (which can spawn sub-planners) and workers that each drive one task to completion without talking to other workers; a judge agent decides each cycle whether to continue and the next cycle starts fresh to fight drift; hundreds of workers pushing to one branch with few merge conflicts; an early integrator role became a bottleneck; model choice per role. Contrast with Anthropic's compiler: Cursor used a planner, Anthropic used none; both restart agents fresh and both found coordination through shared files and git sufficient.

**Q. Aider repository map.** https://aider.chat/docs/repomap.html could not be opened. Search summary of secondary write-ups (DeepWiki, a GitHub issue, Rust ports): tree-sitter extracts definitions and references, a reference graph is ranked with PageRank (personalised to files in the chat), and the result is fitted to a token budget by binary search (secondary sources give a default near 1,024 tokens and a 15% stop; unverified against Aider's own code). Contrast: Anthropic's page N says Claude Code uses search and reading with no index, to avoid staleness; page M offers a language-server plugin and an MCP code-search hook as the middle road.

**R. Addy Osmani on agent teams** (https://addyosmani.com/blog/claude-code-agent-teams/) and **Simon Willison on the compiler** (https://simonwillison.net/2026/Feb/22/ccc/): appeared in search, could not be opened. Not read. Not found.

---

## PART 3. What it means for the kit

I read README.md, CONTRIBUTING.md, docs/program/PRD.md, docs/program/BUILD-LEDGER.md and the flow skills `build.md`, `memory.md`, `spec.md` (and the line counts of all 18). I did not read the code in `scripts/`, so "yes" below means "stated in the documents and skills", not "checked in code".

### Table A: practices from the sources

| Practice | Source | Kit today | What it would take |
|---|---|---|---|
| Task list that starts all-failing, only a pass flag may change; tests may not be edited | B | Yes: specs write tests that "fail by running"; landed acceptance tests are never edited (`skills/flow/spec.md`, PRD rule 7 and 10) | Nothing. |
| One small task per session / one PR per card, under 400 lines | B, O | Yes (PRD rule 12; `build.md`) | Nothing. |
| Fresh agent each time; state in files not chat | B, C, K, P | Yes: `skills/flow/memory.md`, PRD rule 1 | Nothing. |
| Progress file with failed approaches and why | E, D | Partly: one record per card; lessons need the same miss on two cards (PRD rule 16). No per-card "tried and failed" note found | Add a short "tried / why it failed" section to the card note and have the retry read it. |
| Start-of-session routine and a ready-to-run script (`init.sh`) so no time is lost working out how to run the app | B | Partly: `build.md` says read card, spec, lessons, run tests. No init script found | A one-command "run the project and one smoke test" line written at set-up and read first. |
| Fast regression subset every agent runs, with full set later | D | Yes: `tests/fast.py` before every push, full set before landing (CONTRIBUTING.md). The ledger shows it was added only after a red head | For projects the kit builds: make set-up create the fast set, not leave it to the owner. |
| Verifier must be near-perfect and exist before the work | D, E, L | Partly: set-up proves the gate fails on a planted fault; specs carry tests first. No reference-implementation oracle option | Let a spec name an existing known-good source (an old system, a library, a spec file) as the oracle when one exists. |
| Compare against a known-good tool to split work when all agents hit one bug | D | No | Add a "bisect with the old system" step to the spec skill for adoption projects. |
| Test output short, logs to file, errors tagged, no hours-long runs | D | Not found | Add to `build.md`: cap output, put full logs in a file, fail fast. |
| Independent fresh reviewer, second model family | C, L, G | Yes: builder and reviewer on different accounts, exact-version review, risky builds read by the other family (PRD "Who does what"). Ledger says all build-time checks were one family | Run the first real review with the other tool (already owed per ledger). |
| Reviewer told to skip style so it does not invent findings | L | Not found in the skills read (`review.md` not read in full) | Check `review.md` and `build-check.md` for a "blockers only" rule. |
| Hard rules enforced by hooks, not by prompts | L, O | Yes: scripts and guard on agent tools; the machine tests and lands; agents never merge | Nothing. |
| Claim work so agents do not collide; each owns different files | D, O | Yes: queue opens no card "on the same files as a live card"; builders in own worktrees (PRD steps 5 and 6) | Nothing for the product. The build of the kit itself did not follow it (see Table B). |
| Team size 3-5; 5-6 tasks each; avoid over-spawning | O, G | Partly: default 2 cards at once, wave size 5 (PRD set-up question 4, 9) | Measure on a real run, then raise the default from 2 if the gate machine keeps up. |
| Sprint contract: agree what "done" means before building | C | Yes: the spec is the contract; "Done when" lines | Nothing. |
| Planner expands a short request into a full spec | C | Yes: plan intake, PRD, tasks (steps 1a to 1c) | Nothing. |
| Separate sceptical evaluator, calibrated against a human | C, J | Partly: reviewers exist; independent auditor judges from code hourly (ledger). No calibration of reviewers against the owner's judgement found | Keep a small set of past verdicts the owner agreed with and test new reviewer prompts against them. |
| Evals from real failures; read transcripts; pass^k | J, I | Partly: go-ahead rounds with a refuter per finding (ledger). No pass^k | Run each acceptance case several times on a real run and report consistency. |
| Re-test harness parts as models improve; remove what is no longer needed | C, L, M | Partly: PRD rule 18 and wave 15 removals | Put a review date on each skill and each guard. |
| Keep CLAUDE.md / map short, only what the repo cannot show | L, M, N | Yes: `memory.md` says a short map works, a big always-loaded file failed; skills at most 60 lines | Nothing. |
| Load only the needed files; subagent explores and returns a summary | H, N | Partly: `memory.md` step 3 says load only what the spec names. No exploration subagent step found | Add an optional read-only "map the area" step before large specs. |
| Repository map / code index | Q, M, N | No generated map found; the spec names pattern file and line | Only worth it when a project is large; a language-server or code-search hook (M) is the cheaper first step. Not needed for small projects. |
| Re-prompt when an agent says done too early | E, B | Partly: the gate and checks do this from outside, not by re-prompt | Nothing needed; the gate is the stronger version. |
| Resume from checkpoint; harness holds no state | G, K | Yes: work waits on a usage limit and resumes from GitHub state (PRD rule 8, `memory.md`) | Nothing. |
| Cost awareness: multi-agent costs about 15x chat | G, O | Partly: machine budget limits concurrency. No per-card cost record found | Add token or time per card to `factory report`. |
| Independent checks of important claims; formal checks where possible | F | Partly: same-file-only checks; outside auditor | Add a second independent re-derivation for risky cards (a different agent reads only the spec and tests). |

### Table B: why some teams finish in days

| Factor the sources credit | Source | How this kit's own build compared (BUILD-LEDGER) | What would make the kit, and builds run by it, faster without lowering quality |
|---|---|---|---|
| A strong test oracle that exists before the work | D, E, B | Weak at first: "tests proved a helper, not the real path"; the outside auditor found 30 of 62 proven and the end-to-end walk still passing with the gate forced to pass; "nothing here has met a real run" | Oracle-first rule for the kit's own build: no task starts until a test that can fail exists, as the kit already demands of its users. Add a reference oracle where there is one. |
| Tasks that are independent and small | D, O, G | The build used "one branch for every task"; four builders on one branch left the head red for hours; no new task while one needed changes | Use the kit's own queue and worktree rules to build the kit: one PR per task, no overlapping files. |
| Agents that never wait on a person | D, K, P | "A message that never arrived": sixteen fixes sat unreviewed while both sides waited; hand-offs lived in chat | Hand-offs as GitHub state with a deadline (already the rule). Remove any step where a builder waits for a reply; end the session and let the machine start the next. |
| Cheap, fast verification | D (`--fast`), L | Fast set about three minutes; was added after the red head; a wording change broke tests the fast set did not hold; tests wrote to the home folder and filled a disk | Keep the fast set truly fast and truly sufficient (search tests for old words when a sentence changes); sample tests per agent as in D if the suite grows. |
| A persistent progress file | B, E, D | Ledger kept by one writer; a hand-kept table went stale twice, replaced by an hourly auditor | Keep status computed, as the kit does; add per-card "tried and failed" notes. |
| Many agents in parallel with a merge discipline | D, O, P | Parallel builders existed but on one branch; the limit on size was "guessed twice and raised twice"; the same hole was closed five times before the rule changed | Parallel only on disjoint files; merge by script; after the second round on a hole, change the rule not the list (the ledger's own lesson). Never fix a limit while scope is open. |
| A harness that restarts agents with fresh context | D, C, P | Kit design does this (card, spec and lessons only). The build itself relied on long chat sessions | Build the kit with its own loop. Add the Ralph-style re-prompt only if agents stop early. |
| Specifications precise enough to need no questions | B, C, L | Spec skill is strong (pattern by file and line, failing tests). Ledger: a spec pinned to a commit not on the branch and a guide written for the builder, not the owner | Keep spec checks cold and from today's main; add a "no questions needed" checklist to the spec check. |
| (Not in your list, but the sources credit it) Independent verification by several agents plus a human expert | F, J | Three rounds of go-ahead with refuters; all one model family during build | The other family on the first real run. |
| (Not in your list) Honest limits of the claim | D, F | Ledger is candid | Keep it. The compiler post and the zeta post both say what was not achieved. |

Note on speed: the days-not-months cases had a pre-existing oracle (a reference solver, test suites, GCC, a mathematics literature and Lean) and parallel independent subproblems. The kit's flow is serial per card (spec, check, approve, build, gate, check, review, owner approval, land) with owner approval steps. The sources do not say what makes that faster; the kit's own ledger shows the slow parts were collisions, red heads, guessed limits and review rounds, not the model's speed. That is my reading of the ledger, not a source claim.

### The ten most valuable changes, ranked

1. Make every task start from a test that can fail and a named oracle (a reference system when one exists), because the verifier "had to be nearly perfect" ([D](https://www.anthropic.com/engineering/building-c-compiler), [E](https://www.anthropic.com/research/long-running-claude)).
2. Keep parallel builders on disjoint files in separate worktrees with a script-run merge, and build the kit itself that way, since collisions on one branch caused its red heads ([D](https://www.anthropic.com/engineering/building-c-compiler), [O](https://code.claude.com/docs/en/agent-teams)).
3. Give set-up a fast, per-agent test subset that every builder runs on the merged tree before each push ([D](https://www.anthropic.com/engineering/building-c-compiler)).
4. Add a short "tried and why it failed" note to each card that the retry must read, so no dead end is repeated ([E](https://www.anthropic.com/research/long-running-claude), [D](https://www.anthropic.com/engineering/building-c-compiler)).
5. Write a one-command "start the project and run one smoke test" line at set-up and make every build session run it first ([B](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents)).
6. Have builders keep test output short and put full logs in files, and fail fast rather than run for hours ([D](https://www.anthropic.com/engineering/building-c-compiler)).
7. Let a different, fresh reviewer read each risky card with "blockers only, skip style", and calibrate reviewers against verdicts the owner agreed with ([L](https://code.claude.com/docs/en/best-practices), [C](https://www.anthropic.com/engineering/harness-design-long-running-apps), [J](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
8. Record time, tokens and review rounds per card in `factory report`, then set the number of parallel cards (now 2) from that evidence, starting at 3 to 5 ([O](https://code.claude.com/docs/en/agent-teams), [G](https://www.anthropic.com/engineering/multi-agent-research-system)).
9. Put a review date on every skill and guard and remove what the current model no longer needs ([C](https://www.anthropic.com/engineering/harness-design-long-running-apps), [M](https://code.claude.com/docs/en/large-codebases)).
10. For large adopted projects, add an optional read-only "map this area" step and a code-search or language-server hook before building a repository map ([N](https://claude.com/resources/articles/how-claude-code-works-in-large-codebases-best-practices-and-where-to-start), [M](https://code.claude.com/docs/en/large-codebases), [Q search summary](https://aider.chat/docs/repomap.html)).

---

## Limits of this research

- Could not open (blocked host): arxiv.org, siliconangle.com, phys.org, ibm.com, kingy.ai, scientificamerican.com, leanprover-community.github.io, assets.claude.com, cursor.com, aider.chat, addyosmani.com, simonwillison.net. Everything said about them is from search summaries and is marked.
- I did not find an Anthropic page that says "two to three days". The "day and a half" figure is from the zeta post only.
- Dates on the Claude Code docs pages are not stated; the trends report page is undated.
- The Alpöge proof and its certification are reported by outlets I could not open; I have not verified them.
- Agent-team docs pages describe an experimental feature and a version that may change.
