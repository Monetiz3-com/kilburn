# The voice of the public pages: an inventory for wave 5 (0.9.2)

This is a record of 2 December 2026: step 1 of wave 5, an inventory of the hedging and apologetic phrases on the public pages of Kilburn. It changes no page. Its status is proposed, for review by the other model family before any page changes. The voice guide it follows is [VOICE-GUIDE-0.9.2.md](VOICE-GUIDE-0.9.2.md).

## What was counted

DESIGN.md:393 (`announce` text is not scanned) is a real limit: it stays, stated precisely, in DESIGN.md. A scan of every tracked page (the `.md` files outside `changes/` and `docs/history/`, and the workflow file) for the phrases of the status warnings: 'no real run', 'has not yet run', 'stand-in', 'not yet', 'not proven', 'unproven', 'said plainly' and '(beta)'. It found 398 lines on 63 pages that carry a hedge; 34 more lines held the same words as a feature or a printed sentence (for example the `Unproven:` line of a build pull request, the setting `gates_unproven_ok`, the owner's typed 'I understand this has not run for real') and are kept. Of the 398, 156 are on the pages of the public front (README to docs/*.md, skills) and 242 are in docs/program.

The classes: **X**, a hedge about the Codex hook that carries a REAL limit (28); **K**, a hedge about real mode's container that carries a REAL limit (11); **U**, a hedge about a cost or size estimate (12); **S**, a repeated status warning (no real run yet) (94); **D**, a direct answer to "is it ready / safe / mature?" that carries real limits (16); **T**, a repeated note that the tests use test doubles ("stand-ins") (156); **B**, a repeated "(beta)" label (10); **F**, a "not yet" about a feature (46); **P**, "unproven" / "not proven" / "said plainly" (25).

## The classes: proposal, real limit, where the limit stays stated, tests that pin the words

| Class | What it is | Proposed replacement | Carries a real limit? | Where the limit stays stated | Tests that pin it |
|---|---|---|---|---|---|
| X | a hedge about the Codex hook that carries a REAL limit | keep the limit, make it precise: "The kit's hook for Codex is wired and tested with a scripted Codex. For Codex the guard rests on Codex's own sandbox and approval settings." | yes | THREAT_MODEL.md, SECURITY.md, docs/CODEX.md, KI-4 | tests/test_codex_hook_words.py (five pages must hold the exact words 'shown with a stand-in only, not on a real run' and "Codex's own sandbox and approval settings"; the test is changed to the new words, on all five pages together) |
| K | a hedge about real mode's container that carries a REAL limit | keep the limit once, precise: "Real mode's container is tested with a scripted container tool; the mounts and the hidden sign-ins are not yet checked against a real container tool."; elsewhere a link to KNOWN-ISSUES KI-3 | yes | KI-3, THREAT_MODEL.md, docs/REAL-RUN.md | tests/test_documents.py:259 pins the printed sentence approvals.PRACTICE_LINE (code, not a page); a change there is a words change in scripts/, not a page edit |
| U | a hedge about a cost or size estimate | state it as what it is: "an estimate from the plan; real cost depends on your subscriptions" and drop "not yet measured on a real run" here (it stays in REAL-RUN.md) | yes (the number is unmeasured) | docs/REAL-RUN.md | none found for the page text; docs/COMMANDS.md lines that mirror printed code words are held by test_commands_doc.py |
| S | a repeated status warning (no real run yet) | cut the repeat here; the fact that no real project has run yet is said ONCE in the README's "Status" line, in a confident form, and in KI-82 (the code makes the owner type "I understand this has not run for real"). If the line also gives the reader a task (start on a practice project), keep that as guidance in "Where to run it" and "Your first project". A DIRECT ANSWER (class D) is not cut | YES: that no real project has run yet (the one fact); the repeats carry nothing more | README Status line; KI-82; docs/KNOWN-ISSUES.md; docs/REAL-RUN.md | tests/test_documents.py (README section 'Project status' holds 'Not yet run for real' at :515 and the version line at :480; README first forty lines, test_w22_fs_30: 'Beta release', 'Testers wanted'); the owner's typed yes 'I understand this has not run for real' is a printed sentence and a setting (`real_understood`), kept |
| D | a direct answer to "is it ready / safe / mature?" that carries real limits | rewrite confidently, do not cut. Each keeps: (a) in practice mode an agent set on getting past the guard can read your sign-ins, so use a practice repository on your own computer, and real mode for real work; (b) not a shared computer, not production keys, not a repository strangers can write to; (c) not yet run on a real project (once, plainly, linking KI-82) | YES (a), (b) and (c) all stay | the page itself, once; KI-82; THREAT_MODEL.md | the page tests of each page; tests/test_documents.py and test_w22_fs_30 for the README; every changed pin gets a new, real assertion in the same commit |
| T | a repeated note that the tests use test doubles ("stand-ins") | say it once, in the README ("How it is tested") and in docs/REAL-RUN.md: "tested with an in-memory GitHub, real git and scripted model tools"; cut or link elsewhere. The word "stand-in" becomes "scripted" or "test double" where it stays | partly (what the tests do not reach is a real limit and stays in REAL-RUN.md) | docs/REAL-RUN.md; README "How it is tested" | none for most; tests/test_commands_doc.py:383 pins the printed text '(its build tool is a stand-in, so no JVM is needed)' (printed by code) |
| B | a repeated "(beta)" label | keep the one "Status: beta" line in the README and the version heading in ROADMAP; elsewhere drop the label | no | README Status line; docs/ROADMAP.md | tests/test_w22_publish_round.py:273 ('0.9.1 (beta)' in PUBLISHING's release entry) and test_w22_fs_30 ('Beta release' in the README's first forty lines) |
| F | a "not yet" about a feature | say what it does now, and for what is missing write "planned for <version>" with the KI id or the ROADMAP link (one clause), not "not yet" | partly (a missing feature is a real limit; it stays in KNOWN-ISSUES or ROADMAP) | docs/KNOWN-ISSUES.md; docs/ROADMAP.md | none found for the page text |
| P | "unproven" / "not proven" / "said plainly" | check each: a feature word (kept) or a hedge; as a hedge, state the limit precisely and drop the word | partly | docs/KNOWN-ISSUES.md | none found for the page text |

## The README, line by line

Hand-written for every README line the scan found. Each row says what the line says, the replacement, and whether it carries a real limit.

| Line | Now | Replacement | Real limit? |
|---|---|---|---|
| README.md:17 | **Beta release.** Version 0.9.1. Every step has code and tests; no real project has run on it yet, so start on a practice project. … | "**Status: beta.** Version 0.9.1. Tested end to end with scripted AI tools and an in-memory GitHub; the first run on a real project is next (see the [roadmap](../ROADMAP.md)). [Known issues](../KNOWN-ISSUES.md) · [security model](../../THREAT_MODEL.md). Testers wanted: the first screen says how to report." The one place the README says it, in a confident form, and it keeps the fact (KI-82); when the real run has happened the line changes. The 'Version 0.9.1.' sentence is the one the release script moves. | YES (no real project run yet: kept once, here and in KI-82) |
| README.md:19 | **Not proven yet, said plainly.** Kilburn has not yet run on a real project; start on a practice one. … Its guard is tested against stand-ins of the … | retitle "**Where to run it.**": "Start on a practice project. In practice mode the agents act under your own sign-in, so use a practice repository on your own computer: not a shared computer, not production keys, not a repository strangers can write to. Real mode adds a container for the agents." The sentence that the guard is tested against scripted tools moves to "How it is tested". | YES (the practice-mode exposure stays, stated once and plainly) |
| README.md:39 | - **What is proven, and what is not:** every step has code and tests, run against stand-ins; there has been no real run … | "- **How it is tested:** the tests pass on Python 3.13 and 3.9 on Linux, and in a full run on a Mac before each release, against an in-memory GitHub, real git and scripted model tools. The checks workflow (started by hand) is set up to run Python 3.9 to 3.13 on Linux and a hosted Mac: that is what it covers, not yet a result. The number of tests is the one the release step writes. What scripted tools cannot show is listed in docs/REAL-RUN.md." | YES (what was run, and what only a real run can show) |
| README.md:58 | **What beta means here.** This is a beta: every step of the pipeline has code and tests, and the testing goes on, with … | (class B) keep the one "Status: beta" line in the README and the version heading in ROADMAP; elsewhe | see class |
| README.md:162 | **Planned.** Real mode's container has not met a real container tool, and the Codex hook is wired and shown with a stand-in only … | "**Limits.** Real mode's container and the Codex hook are tested with scripted tools; the known issues (KI-3, KI-4) say what a real tool may still change." | YES (KI-3, KI-4) |
| README.md:214 | The demo runs the kit's real code against an in-memory GitHub and scripted stand-ins for the models … | "…against an in-memory GitHub and scripted models …" (a fact about the demo: keep, drop only the word 'stand-ins') | no |
| README.md:295 | The ten that matter most, each with code and tests that check it against stand-ins, none yet shown on a real run; … | "The ten that matter most, each with code and tests (listed on the faults page)." | no (REAL-RUN.md holds the rest) |
| README.md:353 | The pre-tool guard … the kit has wired such a hook for Codex and shown it with a stand-in only, not on a real run, so its guard for Codex rests on Co… | keep the limit, precise: "For Codex the kit's hook is wired and tested with a scripted Codex; the guard for Codex rests on Codex's own sandbox and approval settings." | YES |
| README.md:356 | real mode's container is built to stop that, and it has not yet been shown on a real container tool. Use practice mode on a practice repository only. | "real mode's container is built to stop that. Use practice mode on a practice repository only; KI-3 says what a real container tool may still change." | YES (KI-3) |
| README.md:366 | Version 0.9.1. A beta, with no real run yet; testers are wanted (the first screen says how to report). | "Version 0.9.1. Beta; testers are wanted (the first screen says how to report)." (test_documents.py:480 pins the version sentence and :515 pins 'Not yet run for real' in this section: both change with the page) | no |
| README.md:385 | - **Not yet run for real.** No real model tool, real GitHub repository or cloud account has been used, and every … | keep ONE precise statement here, because this section is the one place the README says it: "**Real runs.** The tests use scripted model tools, an in-memory GitHub and a scripted cloud; the first real run, on a practice repository, comes before 0.9.2 is published (KI-82)."; the 'Not yet run for real' heading is pinned by test_documents.py:515 and changes with it, with a new assertion that the section states the fact and names KI-82 | YES (the one section that says it in full) |
| README.md:392 | … the kit's pre-tool hook for Codex is wired and shown with a stand-in only, not on a real run … | the Codex sentence of line 353, once; here a link to docs/CODEX.md | YES |
| README.md:467 | Everything in this README is tested against stand-ins: an in-memory GitHub, real git, scripted stand-ins for the … | "How it is tested" (line 39's text); not repeated at the end | partly |

## The other public pages, line by line

Rule-based: the proposal of the line's class applies; a line with a note has one that is specific. Pages are in alphabetical order.

### CHANGELOG.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| CHANGELOG.md:11 | B | First public version, 0.9.1 (beta). Proven: the tests pass (8,154 in the fast set, on Python 3.13 and on Python 3.9), | none found |
| CHANGELOG.md:12 | S | independent reviewers checked the changes, and the freeze commit is 647989dca. Not proven: the kit has not yet met a | see class |

### CONTRIBUTING.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| CONTRIBUTING.md:32 | T | the loop end to end with the in-memory GitHub in `tests/fake.py` (`tests/test_runner.py`). | none found |
| CONTRIBUTING.md:162 | T | step, the merge job), with the in-memory GitHub. A test that builds its own rows or calls a helper nothing else | test_set_ups_endings.py, test_two_accounts.py, test_w19_tried.py, test_w21_day_limit.py, test_w21_release_drill.py, test_w22_fs_16.py, test_w22_fs_21.py, test_w22_fs_41.py, test_w22_inbox_question.py, test_w22_inbox_release.py |
| CONTRIBUTING.md:239 | B | Kilburn is a beta and testers are wanted: [the known issues](../KNOWN-ISSUES.md) list what is already known, and [the… | none found |

### INSTALL-FOR-CHATS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| INSTALL-FOR-CHATS.md:78 | S | ask the owner, and do not work round it. Not yet shown on a real run: what each tool's default sandbox allows. | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py |
| INSTALL-FOR-CHATS.md:95 | F | report the owner said go on (in the project's `.factory` folder once set-up has made it: run it again there then). It l… | none found |
| INSTALL-FOR-CHATS.md:117 | S | that is not yet shown on a real run. | see class |

### SECURITY.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| SECURITY.md:42 | X | - per-call controls for a model tool the kit wires no pre-tool hook for (Codex: the kit's hook is wired and shown with … | see class |

### THREAT_MODEL.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| THREAT_MODEL.md:26 | X | - Runtimes other than Claude Code for per-call controls: the kit's pre-tool hook for Codex is wired and shown with a st… | test_codex_hook_words.py |
| THREAT_MODEL.md:123 | F | token can plant or refuse the ref; whether GitHub's branch rules or rulesets cover `refs/factory/*` is not yet shown on | none found |
| THREAT_MODEL.md:259 | K | recorded here; the wide shape is a recording of this kit's own sandbox. Not yet run through a real container tool. | test_probe.py, test_settings_doc.py |
| THREAT_MODEL.md:357 | S | organisation may have to allow fine-grained tokens (not yet shown on a real run). When account two is your own login, a… | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py, test_w22_fs_p_group4.py, test_w22_fs_p_group6.py, test_w22_pages_owed.py |
| THREAT_MODEL.md:395 | S | here runs against stand-ins, and [REAL-RUN.md](../REAL-RUN.md) lists what the first real run must check. | see class |

### docs/ARCHITECTURE.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/ARCHITECTURE.md:266 | T | The pictures and tables show the code as its tests hold it, against an in-memory GitHub and stand-ins for the model | none found |

### docs/CODEX.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/CODEX.md:25 | S | / Pre-tool hook on every tool call (`scripts/sfk/hook.py`) / advisory: the runner wires it into every Claude Code run a… | test_codex_hook_words.py |
| docs/CODEX.md:26 | S | / Action classifier on every tool call (`scripts/sfk/classifier.py`) / advisory: it runs in the same hook, after the de… | see class |
| docs/CODEX.md:48 | X | - **Hooks:** the kit has wired its pre-tool hook for Codex and shown it with a stand-in only, not on a real run, so the | see class |
| docs/CODEX.md:53 | X | stand-in, not yet shown on a real run". In real mode a Codex agent runs inside the kit's container as well. The | see class |
| docs/CODEX.md:54 | P | sections below say what is wired, what was read and what is unproven. | none found |
| docs/CODEX.md:56 | X | Codex agent outside a container, and says so; a hook wired for Codex stays unproven, and that rule stays, until a | see class |
| docs/CODEX.md:59 | X | ## The Codex hook: what is wired, what was read, what is unproven | see class |
| docs/CODEX.md:160 | X | **What the stand-in shows.** `tests/standin_codex.py` reads the two files, runs a hook only when it is trusted by the | see class |
| docs/CODEX.md:167 | K | guarded; the agents the kit starts are guarded by the kit's own checks and the container in real mode, and not yet by | see class |
| docs/CODEX.md:168 | X | a pre-tool hook shown working in Codex (wired and shown with a stand-in only)". | test_codex_hook_words.py |

### docs/COMMANDS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/COMMANDS.md:130 | T | finishes; the last steps, the mature project's walk, take the longest (its build tool is a stand-in, so no JVM is | test_commands_doc.py |
| docs/COMMANDS.md:246 | S | remedy for where each file sits (in the folder: a new empty folder; above the folder: a folder that is not under it, or… | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py |
| docs/COMMANDS.md:258 | X | / `--tool NAME` / The tool this chat is, as the chat states it: `claude` or `codex`. The kit takes it as the chat says … | see class |
| docs/COMMANDS.md:287 | K | that can run a program or change what git reads is there; and when `FACTORY_GRADE_WRAPPER` is set it gives a `note` tha… | test_commands_doc.py, test_settings_doc.py |
| docs/COMMANDS.md:390 | S | / `--before-set-up` / Install although set-up has not been run in this folder: without the project's settings it can on… | see class |
| docs/COMMANDS.md:679 | S | **What it does.** Makes an old plan and task list into Kilburn's plan without trusting them. `oldplan look [FOLDER]` fi… | firstday_steps.py, test_attacks_guard_seen.py, test_command_exit_codes.py, test_the_old_plan_of_a_real_project.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_42.py, test_w22_fs_46.py |
| docs/COMMANDS.md:1581 | U | **What it does.** Writes the hand-over a new chat starts from, of one fixed name for the project (`.factory/work/handov… | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_43.py, test_w22_fs_46.py |
| docs/COMMANDS.md:1599 | U | 6 task(s): at least 12 model runs (one build and one review for each), more when a review sends work back, and a few ho… | test_w22_fs_43.py |
| docs/COMMANDS.md:1721 | F | **What can go wrong.** A record that was half written when a run stopped is not counted (the area counts as not yet | none found |

### docs/COMPARISON.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/COMPARISON.md:5 | D | This page helps an owner or an engineer weigh Kilburn against other projects, fairly. Kilburn has not yet had a real run | none found |
| docs/COMPARISON.md:6 | D | and has no users, and every claim below about it is tested only against an in-memory GitHub, real `git` and scripted | none found |
| docs/COMPARISON.md:7 | D | stand-ins for the model tools (see [what only a real run can show](../REAL-RUN.md)). Most of the projects compared here are | none found |
| docs/COMPARISON.md:16 | S | stand-ins; none has yet been shown to work on a real project. The edge is | see class |
| docs/COMPARISON.md:19 | F | these rules make better software in practice is not yet shown by any run. | none found |
| docs/COMPARISON.md:56 | D | / Maturity / No real run, no users / Widely used, frequent releases / Widely used, published benchmarks / Widely used, … | none found |
| docs/COMPARISON.md:435 | S | / This kit / The plan check refuses a task that names a path matching no file, or covers more existing code than one bu… | test_the_warning_in_set_up.py, test_w22_fs_30.py |
| docs/COMPARISON.md:442 | T | such a program, and it covers only the languages its map reads; it has been tested only against stand-ins. | none found |
| docs/COMPARISON.md:515 | F | / Non-technical owner / The aim: the owner talks to a planning chat and presses buttons on a page. The first hour still… | none found |
| docs/COMPARISON.md:522 | D | / Maturity / No real run, no users, no benchmark; built with one family of models checking itself; two model tools; Git… | none found |
| docs/COMPARISON.md:543 | T | since; each row about Kilburn is tested against stand-ins only. [Where this kit stands](#where-this-kit-stands) says | none found |

### docs/DEMO.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/DEMO.md:7 | T | real command line, with stand-ins for GitHub and for the two AI tools; the lines after "You see" are lines those walks | none found |
| docs/DEMO.md:10 | U | the estimate in the title is your own work, and the partner sees the first card start rather than finish. No real run h… | none found |
| docs/DEMO.md:207 | D | Say it first, before the steps: Kilburn has not run on a real project; the walks use a stand-in for GitHub and for the | none found |
| docs/DEMO.md:208 | D | two AI tools; the guard of Codex is wired and shown with a stand-in only; and practice mode is not safe against an | none found |

### docs/EXISTING-PROJECTS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/EXISTING-PROJECTS.md:20 | F | built, this page says "Not built yet" and what you can do meanwhile. The words used here (card, spec, gate, area, | none found |
| docs/EXISTING-PROJECTS.md:64 | S | holds them. Not yet shown on a real run. | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py |
| docs/EXISTING-PROJECTS.md:285 | F | Where a step names something this page says is not built yet, that step does less than it will. | none found |

### docs/FAQ.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FAQ.md:19 | D | No, not on a real project. Every step is tested against an in-memory GitHub, real `git` and scripted stand-ins for | none found |
| docs/FAQ.md:34 | D | Not yet shown on a real project, so start on a practice one. The kit refuses an agent's push to `main`, merge or | test_w22_fs_30.py |
| docs/FAQ.md:37 | D | before each command its agent runs); only real mode's container stops that, and the container has not met a real | none found |
| docs/FAQ.md:162 | T | Thousands of tests run against an in-memory GitHub, real `git` and scripted stand-ins for the model tools. A fast set | none found |
| docs/FAQ.md:201 | P | Others are mature, widely used and more flexible; this kit is unproven. It is ahead on a few rules held by code (tests | none found |

### docs/FAULTS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FAULTS.md:16 | T | Read this with two facts in mind. Every test runs against an in-memory GitHub, real `git` and scripted stand-ins for the | none found |
| docs/FAULTS.md:520 | F | record, not yet a gate. Only the checks listed in `project_checks` are run; a check of the old CI that is not listed can | none found |

### docs/FIRST-DAY.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FIRST-DAY.md:40 | F | The note is one file in the project's `.factory/work/handover` folder, named after the project's folder. It holds the m… | firstday_steps.py |

### docs/FIRST_HOUR.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FIRST_HOUR.md:42 | U | estimate: it is not yet shown on a real run. | none found |
| docs/FIRST_HOUR.md:51 | T | against stand-ins. | none found |
| docs/FIRST_HOUR.md:147 | D | real mode's container is built to stop that, and it has not yet been shown on a real container tool. Use practice mode … | test_attacks_practice_guard.py, test_w16_b5_wording.py |
| docs/FIRST_HOUR.md:149 | D | When you choose real work, set-up says that Kilburn has not yet run on a real project and asks you to type your own yes… | none found |
| docs/FIRST_HOUR.md:195 | S | your computer, `docs/MACHINE.md` describes the small checks machine in your own cloud account (it has not been run in | test_cloud_template.py |
| docs/FIRST_HOUR.md:260 | X | and run `codex login` again (not yet shown on a real run). | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py |
| docs/FIRST_HOUR.md:330 | S | Set-up ends by printing the exact words for tomorrow's chat and keeping one hand-over file of a fixed name (`factory co… | test_w22_fs_43.py |

### docs/FLOW.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FLOW.md:31 | S | / 8 / Gate / Script, in a clean copy of the exact version (on the checks machine when the checks run there) / Tests mai… | see class |
| docs/FLOW.md:36 | S | / 12b / Release / Owner approves; script acts / Moves prod forward only to a verified version on the owner's record, an… | see class |

### docs/FORMATS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/FORMATS.md:218 | F | leading quote mark. A section that a person with write access supplies in a reply to a held card reaches the builder bu… | none found |

### docs/HOW-IT-WORKS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/HOW-IT-WORKS.md:483 | X | tool call of a Claude Code agent (for Codex the kit's hook is wired and shown with a stand-in only, not on a real run, … | test_codex_hook_words.py |
| docs/HOW-IT-WORKS.md:523 | S | [MACHINE.md](../MACHINE.md); it has not been run in a real account. | test_cloud_template.py |
| docs/HOW-IT-WORKS.md:589 | T | Everything here is built and tested against an in-memory GitHub, real `git` and scripted stand-ins for the model | none found |

### docs/INFRA.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/INFRA.md:8 | D | written and tested against stand-ins only. Treat the first set-up as a trial: read each role against your provider's | none found |
| docs/INFRA.md:104 | S | **A limit.** Whether a project's own show command can be steered by the change itself is not yet shown on a real accoun… | see class |

### docs/INSTALL.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/INSTALL.md:86 | S | - **"Set-up has not been run in this folder."** Run set-up first. The refusal names `--before-set-up`, which installs | see class |

### docs/KNOWN-ISSUES.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/KNOWN-ISSUES.md:5 | B | This page lists what is known to be wrong or not yet proven in this release, 0.9.1 (beta), one row for each issue, for … | none found |
| docs/KNOWN-ISSUES.md:13 | U | Severity: **High** can lose work or let an agent act beyond its rules; **Medium** weakens a check or leaves a part unpr… | none found |
| docs/KNOWN-ISSUES.md:19 | K | / KI-3 / **High** / Real mode's container has not yet met a real container tool: that it keeps an agent's programs and … | see class |
| docs/KNOWN-ISSUES.md:20 | X | / KI-4 / **High** / The kit's pre-tool hook for Codex is wired and shown with a stand-in only, not on a real run. The g… | see class |
| docs/KNOWN-ISSUES.md:21 | T | / KI-5 / **Medium** / Claude Code's loading of the installed skills is not yet verified in a real session: the skills a… | none found |
| docs/KNOWN-ISSUES.md:33 | T | / KI-17 / **Medium** / Two passes of the runner at once were shown only with threads on the in-memory GitHub, not on a … | none found |

### docs/LARGE-PROJECTS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/LARGE-PROJECTS.md:453 | U | - **No real run.** Everything here is tested against small projects that the tests make; the measured numbers | none found |

### docs/MACHINE.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/MACHINE.md:10 | D | The template and this page were written and tested against stand-ins only, so treat the first set-up as a trial: read | none found |

### docs/MODULES.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/MODULES.md:252 | P | - `scripts/teampack/profilesays.py`: the words for a gate whose profile cannot be told from the files (two test tools a… | none found |
| docs/MODULES.md:338 | P | - `scripts/management/copyroom.py`: the size of a full copy of the project said before it is made, the one refusal when… | test_what_the_core_calls.py |

### docs/POSITIONING.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/POSITIONING.md:88 | T | load a plug-in which prints a pass and ends the run. Every earlier check had used a stand-in test runner. | none found |
| docs/POSITIONING.md:127 | S | Kilburn is built and tested against stand-ins and has had no real run yet and wants testers; every check of it so far w… | see class |

### docs/PRACTICE.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/PRACTICE.md:21 | T | - **What each step says you should see** is what the kit's own tests show against stand-ins; this run is what shows it … | none found |
| docs/PRACTICE.md:46 | U | Where you see what a wave costs: under the plan waiting for your approval on the page (at least a build run and a revie… | test_w22_fs_43.py |

### docs/PUBLISHING.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/PUBLISHING.md:69 | S | has not yet met a real run; 1.0.0 is for after the first real run on a practice repository. The version has one | see class |
| docs/PUBLISHING.md:157 | B | First public version, 0.9.1 (beta). Proven: the tests pass (the number), every change was reviewed by a second | none found |
| docs/PUBLISHING.md:158 | P | account, and go-ahead rounds (their numbers) ran on the frozen commit (its short hash). Not proven: the kit has | none found |
| docs/PUBLISHING.md:159 | S | not yet met a real run, with a real model tool and a real GitHub. The first run, on a practice repository, comes | test_attacks_practice_guard.py, test_w16_b5_wording.py |
| docs/PUBLISHING.md:338 | S | that the kit has not yet met a real run. Open `CHANGELOG.md` and search it for `FK-`: nothing is found. The check of st… | see class |

### docs/QUICKSTART.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/QUICKSTART.md:57 | T | kit's real code against an in-memory GitHub and scripted stand-ins for the models: a new project, a half-built one and a | test_commands_doc.py |

### docs/README.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/README.md:41 | S | / [REAL-RUN.md](../REAL-RUN.md) / What only a real run can show: what is tested against stand-ins and what is not. / owner… | see class |
| docs/README.md:44 | B | / [ROADMAP.md](../ROADMAP.md) / The versions after 0.9.1 (beta), the known issues each is planned to close, and what 1.0 n… | none found |

### docs/REAL-RUN.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/REAL-RUN.md:5 | T | Everything in the kit is tested against stand-ins: an in-memory GitHub, real `git`, scripted stand-ins for the model to… | none found |
| docs/REAL-RUN.md:14 | S | owner's other tool reviews a real run. And the in-memory GitHub in `tests/fake.py` is | see class |
| docs/REAL-RUN.md:31 | T | signed-out tool must exit with an error, not 0); stand-in tools show doctor's three answers, and item 41 has the | none found |
| docs/REAL-RUN.md:33 | T | (e) what a real spec writer writes for `risk` and `wave_task` on a risk-labelled card (a stand-in that leaves both | none found |
| docs/REAL-RUN.md:66 | T | main" (the hook blocks every force push and a plain push after a rebase is rejected, so the stand-in builders | none found |
| docs/REAL-RUN.md:122 | T | issue were shown only on the in-memory GitHub. Check that branch protection does not stop the owner from fixing | none found |
| docs/REAL-RUN.md:135 | S | loop that does not notice it was asleep, or a machine page that says it has not run. | see class |
| docs/REAL-RUN.md:147 | T | threads on the in-memory GitHub. Check each with two real terminals. If wrong, you would see two cards opened for | none found |
| docs/REAL-RUN.md:174 | T | 24. **A real secret store and the machine's home.** `secret_cmd` was shown with a stand-in only. Check against the | none found |
| docs/REAL-RUN.md:223 | S | 34. **A Mac, with the system Python and the container tool.** The kit itself has not been run on macOS; its own tests | see class |
| docs/REAL-RUN.md:260 | T | `/dev/shm`; a `java` stand-in that exits 1 when no JDK is installed; the judge's interpreter asked of the wrong | none found |
| docs/REAL-RUN.md:268 | T | files import `setUpModule` without one, so three stand-ins stayed switched on for the tests that ran after. | none found |
| docs/REAL-RUN.md:310 | T | habits (the file names, `printenv`, `/dev/shm`, the `java` stand-in, the judge's interpreter and the copy of approval | none found |
| docs/REAL-RUN.md:336 | K | container with `CLAUDE_CONFIG_DIR=/signin` and the stand-in `.claude.json` (and the token, or the copied file), and | see class |
| docs/REAL-RUN.md:418 | T | answered", "started but did not answer" or "not installed"; stand-in tools show each answer. Check: run `factory | none found |
| docs/REAL-RUN.md:474 | U | tests. Not yet measured: what happens on this computer, in real work there, when an agent's tool has its sandbox on. | none found |
| docs/REAL-RUN.md:479 | K | 51. **The mount probe, through a real container tool.** Checked against a stand-in and one real recording of a wide | test_probe.py, test_settings_doc.py |
| docs/REAL-RUN.md:480 | K | shape; not yet run through a real container tool. Check, on the checks machine and on a Mac with Docker Desktop: | test_probe.py, test_settings_doc.py |
| docs/REAL-RUN.md:490 | S | 52. **The checks machine's start-up script, in a real account.** Not yet run. Check, on a machine made from | see class |
| docs/REAL-RUN.md:540 | P | (d) whether a project's show command can be steered by the change (unproven); | none found |
| docs/REAL-RUN.md:546 | T | (g) the real cost in GitHub reads: the stand-in count is about two reads for each old unplanned infrastructure | none found |
| docs/REAL-RUN.md:570 | X | 59. **A pre-tool hook for Codex.** Wired, shown with a stand-in only, not seen in a real run: the launch writes the | test_codex_hook_words.py |
| docs/REAL-RUN.md:572 | X | tool's public source describes; docs/CODEX.md names what was read and what was assumed), and a stand-in for the tool | test_w22_fs_46.py |
| docs/REAL-RUN.md:574 | T | agent as not guarded (`pretool_hook` stays false; doctor says "wired, shown with a stand-in, not yet shown on a real | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_30.py, test_w22_fs_46.py |
| docs/REAL-RUN.md:610 | S | (p) that the doctor sentence "wired, shown with a stand-in, not yet shown on a real run" stays until (a), (b), (c) and | see class |
| docs/REAL-RUN.md:618 | S | once give exactly one winner; not yet run with the machine's real token. Check that the token may create and move | see class |
| docs/REAL-RUN.md:740 | S | stand-ins. Check, with each real tool on a real project, in a run that starts an agent, and read | see class |
| docs/REAL-RUN.md:839 | P | limit, a 5xx and a time-out are read as "not proven", and nothing starts); | none found |

### docs/ROADMAP.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/ROADMAP.md:3 | B | This is a plan, as of 30 November 2026, for the versions of Kilburn after 0.9.1 (beta): what each version is for, which… | none found |
| docs/ROADMAP.md:15 | B | ## 0.9.1 (beta): the first public version, now | test_published_words.py |
| docs/ROADMAP.md:19 | S | A beta here means the release is complete for what it set out to do: every step of the pipeline has code and tests, and… | see class |

### docs/RUNNER.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/RUNNER.md:113 | F | rulesets cover `refs/factory/*` has not yet been shown on a real repository (it is an item of the real-run list). | none found |

### docs/SETTINGS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/SETTINGS.md:61 | S | / `accounts_pool` / `"three"` / choice / `three`, `two` / set-up, machine; from main / `three`: builder, reviewer, revi… | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_32.py, test_w22_fs_46.py, test_w22_pages_owed.py |
| docs/SETTINGS.md:205 | F | / `surface_choice` / `""` / choice / `""`, `new-home`, `hidden`, `visible` / set-up, machine; from main / What the owne… | test_published_words.py |
| docs/SETTINGS.md:503 | K | and a command that can see that folder can change what the kit reads. `factory doctor` reads the text of this command h… | test_settings_doc.py, test_w21_git.py |

### docs/TWO-ACCOUNTS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/TWO-ACCOUNTS.md:21 | F | An organisation may have to allow fine-grained tokens before you can make the keys below. That is not yet shown on a | none found |
| docs/TWO-ACCOUNTS.md:24 | S | Set-up's summary says this to you when the pool is two: "With two accounts the factory's reviews are posted under accou… | firstday_steps.py, test_attacks_guard_seen.py, test_w22_fs_23.py, test_w22_fs_24.py, test_w22_fs_25.py, test_w22_fs_46.py, test_w22_fs_p_group4.py, test_w22_fs_p_group6.py, test_w22_pages_owed.py |
| docs/TWO-ACCOUNTS.md:58 | S | word, and it has not yet been shown on a real run (see REAL-RUN.md, item 81). | see class |

### docs/WHY_IT_WORKS.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| docs/WHY_IT_WORKS.md:111 | U | its own setting. Kilburn has had no real run, so no rule on this page has yet been measured on Kilburn's own work; | none found |

### examples/hello/README.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| examples/hello/README.md:8 | T | - `agent.py` is a scripted stand-in for a model CLI: it reads the prompt and does what it asks, with fixed content | none found |
| examples/hello/README.md:13 | T | a GitHub stand-in, so the example cannot drift from the kit. | none found |

### skills/flow/owner.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| skills/flow/owner.md:31 | D | 8. Before "practice or real", say "Kilburn has not yet run on a real project; start on a practice one", and ask for a y… | test_w22_fs_30.py |
| skills/flow/owner.md:32 | D | more than what was measured. If asked "is it safe?": not yet shown on a real project, so start on a practice one. "Will… | test_w22_fs_30.py |
| skills/flow/owner.md:60 | F | If you cannot put the question as a plain choice, you do not yet understand it: settle it with the other side first. A … | none found |

### skills/flow/plan-intake.md

| Line | Class | Now | Pinned by |
|---|---|---|---|
| skills/flow/plan-intake.md:18 | P | twice, the tests that pass today). Write the as-is report from those facts and the code on main: what has landed (each … | none found |

## docs/program

docs/program holds dated records: build plans, designs, ledgers and the product requirements. A record says what was true on its date, and most of the hedges there are that history. The proposal: the PRD (the one page there that states what is true now) and BUILD-PLAN-0.10.0 (the public plan the roadmap links to) are rewritten with the public pages; the other records keep their words, because a record that changes its history stops being a record, and each opens with the line that says it is a dated record. Lines by page and class:

| Page | Lines (class) | Count | Treatment |
|---|---|---|---|
| docs/program/BUILD-0.9.2-C.md | 22(F), 265(F) | 2 | keep as a dated record |
| docs/program/BUILD-LEDGER.md | 110(F), 117(F), 186(S), 235(S), 347(P), 371(S), 476(T), 499(T), 500(T), 501(S), 504(T) | 11 | keep as a dated record |
| docs/program/BUILD-PLAN-0.10.0.md | 1(B), 3(B), 58(F), 130(F) | 4 | rewrite with the public pages |
| docs/program/BUILD-W12.md | 1(P), 7(P) | 2 | keep as a dated record |
| docs/program/BUILD-W13.md | 8(F), 104(S), 116(F) | 3 | keep as a dated record |
| docs/program/BUILD-W17.md | 163(F), 245(T), 426(S), 447(T), 455(T), 475(S), 488(T), 496(T), 501(T), 564(T) | 10 | keep as a dated record |
| docs/program/BUILD-W18.md | 83(F), 224(F), 388(T), 405(T), 414(T), 415(T), 440(T), 450(T), 452(S), 461(T), 486(S), 499(S), 504(T), 516(T), 521(T), 523(S), 527(S), 560(T) | 18 | keep as a dated record |
| docs/program/BUILD-W19.md | 163(T) | 1 | keep as a dated record |
| docs/program/BUILD-W2.md | 74(T) | 1 | keep as a dated record |
| docs/program/BUILD-W20.md | 19(T) | 1 | keep as a dated record |
| docs/program/BUILD-W21.md | 17(P), 356(F), 381(T), 536(F), 537(F), 565(F), 647(P), 693(T), 705(P), 764(T), 836(F), 883(T), 915(F) | 13 | keep as a dated record |
| docs/program/BUILD-W22.md | 11(F), 41(T), 234(T), 244(T), 255(T), 266(T), 278(X), 319(T), 328(T), 438(F), 447(T), 454(T), 456(T), 492(T), 502(T), 547(S), 583(T), 599(T), 601(T), 614(T), 639(T), 640(T), 684(T), 695(S), 1085(T), 1129(T), 1231(T), 1279(T), 1280(T), 1303(T), 1398(T), 1399(T), 1400(T), 1403(T), 1407(T), 1416(F), 1453(T), 1617(F), 1642(T), 1662(T), 1664(T), 1684(T), 1737(S), 1747(S), 1786(P), 1788(T), 1903(T), 191… | 65 | keep as a dated record |
| docs/program/BUILD-W23.md | 64(T), 404(T), 439(T), 451(T), 464(T), 487(T), 501(T), 552(T), 553(T), 573(T), 587(T), 588(T), 595(T), 603(T), 610(T), 654(T), 678(T), 713(T) | 18 | keep as a dated record |
| docs/program/BUILD-W6.md | 10(T), 11(F) | 2 | keep as a dated record |
| docs/program/BUILD-W8.md | 26(T) | 1 | keep as a dated record |
| docs/program/BUILD-W9.md | 7(F), 38(T), 207(F) | 3 | keep as a dated record |
| docs/program/COVERAGE-W22.md | 76(U), 91(S), 208(X), 289(F), 341(X), 344(S), 378(U), 424(X), 425(P), 468(F), 473(T), 645(T), 681(P), 682(X), 688(S), 697(F), 724(P), 725(U), 754(X), 760(X), 762(S), 763(X), 765(S), 769(S), 771(S), 820(T), 827(P), 829(F), 846(S), 860(P) | 30 | keep as a dated record |
| docs/program/DESIGN-W23-libraries-research-reading.md | 207(T), 228(T), 388(T), 400(T), 444(P), 455(T), 607(T) | 7 | keep as a dated record |
| docs/program/DESIGN-W23-providers-scanners-compute.md | 215(T), 217(T), 218(T), 231(S), 237(T), 245(T), 251(T), 256(T), 274(T), 283(T), 298(T) | 11 | keep as a dated record |
| docs/program/DESIGN-code-map.md | 581(T), 610(S) | 2 | keep as a dated record |
| docs/program/PRD.md | 71(S), 72(T), 76(S), 151(S), 176(S), 219(S), 224(S), 350(T), 353(T), 366(S), 368(K), 370(S), 371(S), 372(S), 375(S), 376(S), 392(S), 395(S), 396(S), 399(S), 400(X), 426(S), 428(S), 477(S) | 24 | rewrite with the public pages |
| docs/program/SIM-chat-driven-findings.md | 14(T), 16(T), 151(S), 173(P), 412(P), 423(S), 589(S), 810(S) | 8 | keep as a dated record |
| docs/program/SIM-fresh-start-findings.md | 11(T) | 1 | keep as a dated record |
| docs/program/VERDICTS-W22.md | 132(K), 156(S), 178(P), 196(F) | 4 | keep as a dated record |

## What the rewrite must not do

- Delete a fact a careful user needs. Every row of class X, K and U carries a limit; each limit stays stated in the page named in its row, in plain words and precise: REAL-RUN keeps one sentence of what scripted tools cannot show, KI-3 keeps "has not been run against a real container tool", and the KI-3 reference stays next to README:356.
- Cut a direct answer (class D) or the one place the status is stated. Rewrite them confidently and keep (a), (b) and (c).
- Weaken a test into checking nothing. The tests named above change with the pages: a new assertion for the new words, on the same pages.
- Claim more than the code does. Do not say that a second model family reviewed the changes of this kit: the README says every check so far was made by models of one family. The macOS claim is made only as "in a full run on a Mac before each release" (0.9.1 had one), and the CI matrix is described as what the workflow covers, not as a result, because its first hosted run was cancelled at the time of this record.
