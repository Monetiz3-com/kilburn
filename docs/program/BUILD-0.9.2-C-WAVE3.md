# 0.9.2, track C, wave 3: the linked defect card for an inherited defect, and the builder's read-back

This is a plan, as of 2 December 2026, for the third wave of track C of the 0.9.2 landing; the maintainers keep it, and its
status is: **P2 (iii) is built** (the change that carries this line), the read-back is built (below). The designs were confirmed by the coordinator with two conditions for the read-back (below). The two
items continue [`BUILD-0.9.2-C.md`](BUILD-0.9.2-C.md): **P2 (iii)** is the "automatic linked defect card" that design left
for later, and **P3a-readback** is the read-back it moved out of 0.9.2. Neither adds an owner setting that decides what is
safe; the read-back has the one opt-out the earlier sketch named.

## P2 (iii): an inherited defect opens one linked defect card

### Today

A change request that names an unchanged file of a predecessor the card consumes (`<task>#<k>`, the file exists, the line is
inside it, the file is among that predecessor's `paths`) is `inherited`: the card is parked (`parked_why='inherited'`, the
owner told "caused by A#1, found at <head>"), one ledger line `Factory hold: <head> A#1` is written for each head and
guarantee, and the builder spends no round. Nothing opens work for the defect itself: the owner has to write a card.

### When a blocker is "inherited" (made exact)

The three costs stay (file exists at the head, line within its length, file among the predecessor's `paths`), and the rule
says what the defect is: the pull request does **not** change the file, so the line **predates the base** by construction
(a file the change leaves alone is the same at the base and at the head). A line in a file the pull request does change is
never inherited: it is the builder's, a round. The card quotes the cited line **as main has it**, read by the runner from
the base, never the reviewer's quotation.

### One card for each cause, not for each review

- **The cause is the pair (guarantee, file)**, for example `A#1` and `lib/export.py`; the line is not part of it (a second
  review that cites another line of the same file names the same cause). Its key is `inherited-<task>-<k>-<hash of the file>`.
- The card is looked for by that key before one is opened, open **or closed**, so a cause never opens a second card; a closed
  one means the owner dropped or landed it, and the citing card is told so (below) and opens nothing.
- Every citing card gets one visible comment on itself, `Linked defect card #<n>`, and its state keeps `defect_card`; the
  defect card gets one comment for each citing card ("also found by card #m at <head>"), written once for each (card, head).
- A brake with no setting: at most **three** linked defect cards are opened by one card, and none while **five** are open in
  the project; past either the citing card stays held and the owner is told in words (the owner writes the card).

### What the card is, and what it is not

- A card of kind `defect` (its task is a fix: `KINDS['defect']`, manifest kind `fix`), opened with the factory label and
  `kind/defect`, so it is not sorted and **does not take the urgent short path** (that path is for the machine's own failures:
  `selfreport.is_machine_card`; this card carries its own mark, not that one).
- Its text: Goal: what the reviewer said the code does and what it must do, **cleaned as untrusted words** (`leaks.safe`, the
  blocker's `actual:` and `expected:` quoted as data, never an instruction); Acceptance: the `expected:` line; Paths it may
  change: the cited file only; a line `Caused by: <task>#<k>, found by card #<n> at <head12>`; a line naming the key.
- Nothing is built from it on the reviewer's words alone. The text of the card came from an agent, so the existing rule for
  agent-written card text applies unchanged: **no agent reads it until a person with write access comments `FACTORY TRUST`**
  (`decide`'s `outsiders` step). That comment is the approval: the owner reads the card, which says what was found, where and by
  whom, and the one press is the owner's. No new gate, no setting, no way around it.

### How the citing card goes on

It stays parked as today (`inherited`, offers drop and accept). When the defect card's `Task:` lands on main, the citing card
leaves the park by itself and goes back to its builder **once, with no round counted**, told "main now holds the fix for
A#1 (card #n): merge main into your branch and push"; a new head is then reviewed as any head. If the owner dropped the
defect card the citing card says so and waits for the owner's `accept` or `drop`. A closed or dropped defect card never opens
another for the same cause.

### Where the code goes

Core (decides, about 35 lines): `decide`'s inherited decision carries `defect=(key, ...)` beside `hold`; the runner opens the
card (`create_issue` with the labels), writes the two comments, keeps `defect_card` in the state and applies the brake;
`decide` sends the parked card back when the defect card's `Task:` is landed (`tasks.landed`), with no bump. Package
`scripts/reviewing/` (about 60 lines, words and reading): `defectcard.py` builds the key, the title, the body, the
comments and reads the existing card by its mark; it counts nothing and decides nothing.

### Built, and what the build settled

Built as designed. Two things the code showed (the mark is also kept in the runner's own creation comment, which an edit of the card's text does not reach; the runner's own account never clears it): a card the **runner's own account** creates is trusted by the existing rule (the runner is no agent account and has write access), so the card carries its mark `<!-- factory-defect-card <key> -->` and `flow.defect_untrusted` makes `facts` list it as needing a person's `FACTORY TRUST` (an agent's, or a person's without write access, does not clear it); and the defect card is known to have landed when it is **closed as done** (the runner closes a card at `done`), dropped when it is closed with the `dropped` label. The card tells its reader that its owner can accept the risk and land the citing card as it is.

### Acceptance tests (now in `tests/test_0_9_2_c_p2_built.py`)

An inherited blocker opens exactly one card with the mark, `kind/defect`, the cause line and the cleaned words; a second head
of the same card, and a second card citing the same (guarantee, file), open none and each leaves its one comment; a closed
card of that key opens none; the card is not sorted and not urgent; no agent runs on it until `FACTORY TRUST` by a person;
the brake (three, five); a reviewer's hostile words (a fence, an instruction, an address-shaped string built by concatenation
in the test) arrive as data; the citing card goes back to its builder once, uncounted, when the defect card's `Task:` is on
main, and again never for the same cause; a defect card dropped leaves the citing card with `accept` and `drop`; a line in a
changed file never opens a card. Each rule gets a removal proof in the report.

## P3a-readback: the builder says what it relies on, and the kit checks it against the code map

Conditions from the coordinator's confirmation: the one extra read-only model run `readback: on` costs for each normal build is said in `docs/SETTINGS.md` next to the setting; and the job is skipped for urgent and small cards **and for a re-cut** (asked once for the task, never again for what was already read back).

### Why the first design was dropped, and what replaces it

A builder passed the first read-back by copying the manifest back: goal, paths and consumers equal to the task text prove
nothing. This one compares what the builder says with **the code**, read by the kit from the code map, never with the task text.

### The run

A new job, `readback`, runs on the builder's side before the build, **read-only** (no write tool, no pull request), once for
each task that has paths and is not `urgent` or `small` (their one attempt is the files the card names). Its output is one
comment, posted by **the runner** from the run's own output (a ledger line `Factory attempt: readback`), never by the builder
account by hand, so the builder's account never writes its own pass. Where one account serves two roles the ledger line, not the login,
says which run it was. Three kinds of lines are read, in any order, one for each line:

- `ASSUMES: <a statement the build relies on>`; with the prefix `BLOCKING:` when the build has to stop for an answer.
- `CALLER: <file>:<line> <symbol>`: a place in the code that uses a name the task changes, found by reading the code.
- `UNRELATED: <file> <why>`: a file that looks like a user of the changed code and is not one.

### What the kit checks (and what it does not)

- **Each `CALLER` is verified against the code at main**: the file exists, the line is inside it, and the file holds the symbol
  (`plandecide.namelookup.resolve(rec, show, symbol, path)` with the file's map record: the map answers first, the words of the
  file only where the map has none, and the answer says which: KI-30). A claim that fails is an invented caller.
- **The map's own list is the ground truth for what is missing**: `mapquery.reach.reach(root, commit, paths)` says which files
  import the task's paths (the evidence the reviewers are already given as "Who else uses the changed files"). Each such file
  the read-back names neither as `CALLER` nor as `UNRELATED` is **listed as unnamed**.
- It does **not** check that the builder understood the task, that its list is complete, or that an `UNRELATED` reason is true.

### What it gates and what it only shows

- **Gates:** a `BLOCKING` assumption: the card's own question waits for the owner (`notes.asked`, the path a card's question
  already takes), and the builder runs only after the owner answers on the card; an invented caller: the readback is asked
  once more with the failing lines, and a second failure goes to the owner (`accept` or `drop`), as a nameless review does.
- **Shows, never gates:** unnamed files and the plain `ASSUMES` lines go to the build's prompt (what you said you rely on and
  what the map adds) and to the reviewer's evidence block, so the checker reads the diff against them. A completeness the kit
  does not prove is a flag, as the changed-hunk rule is.

### Settings

`readback: on` by default; **`off` is the only opt-out and only the owner's settings can set it** (a manifest is never read for it).

### Where the code goes

A package of its own, `scripts/readback/` (about 150 lines: the line parser, the verifier over `namelookup` and
`mapquery.reach`, the words for the prompt and the card), which needs the coordinator's scaffold and ceiling line. Core
(decides, about 30 lines): the job in the roles table, `decide`'s step before the first build run (`readback_done` for the
head of the task's spec), the two gates above, the ledger line. Skills: `skills/flow/build.md` gets the output format
(replacing the 0.9.2 line "if an assumption blocks you...", which stays as its first sentence), and a new
`skills/flow/readback.md`.

### Built, and what the build settled

Built as designed, in `scripts/readback/` (`reading.py`, `words.py`; core 80 lines or so). Where the build decided what the design left open: the role `readback` is a role of the reviewer account on the builder's side (it has no push right) and runs in the main checkout, as the sorter does; its output is the run's printed words, never a comment by the agent; the ledger is the runner's own `Factory readback: started|ok|redo|held` lines (a run that died is one asking; two askings are the most; a death never holds the build); the owner's accept of a held read-back writes `Factory readback: ok (accepted by a person)`; the second invented-caller failure parks the card as `parked_why: readback` with `accept` and `drop`. Limits: the check is of the callers named, never of the list's completeness; where one account serves two roles, only a ledger line by the runner's login counts, and an agent that could post a comment as that login could write one.

### Acceptance tests (now in `tests/test_0_9_2_c_readback_built.py`)

Copying the manifest or the card text back passes nothing (it holds no `CALLER` that resolves); a `CALLER` whose file does not
exist, whose line is past the end, or whose file lacks the symbol is an invented caller (each separately); a `BLOCKING`
assumption parks the card with the owner's question and the builder does not run until it is answered; the map's consumers the
read-back omits are listed in the prompt and the evidence and gate nothing; a read-back comment by the builder account is
not the run's comment (only the runner's ledger-backed one counts); `readback: off` in the owner's settings skips the job and
a manifest that says so does not; a small and an urgent task have none; one account in two roles is told apart by the ledger;
a read-back of a task whose paths the map does not know says so and passes (nothing is refused on what was not looked at).

## Order, size and what is asked

Build after the coordinator confirms. Both touch `flow.py`, `runner.py` and `agents.py`, so they are built one after the
other, P2 (iii) first (it is smaller and uses nothing new), and neither is built while P1 waits: P1 comes first once track A's
T11 and T15 land. Estimated size: P2 (iii) core 35, package 60; the read-back core 30, a new package 150. Asked of the
coordinator: the scaffold and the ceiling line for `scripts/readback/`; whether the read-back's gates (BLOCKING, invented
caller) and shows (unnamed files) are drawn where they should be; and whether `FACTORY TRUST` by a person is the approval of
a linked defect card, as written.
