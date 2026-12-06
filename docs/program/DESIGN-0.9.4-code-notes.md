# 0.9.4: notes on what the code means, beside the code map (design, no code)

This is a plan, as of 5 December 2026, for notes on what the code means, kept beside the code map, in 0.9.4; status: planned, nothing built. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

> **Status: a design for 0.9.4. Nothing in this page is built.** The sizes and costs below are estimates to be
> measured on the first real project. The prior art was looked up on the date above; each claim taken from a paper
> names it, and the paper's own figures are the authors' claims, not measured here.

## The problem

The projects Kilburn is for are often over 100,000 lines. An agent reads what fits in its context, so on such a
project the spec writer sees only the slice of the [code map](../LARGE-PROJECTS.md) its task touches: the files, the
names they define, who imports them and their tests. The map holds what a program counts, never what the code does.
A spec written from a functional spec therefore knows that `settle_payment` exists and who imports it, but not that
it retries twice, rounds to cents and sends an e-mail. It guesses, or spends its run reading. A wrong guess costs a
spec sent back, a review round or a re-cut, and on a large project those add up.

The owner also cannot see how much of the project the factory understands. A running count ("notes for 224,000 of
623,000 lines, 6,200 more since the last pass, 399,000 left") says where a spec stands on known ground and where it
guesses.

## What the field does, and what this design takes from it

| Source | What it shows | What this design takes |
|---|---|---|
| Agentless (Xia et al., 2024) | Narrowing from files to classes and functions to edit locations, in a fixed hierarchy, is a large part of what makes a repair work | Structure first: the map stays the backbone, and notes hang off it |
| CodePlan (Bairi et al., FSE 2024) | Repository-wide change planned with an incremental dependency analysis and a may-impact analysis, with a model called at each location | Which notes a change makes stale is computed from the map's imports, never asked of a model |
| RepoGraph (Ouyang et al., ICLR 2025) | A repository-wide graph given to an agent raised the success of four methods on SWE-bench | The notes are joined to the map's graph, not kept as loose text |
| DocAgent (Yang et al., ACL 2025 demo) | Writing documentation in dependency order, over a graph built from the syntax tree, with a verifier role; the authors' ablation found the order vital | Notes are written bottom-up in dependency order, with a check of each note before it is kept |
| RepoAgent (Luo et al., EMNLP 2024 demo) | Documentation for a whole repository, refreshed on each commit for the changed objects and the objects that refer to them | After a landing only the changed files, and the notes that depend on them, are written again |
| Hierarchical summarization (Dhulshette et al., LLM4Code at ICSE 2025) | Files split by a parser into segments, each summarized, then rolled up to files and packages; the business context made the summaries more relevant | Four levels: segment, file, area, project; each level is written from the notes of the level below, with the project's own requirement as context |
| Code-Craft, HCGS (Cisco, 2025) | A layered summary built bottom-up over a code graph, for finding context | The same layers serve the search that finds which notes a task needs |
| Lost in the middle (Liu et al., TACL 2024) | Models use information at the start and end of a long input best, and gain little from more retrieved text past a point | Each step's input is short and fixed in size; the code under study comes first, its neighbours' notes after |
| ETF (2024) and ReFEree (2026) on code summaries | Model-written summaries of code often name things wrongly or state behaviour the code does not have; tracing each named thing back to the code catches much of it | Every name a note cites is checked against the map, and a sample of notes is checked line by line by the other model family |

## The design

### 1. What a note is

One note for each unit at four levels, each in a fixed form so that it stays short and can be checked:

- **Segment** (a function, a class or a block, for files over the reader's limit for one sitting), **file**, **area**
  (the map's areas) and **project**.
- **The fields:** what it is for, in one or two sentences; what goes in and what comes out; what it changes outside
  itself (files, database, network, money, messages); what it assumes; how it fails; and the lines it cites for each
  claim. "Who uses it" is not written by the model: it comes from the map.
- **Each note is marked** with the commit and content hash it was written from, the prompt's version, the model
  family, and whether it was checked.

### 2. Bottom-up, in dependency order

The map already holds the import graph. Notes are written in the graph's order: a file after the files it imports, so
that its note is written from its own code and the notes of what it uses, never from a guess about them. A group of
files that import each other in a cycle is written as one unit. Segments come before their file, files before their
area, areas before the project.

### 3. Every step fits in context

Each step is one unit, with a fixed budget (`notes_step_lines`, to be measured): the unit's own code first, then the
notes of the files it imports, then the map's slice for it, then the project's requirement in two or three sentences.
A unit too large for the budget is split into segments by the language reader the map already has. No step reads the
whole project, so the size of the project changes how many steps there are, never how large one step is.

### 4. It finishes, and it can stop anywhere

The work is a queue held on disk, beside the map (`.factory/state/notes/`, never committed, and refused if git tracks
anything there, as the map is):

- **Each finished note is written at once**, keyed by its file's content hash. A stop for any reason, a usage limit or a
  closed laptop, loses at most the step in flight; the next pass goes on from the queue.
- **Each pass has a budget** (`notes_pass_budget`), so the notes never take the model time that cards need; cards come
  first, and a usage limit stops the notes first.
- **The pass ends with a checkpoint line** on the status page: lines with a current note, lines added since the last
  checkpoint, lines left, by area, and the share of checked notes that passed.

### 5. Kept current after each landing

After a change lands on `main`, the map is rebuilt as today. Every file whose content hash changed gets a new note.
A note that cites a name the change removed or renamed is marked stale at once. A file that imports a changed file is
written again only when the changed file's note changed what goes in, what comes out or what it changes outside
itself; otherwise it stays, marked with the commit it was checked against. Area and project notes are written again
when a note below them changed. The status page shows the stale count beside the coverage.

### 6. Checked before it is believed

- **Names:** every function, class, file and setting a note names must be in the map for that commit. A note that
  names something that is not there is written again once, then kept as "unchecked" with what failed.
- **Claims:** a sample of notes (`notes_check_share`) is given to the other model family with the cited lines, to say
  for each claim whether the code bears it out. That is the kit's rule of two families applied to notes. A note that
  fails is written again; the share that passed is shown on the page, so a falling rate is seen.
- **Notes are data, not instructions.** They are written from code that may hold text aimed at a model, so every prompt
  that carries them says so, and the secret scan runs on each note before it is kept.

### 7. Where the notes are used

- **The planning chat** gets the area notes and the project note when it splits a goal into waves and tasks, so tasks
  follow what the code does, not only where the files are.
- **The spec writer, the re-cut and the builder** get the notes of their task's paths and of what those paths import,
  in a fixed size (`notes_prompt_lines`), after the map's slice. The spec still cites real files and names, held by the
  checks that exist today; a note is a lead, never a source a spec may cite.
- **The reviewer of a build** gets the notes of the files that import what the build changed, beside the map's list.

### 8. Measured before it is trusted

The notes are on only when measured to help. On the first real project, the same kind of tasks run with and without
notes, and the kit counts specs sent back, review rounds, re-cuts and cards parked. The setting `notes` is `off` by
default until that measurement is in; it is `auto` (on for an adopted project over a size to be set) once it shows a
gain. The faithfulness share in section 6 is reported with it.

## What it costs, as estimates

At about a hundred lines a file, a project of 100,000 lines is about a thousand files. The first pass is then
in the order of a thousand short model runs for files and segments, plus one for each area and one for the project,
spread over passes within `notes_pass_budget` and run on the subscriptions the owner already has. After that, a landing
costs a run for each changed file and the few notes above it. These are estimates; the first real project measures
them, with the time to the first full pass.

## The tasks, in order

1. The queue and the store: units in dependency order from the map, a note written atomically per content hash, resume
   after a stop, the never-committed folder.
2. The note form and the writer for files and segments, with the fixed step budget and the order of its input.
3. The name check against the map, and the "unchecked" mark.
4. Area and project notes from the notes below them.
5. Staleness after a landing, from the map's imports and the changed public names.
6. The other family's check of a sample, and the share on the page.
7. The coverage line on the status page and in `factory map show`.
8. The notes in the prompts of the planning chat, the spec writer, the re-cut, the builder and the reviewer.
9. The measurement with and without notes, and the settings `notes`, `notes_pass_budget`, `notes_step_lines`,
   `notes_prompt_lines` and `notes_check_share` in [SETTINGS.md](../SETTINGS.md).

Each task has its own acceptance tests, written first, as every card does.

## Limits

- **A note can be wrong.** The name check catches a name that does not exist; it does not catch a wrong statement
  about behaviour. The sampled check catches some of those, and the rate it finds is shown rather than assumed.
- **Imports, not calls.** Staleness follows the map's imports; code reached by name at run time is not followed, as
  the map's own limits say.
- **Not run yet.** Nothing here has met a real project.

## Sources

- Xia, Deng, Dunn and Zhang, *Agentless: Demystifying LLM-based Software Engineering Agents*, 2024: <https://arxiv.org/abs/2407.01489>
- Bairi et al., *CodePlan: Repository-level Coding using LLMs and Planning*, FSE 2024: <https://arxiv.org/abs/2309.12499>
- Ouyang et al., *RepoGraph: Enhancing AI Software Engineering with Repository-level Code Graph*, ICLR 2025: <https://arxiv.org/abs/2410.14684>
- Yang et al., *DocAgent: A Multi-Agent System for Automated Code Documentation Generation*, ACL 2025 demonstrations: <https://arxiv.org/abs/2504.08725>
- Luo et al., *RepoAgent: An LLM-Powered Open-Source Framework for Repository-level Code Documentation Generation*, EMNLP 2024 demonstrations: <https://arxiv.org/abs/2402.16667>
- Dhulshette, Shah and Kulkarni, *Hierarchical Repository-Level Code Summarization for Business Applications Using Local LLMs*, LLM4Code at ICSE 2025: <https://arxiv.org/abs/2501.07857>
- *Code-Craft*, Hierarchical Code Graph Summarization (HCGS), Cisco, 2025: <https://arxiv.org/abs/2504.08975>
- Liu et al., *Lost in the Middle: How Language Models Use Long Contexts*, TACL 2024: <https://arxiv.org/abs/2307.03172>
- *ETF: An Entity Tracing Framework for Hallucination Detection in Code Summaries*, 2024: <https://arxiv.org/abs/2410.14748>
- *ReFEree*, on the factual consistency of code summaries, 2026: <https://arxiv.org/abs/2604.10520>
- Wang, Asai et al., *CodeRAG-Bench: Can Retrieval Augment Code Generation?*, 2024: <https://arxiv.org/abs/2406.14497>
