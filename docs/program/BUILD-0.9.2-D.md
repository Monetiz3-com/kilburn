# 0.9.2, track D: the large-project and set-up faults no other track owns (design only)

This is a plan, as of 2 December 2026, for track D of release 0.9.2 (a design): eighteen known issues, KI-50, KI-51,
KI-53, KI-54, KI-56 to KI-69, each reproduced against the real code. Status: designed, nothing built. No product code
goes in with this page; the failing tests are in `tests/test_d092_reads.py`, `tests/test_d092_setup_outputs.py` and
`tests/test_d092_plan_and_cutover.py`, each marked `expectedFailure` with its id (the gate stays green, and a test turns
into an "unexpected success" the day its fault is fixed: whoever fixes it removes the mark). It is kept as written; what
is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md). The other model family reviews this design
before anyone builds. Tracks A, B and C design in `flow.py`, `runner.py`, `plan.py`, `queue.py`, `evidence.py`,
`mergejob.py` and `scripts/reporting/*`: no task here edits those files (the one-line overlaps are named in the tasks).

Each task has the parts the other tracks use: what is wrong today (with the line), the design, the search for the same
fault (the query and what it found), and the acceptance tests (a case failing today, a control that passes).

## The groups

| group | issues | tests | what they share |
|---|---|---|---|
| 1, reads on a large project | KI-57, KI-58, KI-59, KI-51, KI-62, KI-60 | `test_d092_reads.py` | the name search, the plan check, the scan caches and the silence while they run |
| 2, what set-up prints and leaves | KI-54, KI-61, KI-63, KI-64, KI-65, KI-66 | `test_d092_setup_outputs.py` | lists, a record in `.git`, one disk figure |
| 3, plan, cut-over and the rest | KI-50, KI-53, KI-56, KI-67, KI-68, KI-69 | `test_d092_plan_and_cutover.py` | a pull request that equals main, a spec pull request, the release, the old plan, a blank mode |

## The sizes and the ceilings, together

Every issue is package-only except where a section says a line of core: `common.py` changes one line (KI-69), `budget.py`
two lines (KI-64, optional), `trace.py` about ten (KI-59, optional). Package ceilings are the maintainers' decision.
What each group needs, from its own table below:

- **Needs a raise or a new line in CONTRIBUTING.md:** adoption 1,799 of 1,800 (KI-53, +6: 1,800 to 1,900); kitkeeping
  676 of 700 (KI-56, +45: 700 to 800); a new package `namesearch` for the name search (KI-57, KI-51, KI-58: about 250
  lines, a first-landing ceiling of about 400 and its entry in `tests/test_ceilings.py`).
- **Tight, no raise yet:** chatstart (5,562 of 5,600: 38 spare; KI-67 adds 28, and the move of the name search to
  `namesearch` takes about 170 out); freshstart (about +78 of 93 spare); onboarding (3,706 of 3,800, KI-50, KI-60 and
  KI-69 together add about 75).

## The three biggest risks

1. **The name search (KI-57, KI-51, KI-58) is a rewrite of a path the first day depends on.** It splits the work into
   pieces of (names, files) and runs some at once; a wrong split loses a name (an unasked private name is the leak the
   question exists to stop). Mitigation: one rule for which files count (`files_of`) used by both paths, the old
   whole-read result kept as the oracle in the tests, and a cache version so an old answer is dropped.
2. **Three readings of one-line issues are guesses (KI-54, KI-61, KI-65, and KI-67's "from its heading", KI-68's
   "retry line").** The part pages open with the reading chosen; a wrong reading builds the wrong fix. The reviewer
   should confirm each before a build.
3. **Package ceilings: chatstart, freshstart and onboarding have 38 to 93 lines spare, and a build of several groups
   lands in the same packages.** A late raise request delays a release; the plan names the three raises needed now
   (adoption, kitkeeping, namesearch).

## Group 1: reads on a large project

## KI-57: the search of names is split below what git can do in its time

**Today.** `chatstart/names.py` `held` (line 204) looks names up on a main too large to read whole (`on_main`, line 141:
more than `MOST_ALL` = 20 MB of text). It runs one `git grep -F -f <names file> <ref>` for each group of at most `GROUP`
= 200 names (line 237), each group a full pass of git over main, with `CALL_SECONDS` = 120 for one pass (line 239).
Measured on the 63,800-file test tree (1.7 MB of text): one pass costs 0.63 s for 200 names, 6.3 s for 2,000, 66 s for
20,000, so git's time grows in step with the names: a pass is 3 ms for each name for each 1.7 MB, and a main of a gigabyte
costs about 2 s a name. Two faults follow.
- A pass that is cut (code 124) sets the next size to `max(10, len(group) // 2)` (line 241). The floor is ten, so a
  main on which git cannot search ten names in 120 s fails on every run, forever: the size is already ten and stays ten.
- The new size is half the length of the group that failed, not half the size tried. A last group of three names, or a
  group cut because `left` (the rest of the run's 300 s) was shorter than 120 s and not because git was slow (line
  239 hands `min(CALL_SECONDS, left)` as the timeout), sets the size to ten for this commit of main: twenty times the
  passes the next time. And the run stops at the first cut (`late = True`, `break`, line 242): one halving a run.
Reproduced by the test below: a git that cannot do more than five names in its time never answers, in eight runs.

**Design.** The search is moved out of `chatstart/names.py` (5,562 of 5,600 lines: it has no room) into a new package
`scripts/namesearch/` (`names.py` keeps `known`, `kit_words`, `parse`, `prepare`, `store`, `lines`, the asking, and
re-exports `on_main` so callers do not change). The moved functions are `on_main`, `held`, `groups_of`, `judged`, `_cache`
and the constants, plus the new ones below.
- The unit of work is no longer "a group over all of main" but a piece: (a group of names, a chunk of main's files).
  `chunks(files)` cuts the file list (read once, by `ls-tree -r -l`, which `on_main` already does) into runs of files of
  at most `CHUNK_BYTES` = 64 MB of text and at most 1,000 paths, each searched as `git grep ... ref -- <those paths>`
  (`--literal-pathspecs`, as the whole-read branch does at line 168). A pass is then bounded by the chunk, not by main.
- `group_size(chunk_bytes, work)`: how many names one pass may hold: `clamp(work // chunk_bytes, 1, GROUP)`.
  `work` is `WORK` = 3e10 (byte-names a pass may do in `CALL_SECONDS`/2, from the measure above: 500 million byte-names
  a second), kept in the cache file as `work`. So the size is chosen by what the pass costs before it is tried, and the
  first try is already below git's limit.
- A pass that is still cut (a slow machine) halves `work` (not `len(group)`), the cache is written, and the piece is
  tried again at once in the same run, down to a group of one name; a pass of one name over one chunk that is cut is
  halved in its chunk (the paths in two), down to one file. Only then does the run stop, saying which file; a cut caused
  by the run's own budget (`left`) is never counted as git being slow: the run just stops, as it does at line 230.
- Data: `.factory/work/names-on-main.json` (`CACHE`) gains `work` (the number above) and `rule` (the version of what is
  searched, KI-58); its `found`/`absent` stay a flat list of names, done when every chunk of main was searched for the
  name: a new key `pieces` holds `{group id: [chunks done]}` so a run that is killed goes on at the next chunk, not at the
  first. Migration: a cache with no `rule` (every cache from before the change) is dropped and made again; it is a cache
  of one commit of main and costs one run.
- `GROUP`, `CALL_SECONDS`, `ALL_SECONDS` stay as the names the tests patch, in `namesearch`.

**Search for the same fault.** Query: `grep -rn "'git', 'grep'\|git(root, 'grep'\|'grep', " scripts --include=*.py`
(excluding `chatstart/names.py` itself) finds ten places that run `git grep`. Judged: `mapquery/find.py:95` (one phrase,
bounded by `MAX_SECONDS`, `MAX_BYTES`, `MAX_TEXT_HITS`, and it says it was cut: not the fault); `sfk/trace.py:87` (one
quote, one pass of main for each quote of the trace, no time limit at all: the same shape of fault as KI-59, a plan check
of a very large main with a hundred quotes is a hundred passes; named here, fixed with KI-59's note, see that section);
`freshstart/signscan.py:373` (one pattern, over the whole tree, bounded by the scan's own budgets); `freshstart/older.py:243`
(one pattern, `-l`); `freshstart/planmeaning.py:55` (a fixed set of patterns, no names); `hiddenproof/proof.py:78`
(`FAULTS` is a fixed list of five); `adoption/adopt.py:188` (one name for each old commit, `-q`, which ends at the first
hit); `secretshapes/__init__.py:112` and `freshstart/reads.py:559` and `greps.py:9` and `hiding.py:39` are lists of git
verbs, not searches. A second query, `grep -rn "max(10\|max(1,\|min(CALL" scripts --include=*.py`, finds only
`names.py:241`. Result: `held` is the one search that grows with the names and the size of main at once.

**Acceptance tests** (`TheSearchOfNamesIsSplitBelowWhatGitCanDo`, `tests/test_d092_reads.py`): a git slow for more than five
names (the stand-in answers 124 for a pattern file of six lines or more) answers within eight runs (fails today; KI-57:
the group never falls below ten); control: a git slow only for a group of more than fifty answers in four runs or fewer
and a name main holds is found (passes today); control: the groups hold no name inside another (passes today).

**Estimate.** Core: 0 lines. Package: about 130 new lines in `namesearch/` (chunks, group_size, the retry loop, the
cache fields), plus the 170 moved from `chatstart/names.py` (chatstart falls to about 5,400; no raise). Ceiling: a new
package needs a first-landing decision line in CONTRIBUTING.md rule 5 and an entry in `tests/test_ceilings.py` `FOLDERS`
(proposed 400 lines, so 100 over what it holds, for KI-58 and KI-51 below which land in it too). If the search is not moved,
`chatstart` needs a raise of about 100 lines (the owner's decision, not the maintainers'). Tests that patch `names.GROUP`,
`names.MOST_ALL`, `names.CLOCK`, `names.ALL_SECONDS` (`test_the_old_plan_of_a_real_project.py`, and this file) patch the
same names in `namesearch` after the move. No overlap with the protected files.

## KI-58: a name in a large file is asked on a large main as on a small one

**Today.** `on_main` (line 121) selects the files it reads by one rule (line 138): `size <= MOST_FILE` (1,000,000 bytes),
no `SKIP` folder, not a `LISTS` name. On a main of 20 MB or less (`total <= MOST_ALL`) the words come from exactly those
files, so a name only in a file over a megabyte is not found there and is asked. On a larger main (line 141) it hands
the words to `held`, which excludes only the `SKIP` folders and four lock-file patterns (lines 218-219): it knows nothing
of `MOST_FILE`, so a name that is only in a file of two megabytes is found, counts as on main, and is not asked. The rule
of the file is stated twice, in two places that disagree. Reproduced: with `MOST_FILE` lowered to 1,000, a name only in
a 2,000-byte file is returned by `on_main` as held when `MOST_ALL` is lowered to 10 and not when it is left as it is.

**Design.** One function in `namesearch`, `files_of(root, ref)`, returns `(paths, sizes)` by the one rule (size at most
`MOST_FILE`, no `SKIP` folder, not a `LISTS` name; the tests' `LISTS` list is the lock files and `requirements*.txt` that
the `:(exclude,glob)` list of `held` spells again) and is read by both branches: `on_main` for the whole read, `held`
for the pieces of KI-57 (`git grep ... ref -- <the paths of a chunk>`, so no `:(exclude)` pathspec is needed and the
second statement of the rule is deleted). A large file is therefore left out in both, and the same name gets the same
answer on both. Nothing is added to the rule: a name only in a file over a megabyte is asked on any size of main, which is
what the documented rule says ("files over MOST_FILE bytes are left out").
- Data: the cache's `rule` (KI-57) is 2; the cache of an older run, made when `held` read the large files, is not used.
- Migration: none beyond the cache; a plan open that was waiting on a name in a large file that was silently held now
  asks it, once, as it would have on a small main. The change note says so.

**Search for the same fault.** Query: `grep -rn "MOST_FILE\|MOST_ALL\|1_000_000\|1000000\|1 << 20" scripts --include=*.py`
(thirty hits). Judged: `names.py:106,138,141` (the fault); `codemap/builder.py:19`, `management/boxrecord.py:12`,
`chatstart/precheck.py:782`, `sfk/hidden.py:16`, `freshstart/leaving.py:20`, `freshstart/reads.py:192` and
`infra/probe.py:52` are each one size bound applied by one function to one set of files, with no second route that skips it
(checked by reading each caller); `codemap/gitio.py:69`, `sfk/common.py:522`, `sfk/leaks.py:226,234` are read block sizes,
not file bounds; `codemap/render.py:19`, `analysis/report.py:25`, `freshstart/runsigns.py:780` are number formatting;
`freshstart/leaving.py:91` (`BUDGET`) is a total, applied alike to the look, the plan and the making. Result: `names.py` is
the one place with two statements of one bound.

**Acceptance tests** (`ANameInALargeFileIsAskedOnALargeMainAsOnASmallOne`): the same main with the same name only in a
file over the bound gives the same answer read whole and read by git (fails today; KI-58: `held` searches the big
file); controls: a name in a small file is held on both (passes); a name under `vendor/` is asked on both (passes).

**Estimate.** Core: 0. Package: about -5 lines net (`files_of` replaces the loop at 135-140 and the two exclude lists; about
12 lines new, 17 deleted). No ceiling effect. No overlap with the protected files.

## KI-59: `plan check` names the requirements it did not reach and how to go on

**Today.** `planning/contradiction.py` `notes` (line 15) searches the code for the words each "new" requirement of the
trace says nothing exists for, a phrase at a time through `codemap.ask(... 'find' ...)`, with one deadline for the whole
check, `TOTAL_SECONDS` = 60 (line 11). Past it (line 22) it adds one note and stops: "...stopped at its time limit of 60
seconds after 2 of 10 requirements: the others were not searched, which proves nothing either way" (line 24). The note holds
two numbers and no requirement: the owner cannot tell R-3 from R-10, and cannot tell whether a second `plan check` will do
more. It will not: nothing is kept, so the second run searches R-1 and R-2 again and stops at the same place (the hits are
sorted by id, so the same requirements are always the ones reached). Reproduced with a clock that charges 25 s for each
search: the note has no `R-3`, and the second run asks `alpha1` first again.

**Design.** `contradiction.notes` keeps what it searched, per commit of main, and names what it did not reach.
- Store: `.factory/work/plan-check-code.json`, `{"commit": <sha of ref>, "done": {rid: {"words": <the phrases searched>,
  "notes": [the notes that requirement made]}}}`, written with `chatstart.filesafe.write` (the way `names-on-main.json`
  is) after each requirement. A requirement is done when all of its (at most `MOST_WORDS` = 3) phrases were searched; a
  requirement whose `words` differ from the stored ones is searched again (the trace changed).
- A run first takes the done requirements' notes from the store (no search), then searches the rest in id order until the
  deadline. The notes it returns are the done ones' in id order, then, if requirements are left, one note:
  `the search of the code ... was stopped at its time limit of 60 seconds after 2 of 10 requirements (not searched: R-3,
  R-4, R-5, R-6, R-7 and 3 more). Run the same command again to go on: what was searched is kept for this commit of main.`
  The list names the first five ids, then the count. The first line of the note is unchanged, so a reader that matches on
  "stopped at its time limit" still does. Once every requirement is done, the run says nothing of a limit, and the notes are
  the same as one long run's (the same answer however many runs it took, as for names).
- When the store cannot be written (a read-only folder, no repository) the note says the first two things and omits the
  last sentence: it never promises a go-on it cannot keep.
- A new commit of main drops the store (hits move with the code). Migration: none (a new file).
- `sfk/trace.py:87` (the quote check, one `git grep` for each quote) is not changed here; see the search below.

**Search for the same fault.** Query: `grep -rn "monotonic() >\|time limit\|deadline" scripts/planning scripts/sfk/trace.py
scripts/sfk/plan.py` finds one deadline (contradiction.py:22). A wider query, `grep -rn "were not searched\|not read: .* more
files\|left unread\|never opened" scripts --include=*.py`, finds the other stops that say a count: `chatstart/lookscan.py`
`said` (names the kinds of file left, and how to raise the limits, but not which files: acceptable, it counts hundreds of
files and names the setting that raises it), `freshstart/signscan.py:416` (`not read: %d more files were left (the first:
...)` names five), `chatstart/names.py:258` (the names one: says how many and "Run the same command again", and keeps
what it found). So the plan-check note is the one that neither names what was left nor says how to go on. The unbounded
neighbour is `sfk/trace.py:87`: one pass of main for each quote with no limit; a very large main with many quotes spends
the minute there before the code search starts. It is bounded by the same deadline in the same change: `COMMON` is the
only use of the result, so the check becomes one `git grep -c` per run of quotes grouped as in KI-57 or, simpler, a stop
at the same clock with the same note (listing the quotes not checked). Judged: the second is the build's choice; either
needs 10 lines in `trace.py`, a core file outside the avoided list.

**Acceptance tests** (`PlanCheckSaysWhichRequirementsItDidNotReach`): the note after "2 of 10" names R-3 and R-10 and says
"again" (fails today; KI-59: two numbers, no id); a second run does not search what the first searched and reaches R-3
(fails today; KI-59: nothing is kept); control: a check that ends in time says nothing of a limit (passes); control: the
note still says "stopped at its time limit of 60 seconds after 2 of 10 requirements" (passes).

**Estimate.** Core: 0 to 10 lines (`trace.py`, only if the quote check is bounded here). Package: about 45 lines in
`planning/contradiction.py` (513 of 600 in `planning`: room for 87; no raise). The overlap with the protected files:
none (`plan.py` and `trace.py` call `contradiction.notes` and are not changed for the note).

## KI-51: `plan open` goes on to the end on a large main in one run

**Today.** The same lookup as KI-57. `held` has `ALL_SECONDS` = 300 for a run (line 110) and one full pass of git over main
for each group of 200 names; when the passes that fit in 300 s are used up it keeps what it found and raises "Main is too
large to read at once: %d of %d names are looked up so far ... Run the same command again to go on" (line 258). A plan
that repeats 2,000 names and links (the shape of a real master document) needs ten passes; at 40 s a pass on a large main
that is two runs, at two minutes a pass it is four. The owner has to type the same command again and again (the existing
test `test_the_list_does_not_depend_on_how_fast_the_machine_is` asserts that more than one run is needed, to prove the list
does not depend on speed). Reproduced with a clock that charges four seconds for each `git grep` that starts: eight names
absent from main, one name to a group, a budget of ten seconds: the first run stops after three names with the sentence
above; it takes three runs.

**Design.** Fewer passes, and passes at the same time, so a run reaches the end on any main a person would wait for.
1. A prefilter in one pass (`tokens(root, ref, chunks)`): `git grep -h -o -I --no-color -E
   '[[:alnum:]_]*[[:upper:]][[:alnum:]_]*' ref -- <chunk paths>`, streamed line by line (never held whole) into a set of
   the words of main that hold a capital letter. A name made of words (`-w` names, not links or addresses) whose
   capital-bearing `\w` pieces are not all in that set is absent from main with certainty (a necessary condition: the
   exact `held` rule is unchanged for the names that remain). Names with a character that is not ASCII, and links and
   addresses (searched as they are, not by words), always remain. Measured on the test tree: the pass is 0.4 s against
   0.63 s for one group of 200 names, and 2,000 names of which none is on main cost the pass alone.
   The set is capped at 2,000,000 words; past it the prefilter is not used (the groups run as in KI-57) and the run says so.
2. The names that remain go to the pieces of KI-57, run by up to four git processes at once (`concurrent.futures.
   ThreadPoolExecutor`, sized as `lookscan` sizes its helpers, by `os.cpu_count()`); each piece's result is kept as soon as it
   is back (the file is written by the one thread that collects them).
3. `ALL_SECONDS` stays the bound of a run, but measured on pieces done, not on passes started: a run that reached the end
   in 301 s is not stopped at 300 (the check is before starting a piece, as now, and a piece that is started is let finish).
   The sentence at the stop is unchanged, so the go-on of the very large main still works.
- Data: the cache's `found`/`absent` hold the names the prefilter ruled out as `absent`; `tokens` is not kept (a set of
  words of main is large, and one pass is cheap against the passes it saves); the prefilter is run again on a go-on.
- Migration: none. The list the owner says yes to is the same as before for the same main (the prefilter only skips
  passes that could not have found the name). `test_the_list_does_not_depend_on_how_fast_the_machine_is` is rewritten by
  the build to a main with names that survive the prefilter (names main holds), where more than one run is still needed.

**Search for the same fault.** Query: `grep -rn "Run the same command again" scripts --include=*.py` finds two places,
`freshstart/carry.py:17` (`WAY_BACK`: a carry-over that stopped at a step and goes on from the step, a different mechanism:
the steps are a short fixed list, not a read of main) and `chatstart/names.py:260` (this one). A second query, `grep -rn
"too large to read\|keeps what it found\|goes on from" scripts docs --include=*.py --include=*.md`, finds the same stop
in `docs/` words only. Result: one place spends a run's budget on passes over main that could be skipped. The other
whole-main readers are single passes (`signscan.py:373`) and are KI-62's.

**Acceptance tests** (`PlanOpenGoesOnToTheEndOnALargeMainInOneRun`): eight names none of which main holds, looked up in
one run with ten seconds, at four seconds for a pass of git, finish and cost at most two passes (fails today; KI-51: the run
stops after three of eight with "Run the same command again to go on"); control: with a budget of a thousand seconds the
same lookup finishes and holds nothing (passes; eight passes today, so its `passes == 8` is relaxed to `<= 8` by the build);
control: a run that does run out says how far it got and "Run the same command again to go on" (passes; it needs a main
that does not finish, so the build gives it a budget of one second and names that hold).

**Estimate.** Core: 0. Package: about 75 lines in `namesearch/` (prefilter 30, the pool 25, the cache field and the
progress line 20). The new package's proposed ceiling of 400 covers KI-57, KI-58 and KI-51 together (about 130 + 17 + 75 =
220 new on top of the 170 moved). No overlap with the protected files. (Plan open is `sfk/plan.py:974`, which only calls
`answers.unanswered`; nothing changes there.)

## KI-62: set-up scans once

**Today.** The read of the files for deploy signs (`freshstart/signscan.py` `_scan_files`, line 340) keeps its result in a
one-slot list `CACHE` (line 429: `CACHE[:] = [(key, result)]`) and reuses it when the key is equal (line 350). The key is
`(root, tip, approval_store, unread)`: it holds the settings' own `approval_store` (line 349). Set-up asks the scan with the
answers it has so far (`body`, no store yet: `interview` line 620, `settle` line 121 on the answers) and with the settings
(a store: `config_problems` line 1202, `record_reach_no` line 87), alternately. Each change of key reads the whole project
again and the one slot forgets the earlier read, so A, B, A, B is four reads of a project, not two. Reproduced through
the real set-up of an existing project (the test's wizard run): `_listed` (the whole read) is called four times, at
`deploy_answer`, `config_problems`, `settle`, `record_reach_no`; the cache keys printed between them are
`(..., 'None', ())` then `(..., '../.factory-records/widgets/approvals', ())` then `None`, then the store again. On the
63,800-file tree one read costs 1.0 s (measured: `signs` 1.10 s, again 0.00 s, with a store 1.06 s, without it again 0.97 s);
on a real very large project it is minutes each. The secret look (`chatstart/lookscan.py` `look`, line 97) is read once in
set-up today (one call, measured), but its memo has the same one slot, and its key holds `seconds` (line 102): a set-up
whose settings change `tracked_look_seconds` between the two callers (`practice.py:257` with the default and `existing.py:169`
with the setting) reads twice (measured: 1.8 s then 0.7 s then 1.7 s on the tree).

**Design.** The store only decides which of the kit's own record files (`lists.RECORD`) are left out of the files read
(`signscan.py:361-363`), so it should not decide whether the project is read again.
- `signscan._scan_files`: the cache key loses `approval_store`: `key = (root, tip, tuple(unread))`, and the read keeps all
  entries; the left-out of records under the store is applied to the result after the cache (a pure filter of `found` and
  `texts` by `own`, a prefix test, no read). A kit record under the store is read when the first caller has no store; it is a
  small file the kit wrote, and the read of it is no cost.
- `CACHE` keeps up to four keys (a dict, oldest dropped), so a caller that changes `new` (the `deploysigns.signs(root, body,
  new)` third argument) or the unread list in between does not drop the other's read. The `once` decorator and `ONCE`
  stay as they are: they are the guard inside one stage; the cache is the guard across stages.
- `lookscan.look`: `_MEMO` keeps four entries; the key drops `seconds` when the finished look did not stop (`out.stopped ==
  0`): a look that read every file in the time it had is the look for any larger limit, and for a smaller limit it is the
  look that limit would have been if it had been enough. A look that was cut by its limit keeps `seconds` in its key.
- Where set-up says what it did: one line of progress when the read is reused ("the files of your project were read a
  moment ago: reusing that") is not added: nothing waits then.
- Data: no stored field; the caches are in memory for one run. Migration: none.

**Search for the same fault.** Query: `grep -rn "CACHE\[:\]\|_MEMO\[:\]\|ONCE\|TREES\[:\]\|MEMO = " scripts --include=*.py`
finds: `signscan.py:429,430` (the fault and the guard), `lookscan.py:106` (the secret look's memo, the same shape),
`signscan.py:62` TREES (the branch resolved; keyed by the minute and the `fetching` counter: one slot, but the key has no
settings in it, so the alternation does not miss it), `freshstart/leaving.py:102` `_MEMO` (keyed by the blob ids of the
files, a dict: reads each file once, not the fault), `codemap/query.py:46` (a dict of eight), `sfk/common.py:1651` `MEMO`
(a pass's git answers), `approvals.py:644` (a hidden file keyed by content). A second query, `grep -rn
"deploysigns.signs(\|signscan.signs(\|signscan.members(\|deploysigns.digest(" scripts --include=*.py`, finds the callers:
`wizard.py:1264,1365`, `arrangement.py` (six callers under `@signscan.once`), `deploysigns.py:112,119`, `answers.py:86`.
Judged: each passes `body` or `cfg`; the two shapes differ only in `approval_store`, which is the key's fault. Result:
two single-slot memos whose key holds a setting the read does not depend on.

**Acceptance tests** (`SetUpReadsTheFilesForDeploySignsOnce`): asking with the answers, with the settings, with the answers
and with the settings again reads once (fails today; KI-62: four reads); a whole set-up of an existing project reads the
files once (fails today; KI-62: four, through the real wizard run); controls: asking again with the same settings reads once
(passes); a file changed on main is read again (passes).

**Estimate.** Core: 0. Package: freshstart about +8 lines (13,007 of 13,100: room 93); chatstart about +5 in `lookscan.py`
(chatstart falls with KI-57's move, so no raise). No overlap with the protected files.

## KI-60: set-up, doctor and status say what they are doing while they read a large project

**Today.** `onboarding/setup.py` `working` (line 254) prints `doctor: <text>` on stderr when a step has taken three
seconds, and `doctor_lines` wraps two steps in it: the look for what could put the project live (line 303) and the check of
the set-up itself with the map (lines 326, 347). Everything else doctor does is outside it, and `doctor` prints its lines
only at the end (`got` at line 283, printed at 285). On the 63,800-file test tree, `doctor` is silent for 5.8 s and
then prints everything (the first line, a `PROBLEM`, at 5.8 s; no `doctor:` line came, because neither wrapped step took
three seconds): `gates.uncovered` (listing the source files no test gate guards, `sfk/gates.py:211,235`) takes 3.0 s,
`copyroom.doctor_lines` 0.7 s, `oldfiles.say` 0.8 s, `case_note` 0.15 s; none is covered. On a real large project each is
a multiple of that (the issue says a minute or more). `status` (`commandline/dispatch.py:147`) runs `health.status` and
then `waiting.lines`, which builds the whole page (`management/waiting.py:16` `page.compute`) with no line at all; set-up has
progress for the secret look (every 5 s, `lookscan.py`) and the deploy scan (every 10 s, stdout, `signscan._scan`) and
nothing for the steps between them (the interview's checks, `surfaces.ask` grading old instruction files, the hidden-files
list), and adoption (`adopt.run`, `adoption/adopt.py:1030`) says nothing; the issue gives about six minutes there, which I could
not reproduce (it needs a GitHub account; the as-is read has no progress call).
Reproduced for doctor by the test below: with `gates.uncovered` taking a second and the delay shortened to 0.2 s, stderr
holds nothing.

**Design.** One helper that names the step, in place of the two hand-wrapped ones.
- New module `onboarding/steady.py`: `working(text, root, after=3.0, every=10.0)`, a context manager (the body of
  `setup.working` moved) that yields an object with `now(text)`. A timer thread prints `<command>: <current text> (<n>
  seconds)` to stderr at `after`, then every `every` seconds, as long as the step runs; `now()` replaces the text without
  restarting the clock; the thread stops at the end, and no line comes after it (the guarantee
  `test_a_progress_line_never_comes_after_its_step` holds for the other beats). A step that says nothing says "still
  reading the project", so a step added later without a name is never silent. `root` None prints nothing (as now).
- `setup.doctor_lines` is wrapped once as a whole, and each long step calls `w.now(...)` first: "listing the source files no
  test gate guards", "weighing the disk against the project", "looking for old instruction files", "looking through the files
  for what could put the project live", "checking the set-up itself, with a map of the code". The two existing texts are kept
  word for word; the existing tests that match `doctor: looking through the files ...` still pass.
- `commandline/dispatch.py`: the branches for `status`, `adopt` (and `setup`, which already prints its own lines for the look
  and the scan, so only the steps between get a line) are wrapped at the call: `with steady.working('status', root):` around
  `health.status(...)` and `slotlines.report(...)`, with the text "reading the cards and the page (still going)". The
  wrap is at the call site, so `reporting/health.py` and `management/waiting.py` are not touched.
- Set-up: `wizard._run` wraps the interview and the settle, naming the step each time a question is not being waited on (a
  person at a prompt must not see a progress line over the prompt: `now()` is a no-op while `asker` is waiting, which the
  asker reports with a flag the build adds to `Asker.__call__`, set while it waits for typing and cleared after).
- Data: none. Migration: none. The line goes to stderr, so a chat that reads stdout for the owner's answers is unchanged.

**Search for the same fault.** Query: `grep -rn "working(\|still going\|still reading\|BEAT\|EVERY = \|PROGRESS_EVERY" scripts
--include=*.py` finds: `setup.py:254,303,326,347` (the helper and its three uses), `signscan.py:296` (a beat of its own, to
stdout), `lookscan.py:56` (a beat of its own, to stderr), `freshstart/uninstall.py` `Watch` (a beat of its own,
`PROGRESS_EVERY`), `names.py` (prints "Looked up %d of %d names" for each group). Judged: the four beats are all
specific to one long scan and each stops with its step; they stay, and each is a place the new helper can replace later;
the fault is the large commands that have none (`status`, `adopt`, `doctor`'s other steps, set-up's middle). A second
query, `grep -rn "def doctor_lines\|def status(\|def run(root, cfg, gh" scripts --include=*.py`, lists the three long
entry points; `reporting/health.py:37 status` is the one a protected-file rule keeps this design out of: its job is the
card table, which waits on GitHub and not on the project, so it needs no line.

**Acceptance tests** (`DoctorSaysWhatItIsDoingWhileItReadsALargeProject`): the walk of the files no test gate guards,
slowed to a second, makes doctor say a line that names it, with the three seconds shortened to 0.2 (fails today; KI-60:
stderr is empty); controls: a step that is wrapped (the look for what could put the project live) says its line after the
delay (passes); a quick doctor says nothing (passes). `status` and `adopt` are not tested here: they need a GitHub stand-in
and a real adoption run; the build adds one for each, calling the same helper.

**Estimate.** Core: 0 lines. Package: `onboarding/steady.py` new, about 45 lines; `setup.py` about +6 net (the body of
`working` moves out, ten `now()` lines come in); `commandline/dispatch.py` about +8 (78 spare in 600); `wizard.py` about +4.
Onboarding then holds about 3,760 of 3,800: it fits, with 40 spare; no raise. No overlap with the protected files:
`reporting/*` is not touched (the wrap is at the call site in `dispatch.py`).

---

**Totals for the group.** Core 0 to 10 lines (only if the quote check in `sfk/trace.py:87` is bounded with KI-59); packages
about 330 new lines and 170 moved: `namesearch/` new about 250 (a new package with a first-landing ceiling of 400 and an
entry in `tests/test_ceilings.py`), `planning` +45, `freshstart` +8, `chatstart` +5 and -170 (the move), `onboarding` +55,
`commandline` +8. No ceiling needs raising if `namesearch` is made; if it is not, `chatstart` needs about +100 over 5,600
(the owner's decision). No fault needs a change in `sfk/flow.py`, `runner.py`, `plan.py`, `queue.py`, `evidence.py`,
`mergejob.py` or `reporting/*`.

## Group 2: the outputs of set-up (KI-54, KI-61, KI-63, KI-64, KI-65, KI-66)

Six faults in what set-up prints, writes beside the project and lists back. Each was reproduced against the real code
(set-up driven through `wizard.run` on small temporary projects, as `tests/test_w22_fs_36.py` does; the uninstall list
through `uninstall.listing` and `uninstall.github`). The failing tests are in `tests/test_d092_setup_outputs.py`: seven
`expectedFailure` tests (one for each issue, two for KI-66) and thirteen controls. No change reaches the core
(`scripts/sfk/*`, `scripts/factory.py`) in any of the six: every line is in a package. Where the build must read a
core name it does so without changing it (`flow.is_factory_branch`, `common.shown_key`), and the one core file that
calls into a changed package (`sfk/plan.py:971-975`, which calls `namecheck.ask` and `names.lines`) needs no edit.
None of the six touches `flow.py`, `runner.py`, `plan.py`, `queue.py`, `evidence.py`, `mergejob.py` or
`scripts/reporting/*` (overlaps are named in each section where a neighbour reads them).

Three issues are written in one line each in the plan, and the line can be read two ways. What was read, so the
reviewer can say "no, I meant the other" before anyone builds:
- KI-54, "set-up's list of older settings": read as the list `older.changes` prints ("These settings of the older file
  are changed by what I write"), plus the same values said beside each question (`older.beside`). Not read as the dated
  copy `unknown.left` keeps at a cut-over (that is a copy of a file whole, byte for byte, and was not garbled in any
  run).
- KI-61, "names the few that look like secrets first": read as the item set-up adds to the list for whoever
  administers GitHub from `lookscan.tracked_said`.
- KI-65, "the question shows the names in groups": read as the stop of `plan open` (`namecheck.ask`, groups already
  exist) and `precheck --repeated` (`names.lines`). The question set-up itself asks (`names.ASK`) is one fixed
  paragraph and does not grow with the project.

## KI-54: set-up's list of older settings is read whole and ends without blank lines

**Today.** When the project's settings file is an older install's (not stamped), set-up prints one line for each old
setting it changes: `older.changes` (`freshstart/older.py:381-392`, printed at `onboarding/wizard.py:1327`) puts
`endings.around(v, new)` into `'  %s: found %s, now %s'`. `around` (`chatstart/endings.py:18`) cuts the text of the two
values with `str()` of what the program holds, so: a value with line breaks puts the breaks into the line; a command
that ends in a new line makes the list end in blank lines; an escape character reaches the terminal; a list is printed
with the program's brackets and quotes (`['someone']`); a table is cut in the middle of a key (`...'where': 'x'}`).
The same values said beside each question (`older.beside`, `older.py:339-348`, used at `wizard.py:236`) are cut at 60
characters of `sayable()` with no care for line breaks either.

Reproduced: an older settings file with `test_cmd` set to `make check` followed by two line breaks and `label` holding
an escape sequence. Set-up printed `  test_cmd: found make check\n\n\n, now npm test` and `  label: found fac\x1b[31mtory,
now the default` (two output entries with line breaks and a raw escape inside them). With a long `sandbox` table the
line read `found ...'where': 'x', 'image': 'y'}, now ...'where': 'x', 'image': 'z'}`.

**Design.**
- One reader of a value, `older.said(value, room=200)` in `freshstart/older.py`. It starts from `sayable(value)` (which
  already says a secret as "a value that looks like a secret, not shown", a table as `key: value; key: value`, a list
  as its items joined by commas, so the program's brackets never show), escapes every control character (a line break
  is a space, any other as `\xNN`), collapses runs of white space and trims the ends (so nothing ends in a blank
  line), and cuts only after all that, at a word, saying `(N more characters)` when it cut.
- `changes` calls `endings.around(said(v), said(new))`: the cut keeps the part that differs (the promise of
  `tests/test_set_ups_endings.py:test_the_cut_keeps_the_part_that_differs` stays), but it now cuts a whole, clean
  line, not a Python repr. `beside` returns `' (found, not used: %s)' % said(value, 60)`. `around` itself is not
  changed.
- The heading line keeps its one leading blank line (it separates the list from what stands before); the list adds
  none at its end. `wizard.py:1327` is unchanged.
- Data: none stored. Migration: none. Existing assertions to check when built: `tests/test_set_up_second_round.py:437`
  and `:463` (same wording, a secret still named by its key only) and the list form `['someone']`, which becomes
  `someone` (no test pins the brackets).
- Size: core 0; packages: freshstart `older.py` +22 (about 16 new, 6 changed).

**Search for the same fault.** Query 1: `grep -rn "endings.around\|sayable(\|older.beside\|older.changes\|\.beside("
scripts --include=*.py`; query 2: `grep -rn "found %s, now\|(found, not used" scripts --include=*.py`; query 3: the
other places a value read from a settings file is printed: `unknown.shown` (`unknown.py:25`, used at `looking.py:219`
and `carry.py:148`) and `unknown.nested` (`unknown.py:60`). Every hit judged: `older.changes` and `older.beside` (the
fault, fixed above); `endings.around` has one caller, `older.changes` (kept, as above); `sayable` has callers only
inside `older.py` (kept, becomes the first step of `said`); `unknown.shown` and `unknown.nested` print a key's name
through `common.shown_key` (cut at 40, escaped, secret shapes withheld): no fault; `existing.py:105` says account
names the history found, joined by commas, and has no value of a settings file: no fault. A fourth thing the reading
found, not a fault of values: `wizard.py:1318-1323` prints `'\nThis changes %s:\n'` with a trailing break, so a blank
line separates the header from its diff lines. It is cosmetic, in a different list (a diff of the new file against the
old), and is left; the build may drop the trailing `\n` in the same change if the reviewer wants one rule (no test
pins it).

**Acceptance tests** (`TheListOfOlderSettings`): through a real set-up over an older file, a value with line breaks
and an escape sequence is one line each and the list does not end in a break (fails today; KI-54); controls: plain
values are one line each, `old: found X, now Y`, and a secret is not shown; a setting that does not change is not
listed. When built, add: a value longer than the room is cut at a word and says how many characters were cut; a list
is said as words.

## KI-61: the list for whoever administers GitHub names five files, and not the few that look real

**Today.** Set-up looks at every tracked file (`chatstart/lookscan.py`, `tracked_said`, `lookscan.py:185-210`, called at
`freshstart/existing.py:169`) and the item it adds to the list for whoever administers GitHub says
"In the N of M tracked files I read, K look like secrets: <the first five by path> and K-5 more. They are in the
project's history, so each must be rotated". Three faults in that one sentence. (1) The five are the first five in the
order `git ls-files` gives (`lookscan.py:136`, chunks in path order): a private key that sorts late is among "and 296
more". (2) A file found by its NAME alone (`leaving.named`, `lookscan.py:73-75`: `.env`, key files, never opened) and
a file whose TEXT holds a token are one list, and the count of files "read" leaves the first kind out: "In the 1 of 13
tracked files I read, 13 look like secrets". (3) Every one is said to need rotating, though a `.env` that holds `PORT=80`
holds nothing to rotate. On a project with hundreds of `.env`-like files, set-up's own list gives the administrator
hundreds of "must rotate" files and no way to see which few are real.

Reproduced: 12 files named `svcNN/.env` holding `PORT=80` and one file `zz/deploy.txt` holding a private key block.
Set-up said "In the 1 of 13 tracked files I read, 13 look like secrets: svc00/.env, svc01/.env, svc02/.env,
svc03/.env, svc04/.env and 8 more"; the key file was not named. With 300 files holding a token the item read "301 look
like secrets: .env, cfg/f000.env.ts, ... and 296 more" and went into `for-whoever-administers-github.txt` as it was.

**Design.**
- Rank by what was found, not by path. `lookscan.holds(data)` becomes `kind(data)`: the string `leaving.value_secret`
  already returns ('' for none, else what it found: 'a private key', 'a GitHub, Anthropic, OpenAI or AWS key', 'a
  password in an address', 'a secret written beside its name'). `_part` returns `(name, kind)` pairs, and a file found
  by name gets the kind `'a credential file by its name'` and is counted as not opened, not as read (`Look.named`).
- A table of strength in a new `secretshapes/strength.py` (secretshapes is "what a secret looks like, as a table of
  shapes"): `TIERS = (strong, written, named)`; `tier(kind)`; `grouped(found)` returning `[(tier, folder_counts, first)]`.
  Strong: a key block or a provider-shaped value (everything `leaving.value_secret` names except the next tier);
  written: a name beside a literal, a password in an address; named: a credential file by its name only.
- `tracked_said` words the item by tier, strongest first: "N files hold a key or token of a known shape: a, b, c
  (five at most, then and N more). Rotate these first." then "M hold a password or secret written beside its name:
  the first five" then "J are credential files by their name (.env, key files) and were not opened: the first
  three; look at each and rotate only what is real". Where more than five share a top folder, the folder is named with
  the count ("296 files under cfg/") instead of five names.
- The whole list, tier by tier, folder by folder, goes into the administrator's file as an attachment after the
  numbered items (`outside.admin_file`, `outside.py:134-145`, takes `attach=`; `Asker.later` stays one string per
  item). The screen and the file's numbered items stay short; nothing the owner needs is lost.
- `practice.py:259` (`len(lk.found)`) only counts and is unchanged; `Look.found` stays the flat list of names, in tier
  order, so every caller that counts keeps working.
- Data: no stored field. Migration: none. The sentence "They are in the project's history, so each must be rotated"
  stays for tiers one and two only.
- Size: core 0; packages: secretshapes `strength.py` +30 (new; 161 held of a ceiling of 200: fits), chatstart
  `lookscan.py` +14 net, freshstart `outside.py` +8, onboarding `wizard.py` +4 (`admin_file(..., attach=...)` call at
  `wizard.py:~1549` and the attachment text collected at `wizard.py:~1337`).

**Search for the same fault.** Query 1: `grep -rn "look like secrets\|looks like a secret\|hold a secret" scripts
--include=*.py`; query 2: `grep -rn "\.found\b" scripts/chatstart scripts/freshstart scripts/onboarding
scripts/adoption`; query 3: `grep -rn "\[:FOUND_SHOWN\]\|and %d more" scripts/chatstart scripts/freshstart
scripts/onboarding scripts/adoption scripts/projectasks scripts/setupguard`. Judged: `lookscan.tracked_said` is the
fault; `practice.py:258-259` counts only (no names: unchanged); `newhome.py:30` labels a kind in the new-home look by
count (no names listed: no fault); `answers.py:38,153` and `adoption/adopt.py:252-309` are about a file the owner gave
or a finding on one commit, one at a time (no list of hundreds); the many "and N more" lists (`runsigns.py`,
`signkinds.py`, `surfacenames.py`, `ownsettings.py:345`, `looking.py:121`, `older.py:236,284`) cap at 5 to 20 names and
carry a count, and none of them says "rotate": no fault of this kind. `older.readers` caps at eight with the words
"and more" and no count: noted, out of this issue's scope (KI-54's neighbour; no flaw reproduced).

**Acceptance tests** (`TheListForWhoeverAdministersGitHub`): a private key file that sorts after twelve credential-named
files is named (fails today; KI-61); controls: one secret file is named and a clean project says none; the sentence
never names more than five files (still true after the change). When built, add: the count of files read excludes the
files found by name; the whole list is in the administrator's file; a folder with hundreds of files is named once with
its count.

## KI-63: a refused set-up leaves a record of the kit in `.git`

**Today.** Set-up writes into `.git` before it is refused: `.git/kit-made.json` (the kit's record of the files it wrote,
as digests, and of the lines it added to `info/exclude`; read by `fresh uninstall`), `.git/kit-setup-digest` and, from
the owner's typed words, the pointer `refs/remotes/origin/HEAD`. A refusal (`journal.undo()` at `wizard.py:1401-1411,
1461, 1472, 1528`, or `undone` at `wizard.py:1577`) takes back the files and the digest, because they went through the
journal (`install.Journal`, `install.py:270-310`) and `guard.write` (`guard.py:305`). It does not take back
`kit-made.json`: `madeby.note_made` (`freshstart/madeby.py:35-37`, called from `note_files` at `madeby.py:45-52`, from
`wizard.py:1399` and `:1510`) writes it straight, outside the journal, and `guard._known` (`guard.py:116-132`) does not
list it either, so a killed run's clean-up would not take it back. The record is left naming files that are not there.
Harmless, as the known-issues row says (uninstall reads a digest and a file that is gone is not listed), but it is a
stranger in `.git` after a run that said "Nothing in your project was kept".

Reproduced: a set-up over an existing project where the publish step was refused with `FactoryError`. Set-up printed
"PROBLEM GitHub refused the branch" and "Nothing in your project was kept: your files are as they were before set-up".
Files new in `.git` afterwards: `kit-made.json` (and git's own `FETCH_HEAD`). Its content listed `docs/plan/requirement.md`,
`docs/program/PRD.md`, `.factory/lessons.md` and the exclude line `.factory/local-leak-terms.txt`, none of them on disk.
`kit-setup-digest`, the marker, the lock and `info/exclude` were clean.

**Design.**
- The record goes through the run's own journal. `madeby.note_made` writes with `guard.write(path, text, yes=…)`
  when a run is open (`guard.NOW`) and the run is a set-up, else as today (protect, uninstall and install write it
  outside a set-up). `guard.write` gets one keyword, `yes` (passed to `before`, `guard.py:305`): the flag already means
  "a write the owner typed a yes to: a run that ends well keeps it, one that stops takes it back" (`kept_yes`,
  `undo_yes`, `guard.py:286-300`), which is exactly what this record needs. Taking back restores the text the record
  had before the run (a set-up refused after a good one leaves the good one's record as it was), or deletes the file
  when there was none.
- `guard._known` lists `.git/kit-made.json`, so a killed run's clean-up (`guard.clean`) may take it back too.
- The success paths keep it: `clean_working_copy` (`wizard.py:264-268`) already calls `guard.kept_yes()` before
  `journal.undo()`; the one success path that does not, the run that sends nothing (`wizard.py:~1571`, the files stay),
  gets the same `guard.kept_yes()` call before `guard.kept_files`.
- The pointer `refs/remotes/origin/HEAD`: `signscan.keep_branch` (`freshstart/signscan.py:123-142`) writes it with
  `git symbolic-ref` after the owner's typed answer, and nothing takes it back. It is one file with the text
  `ref: refs/remotes/origin/NAME`: the same hook, `guard.before(path, old_or_None, yes=True)` and `guard.will` before the
  `symbolic-ref` call (a no-op outside a run: `sfk/answers.py:85` calls `keep_branch` from the owner's own commands too).
  Not reproduced here (it runs only after a typed yes at a terminal, which a test does not give); the design is from
  the code, and the acceptance list says so.
- Left in `.git` on purpose, and the test says so: git's own `FETCH_HEAD`, and `factory-git.lock` (`sfk/common.py:1744`,
  an empty file every kit command that fetches opens: a lock file must stay, deleting one that another process holds is
  the fault a lock exists to prevent).
- Data: the record keeps its shape. Migration: none; a record from an earlier run is read as before.
- Size: core 0; packages: freshstart `madeby.py` +6, `signscan.py` +8; setupguard `guard.py` +5 (`yes` keyword, one
  `_known` entry); onboarding `wizard.py` +2.

**Search for the same fault.** Query: `grep -rn "git-path\|'\.git'\|absolute-git-dir\|kit-made\|kit-setup-digest\|info/exclude\|remotes/origin/HEAD\|factory-git.lock\|set-head\|note_made\|note_files\|note_exclude\|keep_out_of_git" scripts --include=*.py`
(leaving out the reads of `.git` that only look). Every write judged: `madeby.note_*` (the fault, above);
`older.keep` writes `kit-setup-digest` through `guard.write` (taken back: control test); `names.exclude`
(`chatstart/names.py:57`) writes `info/exclude` through `madeby.excluded(guard.write ...)` (the line is taken back, its
record is covered by the fix); `outside.keep_out_of_git` (`outside.py:42-55`) writes `info/exclude` directly, but is
called from `handoff.write` (`handoff.py:220`), the last step of a set-up that did not end in a refusal, and its line
is kept on purpose with the note for tomorrow: no fault; `install.py:412` (`note_exclude` of install) is install's own
run, outside this issue; `setup.py:1012` (`note_made(... 'protection')`) is `protect --apply`, an outward act the record
exists for; `signscan.keep_branch` (the pointer, above); `newhome.py` writes `.git` of a folder it created itself
(removed whole when the new home is refused); `homeconfig.py:19` writes the new home's own config. `sfk/common.py:1744`
is the lock above.

**Acceptance tests** (`TheRefusedSetUp`): after a refusal at the publish step, `.git` holds no file that was not
there before, but git's own and the lock (fails today; KI-63); controls: the digest, the marker, the lock and the exclude
line are all gone after the refusal; a set-up that ends well keeps `kit-made.json` with the files it wrote. When built,
add: a set-up refused after a good one leaves the good one's record byte for byte; a killed run's clean-up takes the
record back; the pointer is restored after a refusal (needs the owner's typed words at a terminal: through the pty
harness of `tests/test_the_whole_first_day*.py`).

**The marker lines of a master document (added at the reviewer's word).** The same flaw was named for the two lines
set-up adds to a project's own `docs/program/PRD.md` after the owner's typed yes: a refused set-up must take them back.
It could not be reproduced. Both exits take them back: a refusal that raises goes through `wizard.run`'s `except
BaseException` and `guard.undo_yes()` (`wizard.py:1177`), and a refusal that returns (`return len(bad)` at
`wizard.py:1465`) leaves the file as it was in the run made for this page, with the line "Nothing in your project was
kept". The two controls in `TheMarkerLinesOfAMasterDocumentGoBackWithARefusedSetUp` pass today and pin both. If the
reviewer saw the lines stay, the exit is one this run did not drive (the reviewer's steps are needed): the search to
make is every `return` after `older.master_stop` in `_run` that does not pass through `journal.undo()` or `undo_yes()`.

## KI-64: set-up and doctor give one figure for the disk

**Today.** Three codes say how much disk the same project needs and how much is free, from three places.
(1) Set-up's first line, `copyroom.first_lines` (`management/copyroom.py:163-180`, called at `wizard.py:1223` before the
first question), reads the free space of `tempfile.gettempdir()` and the files of `HEAD`, says `2 * (size // MB + 1)`.
(2) The proof of the gate refuses through `copyroom.numbers` (`gates.py:263`) at the folder its copy goes in: inside
`.git` of the project, because set-up runs the proof under `guard.scratch()` (`wizard.py:1441`, `guard.py:406-420`), which
points `tempfile.tempdir` at `.git/kilburn-scratch-PID`. Its need is `copies * size // MB + 1`, a different rounding.
(3) Doctor, `copyroom.doctor_lines` (`copyroom.py:209-227`, called at `onboarding/setup.py:320`), reads the free space of
the project's own folder and the files of `origin/main` (`needs`, `copyroom.py:127-137`, not `HEAD`). So on a machine
where the system's temporary folder and the project are on different disks, set-up says one number free, the proof
refuses on another and doctor warns on a third; on one disk the three still differ by rounding and by which commit
they measured (a project with unpushed files). "Free the larger of the two" is the workaround.

Reproduced with the one thing a test can fake, the disk's free space by path (a project of three 1 MB files, pushed;
4 MB free under the project, 5 MB elsewhere). Set-up's first line said "5 MB are free", the proof's own line said "4 MB
are free", doctor said "4 MB are free". With one disk (5 and 5) all three agreed, and with 500 MB nothing was said.
Also reproduced without faking: after the files are only committed, not pushed, `needs` (doctor) measured 1 MB of
`origin/main` where set-up's first line measured 3 MB of `HEAD`.

**Design.**
- One place says where the kit's copies are made and how much is free there: `copyroom.where_copies(root)` returns the
  folder the proof's scratch copies go in (`guard.copy_parent(root)`, a three-line function beside `guard._dir`:
  `.git` of the project when there is one, else `.factory`) and `copyroom.free_mb(where)` reads
  `shutil.disk_usage(nearest(where))`. `first_lines` and `doctor_lines` call these; `room`/`numbers` already take the
  folder the caller gives, and the proof's call is unchanged (`gates.py:263` is core and needs no edit).
- One rounding: `copyroom.mb(size, copies=1)`, `-(-copies * size // 2**20)`, used by `room`, `first_lines`, `needs`.
- One commit: `copyroom.main_ref(root, cfg)` (origin's main when it is there, else `HEAD`), now written out three times
  (`area_mb`, `needs`, `advice`), used by those and by `first_lines` (which has no settings yet: it takes
  `cfg=None` and reads the main the settings or the default name).
- Set-up and doctor both say the line of `disk_line(root, cfg)`: "The kit's copies are made in <where> (on the disk of
  <where>): the proof needs N MB, the agents at once M MB, F MB are free." Nothing else of the wording changes in
  `advice` (it says what a work area takes and never what is free; it stays).
- Data: none. Migration: none. A doctor line is compared by `reporting/pagenotes.py:69` only for the checks machine's
  own sentence (`copyroom.SHORT`), which is not changed.
- Overlap, read not changed: `sfk/mergejob.py:926` (`room_to_grade`) and `sfk/common.py:1803` (`room_for`) call
  `copyroom.numbers` with `where` they choose (the merge job's own temporary folder, on the checks machine: a different
  machine from set-up, so a different disk is right there); the signature of `numbers` and `room` is kept.
- Size: core 0; packages: management `copyroom.py` +24/-10 (net +14), setupguard `guard.py` +5.

**Search for the same fault.** Query 1: `grep -rn "disk_usage\|gettempdir" scripts --include=*.py`; query 2: `grep -rn
"MB are free\|MB of free disk\|MB free\|of disk and" scripts --include=*.py`. Judged: `copyroom.py:77,104,170,214` (the
fault: four readers, three folders); `sfk/mergejob.py:936`, `release.py:135`, `servers.py:227`, `learn.py:68`,
`infra/run.py:38` ask `room_for` about the temporary folder of the process that makes the copy (the machine that runs
it): right where they are; `sfk/budget.py:70` reads the root's disk for the agent budget (the same disk as `.git`
unless `.git` is a link; it will read `where_copies` too so the page, doctor and set-up cannot differ: one line);
`sfk/sandbox.py:300` is the box's own disk; `chatstart/precheck.py:452` (`MIN_DISK` of the computer check) reads the
root: same one-disk rule, a floor not a figure; `freshstart/sparse.py:91` reads `nearest(where)` of its own folder (a
new home's): right. `sfk/budget.py` is core: its one-line change to call `where_copies` is optional and is the only
core line this group could touch (about 2); leaving it out leaves one reader of `str(root)` that is the same disk in
every case but a linked `.git`.

**Acceptance tests** (`TheOneFigureForTheDisk`): with the project's disk and the system's temporary disk giving
different free space, the free figure in set-up's first line and in doctor's line equals the figure the proof says
(fails today; KI-64; the test also asserts that the proof's folder is under `.git`); controls: with one disk the three
agree; with plenty of room none says anything. When built, add: the need rounds the same way in all three; unpushed
files are measured the same way by set-up and doctor.

## KI-65: the question about names shows a thousand words in one line

**Today.** `plan open` stops, when words or links that look like names have no yes yet, with `namecheck.ask`
(`freshstart/namecheck.py:49-58`, called from `sfk/plan.py:975`). It already groups: links to the project's own
repository, to well-known sites, file names, other links, and "words that look like people or companies"
(`chatstart/namegroups.py`). But two groups are `WHOLE` (`namegroups.py:27`) and `namegroups.words`
(`namegroups.py:76-82`) joins every name of a whole group into one line, so a large plan's single group of
capitalised words is one line of thousands of characters, and the one typed yes covers names nobody can read in a
screen. `precheck --repeated` has the same shape: `names.lines` (`chatstart/names.py:96-104`) prints
`'Words and links that look like names: ' + ', '.join(looks)`.

Reproduced: 400 distinct capitalised words in a plan text. `namecheck.ask` returned one group line of 4,739 characters
naming all 400; `names.lines` returned one line of 4,726.

**Design.**
- `namegroups.words(got, listed, cap=SHOWN)` with `SHOWN = 12`: a `WHOLE` group is said with its first twelve names, then
  "and N more: all of them are in <listed>" (the file is written by `namegroups.keep` before the question is said, as
  now: `namecheck.ask` calls `keep` first). Counts stay on every group, so "N words that look like people or
  companies: a, b, ... (12 of N)".
- The people group is split by shape so a long one reads in a few lines, each a group of its own with its own count
  and cap: names of two or more words ("Acme Corp"), single capitalised words, words in capitals ("ACME"), words with a
  digit. `namegroups.groups` returns the shape as part of the kind (`people:multi`, `people:single`, `people:caps`,
  `people:digit`); `ORDER` and `LABELS` get four rows for one. The typed yes stays one yes over the whole set (the
  digest of `answers.set_digest(left)` is of every name, not of the shown ones: `sfk/answers.py:108`, unchanged), and
  the line says so: "this says yes to N names and links: the ones shown and the ones in <file>; read the file first".
- `names.lines` calls the same `namegroups.words` so `precheck --repeated` and `plan open` say the same short thing.
- Data: the file `.factory/work/names-asked.txt` keeps the whole list, group by group, as it does now. Migration: none.
- Overlap: `sfk/plan.py:971-975` is the one core caller of `ask` and `lines`; both signatures keep working (the new
  `cap` has a default), so `plan.py` is not edited.
- Size: core 0; packages: chatstart `namegroups.py` +14, `names.py` +2; freshstart `namecheck.py` +4.

**Search for the same fault.** Query: `grep -rn "namecheck.candidates\|names.lines\|namegroups.words" scripts
--include=*.py`, then every `', '.join(` over names from those. Judged: `namecheck.ask` and `names.lines` (the fault);
`sfk/answers.py:102` and `names.py:161-174,271` take the candidates as a set to compare and print nothing;
`names.lines`' own REFUSED line joins the names of the owner's list found in the text (the owner's own short list: no
fault); `chatstart/answers.py:180` caps at eight with a count: no fault. The set-up question itself (`names.ASK`,
`setupsays.names_asked`) is fixed text: no fault.

**Acceptance tests** (`TheQuestionAboutNames`): 400 names are said in lines of under 600 characters with the count
kept (fails today; KI-65); controls: five names are all said whole and the whole list of 400 is in the kept file;
links to a well-known site are counted and not named. When built, add: the first twelve are named and the line says
how many more; `names.lines` and `ask` say the same groups.

## KI-66: the uninstall list names a card and a branch that are not the kit's

**Today.** `fresh uninstall` (`freshstart/uninstall.py`) lists only what it can show was the kit's, except in three
places. (1) Open cards, `uninstall.py:507-515`: every open issue that has the label (`gh.issues(label)`), whoever wrote
it, as "the open cards (N)" with `gh issue close ...` for each (the queue's own reading, `queue.opened`,
`queue.py:205`, counts only issues written by the queue's accounts, because "anyone can label an issue"). (2) Local
branches, `uninstall.py:468-474`: `refs/heads/factory/` as "the local task branches". (3) The same prefix on GitHub,
`uninstall.py:516-524` (`git/matching-refs/heads/factory/`), with `git push origin --delete`. The kit's task branches
are not under `factory/` at all: they are `task/<id>`, `plan/<id>`, `lessons/<id>` and the settings branch
`factory/setup[-N]` (`flow.FACTORY_BRANCH`, `sfk/flow.py:99`; `flow.branch`, `flow.py:91`). So the list names any
`factory/...` branch of the owner's as the kit's, and never names the kit's own. (A fourth, smaller: the page issue is
listed with a close command even when its marker is not in its body, `uninstall.py:497-500`: it is only the `sure` flag
that is false.) Nothing is run by the listing, and `--undo` removes only verified items; the harm is the line itself
and the command it prints.

Reproduced: an issue by a stranger with the label, and a branch `factory/someone-elses`: the list named
"the open cards (1)" with `gh issue close 31`, and "the task branches (1)" with `git push origin --delete
factory/someone-elses`. In a project with a local `factory/mine` and a local `task/R-1-real`: "the local task branches
(1)" with `git branch -d factory/mine`; the kit's `task/R-1-real` was not named.

**Design.**
- One rule for the kit's branches: `flow.is_factory_branch(name)` (the regex above, read not changed), applied to local
  (`git for-each-ref refs/heads/task/ refs/heads/plan/ refs/heads/lessons/ refs/heads/factory/setup`) and remote
  (`matching-refs` for the same prefixes) listings. A branch that matches and has a pull request from one of the kit's
  accounts (`gh.prs_for_branch(name)`, the test `guard.usable_branch` uses) is listed with its delete command; one that
  matches and has none, or whose GitHub could not be asked, is listed by name only as "named like the kit's, nobody of
  the kit's opened a pull request from it: not listed to delete" inside the `kept` text of its slot. The first lines
  of `UNREAD_ON_GITHUB` (`uninstall.py:75`) say "the factory/ branches": changed to "the task, plan and lessons
  branches".
- Cards: only issues written by the kit's accounts, the same set `queue.opened` builds (`gh.login()` and the merger and
  runner accounts of the settings). The three lines of that set are written in `uninstall.py` (a comment names
  `queue.opened`): `queue.py` is not touched. The other labelled issues are counted in `kept`: "N open issues carry the
  label and were not opened by the kit's accounts: not listed".
- The page issue: the close command is printed only when `sure` (its marker is in its body); otherwise the item is a
  look ("may be yours or the kit's"), as the labels and the protection already are.
- Data: none. Migration: none (the list is built each time).
- Size: core 0 (reads `flow.is_factory_branch`); packages: freshstart `uninstall.py` +30 net.

**Search for the same fault.** Query 1: `grep -n "factory/\|refs/heads\|matching-refs\|gh.issues\|issues_all"
scripts/freshstart/uninstall.py`; query 2: every `add(`/`kept(` with an undo that is a command, reading each for "can
this name something the owner made?". Judged: local and remote branches and cards (the faults); the page issue (above);
labels (`uninstall.py:502-506`): by name from the kit's own table (`publish.LABELS`, `risk_labels`), listed as a look
with no command: no fault; protection (`:526-537`): the kit's own record or a look: no fault; the refs `factory/setup`
and the claim ref: looks: no fault; `.gitignore` lines: a look, `sure` false, no command; the approval store
(`:429-436`): the folder is named by the settings and the line says "your records ... never removed by the kit": the
printed `rm -r` is the owner's to run, said so; the killed set-up's half-made files (`:~395-399`): paths read from a
marker anyone can write, shown through `shown()`, no removal, "run set-up again": no fault. The two other readers of
the same prefix outside uninstall: `outside.py` and `publish.py:11` say `factory/setup` only: no fault.

**Acceptance tests** (`TheListOfWhatTheKitMade`): a card a stranger labelled is not listed as the kit's (fails today;
KI-66); a branch of the owner's under `factory/` is not named and a task branch of the kit's is (fails today; KI-66);
controls: a card the runner opened is listed with its close command; no card, no line; no such branch, no line. When
built, add: a branch named like the kit's with no pull request of the kit's is said in the kept text and has no
delete command; the page issue without its marker has no command.

## Sizes together, and the ceilings

All six in packages, nothing in the core. Lines are estimates of net growth; ceilings are those of `CONTRIBUTING.md`
rule 5 and the headroom is what the folder holds now against its ceiling.

| Package | KI | net lines | headroom now |
|---|---|---|---|
| freshstart | 54 +22, 61 +8, 63 +14, 65 +4, 66 +30 | about +78 | 93 |
| chatstart | 61 +14, 65 +16 | about +30 | 38 |
| secretshapes | 61 +30 (new `strength.py`) | +30 | 39 |
| onboarding | 61 +4, 63 +2 | +6 | 94 |
| management | 64 +14 | +14 | 57 |
| setupguard | 63 +5, 64 +5 | +10 | 67 |
| core | 0 (64 optional +2 in `sfk/budget.py`) | 0 | 4,712 to the 30,000 of 0.9.2 |

No ceiling needs a raise for this group alone. Two are close enough that any other 0.9.2 group landing in them breaks
the ceiling test: freshstart (leaves about 15 lines) and chatstart (leaves about 8). If another group also grows
either, the owner raises it (freshstart to 13,200, chatstart to 5,700), in the change that needs it. To keep chatstart
clear, `strength.py` is put in secretshapes and the name-display helper stays in the two small functions above rather
than in a new chatstart module.

## Group 3: plan, cut-over and the rest

Group 3 of track D (design only). Each fault below was reproduced against the real code first; the failing tests are in
`tests/test_d092_plan_and_cutover.py`, each marked `expectedFailure` with its id, and each beside a control that passes
today. Core is `scripts/sfk/*` and `scripts/factory.py`; every package is `scripts/<name>/`. Nothing in this group
touches `flow.py`, `runner.py`, `plan.py`, `queue.py`, `evidence.py`, `mergejob.py` or `scripts/reporting/*`; the one
reader of those that the design relies on is named in KI-53 and KI-68.

Size at a glance (headroom is the ceiling that stands in CONTRIBUTING.md minus the count at this commit):

| id | core lines | package lines | ceiling raise |
|---|---|---|---|
| KI-50 | 0 | onboarding +10 | none (onboarding 3,706 of 3,800) |
| KI-53 | 0 | adoption +6 | **adoption: 1,799 of 1,800, so 1,800 to 1,900** |
| KI-56 | 0 | kitkeeping +45 (new file) | **kitkeeping: 676 of 700, so 700 to 800** |
| KI-67 | 0 | chatstart +28 | none (chatstart 5,562 of 5,600, 38 spare: tight, see below) |
| KI-68 | 0 | management +14 | none (management 2,343 of 2,400) |
| KI-69 | 0 net (one line changed in `common.py`) | onboarding +8 | none (with KI-50: 3,706 + 18 = 3,724) |

## KI-50: a second set-up with the same answers opens a settings pull request identical to main

**Today.** `publish.open_settings_pr` (`scripts/onboarding/publish.py:74`) decides between three cases only: a pull
request is open and conflicts (closed, opened again, line 80), one is open (brought up to date, line 88), or none is
(branch made, every file put, `create_pr` at line 118). It never reads the files on `main` in the third case, so files
that already equal `main` still become a branch and a pull request whose diff is empty. A second set-up with the same
answers writes the same settings text (page issue number kept, same stamp), and that is exactly this case. Reproduced
with the in-memory GitHub: `main` holds the file, `open_settings_pr(gh, 'main', [(same path, same text)], ...)` returns
`#1` and `gh.created_prs` holds it.

**Design.**
- In `open_settings_pr`, after the `open_now` branch returns and before `made = builder.branch_sha(branch)`: keep
  `changed = [(p, t) for p, t in files if builder.file_on(main, p)[0] != t]`. When `files` is not empty and `changed` is
  empty, say `out('main already holds these settings: no settings pull request was opened')` and `return 0`.
  Everything else is as today, with `files` replaced by `changed` for the writes (a file equal to `main` is not put on
  the branch, so the pull request shows only what differs).
- An empty `files` list is left as today (it still reaches the "could not find the branch main" refusal that
  `tests/test_w14_round2.py:795` holds): the guard is `if files and not changed`.
- The return value `0` is falsy. The only caller that uses it, `wizard.py:1543` (`mine = 2 if pr else 1`) and the
  first-page text (`if body.get('page_issue') and pr`) and `clean_working_copy` (`if pr and not bad`) already treat a
  falsy `pr` as "no pull request", which is what a first set-up that changed nothing needs. `adopt.py:957` and
  `choose.py:86` return or ignore the number as before.
- An open settings pull request that, once brought up to date, holds exactly main's files is left as it is (it is the
  owner's to close): not in this design, said in the build's change note.
- Data: none. Migration: none.

**Search for the same fault.** Query: `grep -rn "create_pr(" scripts --include=*.py`, and `grep -rn "open_settings_pr"
scripts --include=*.py`. Hits: `publish.py:118` (the fault); callers of `open_settings_pr` at `publish.py:142`,
`choose.py:86`, `adopt.py:957` all go through the one function, so one fix covers all three (`choose.py` writes one
changed settings file and always differs; `adopt.py` passes `[]` plus extras when nothing changed: the empty-list guard
above keeps its refusal); `sfk/plan.py:1063` opens a plan or lessons change from a commit the runner just made (never
equal to main, not a hit); `protection/steps.py:80` opens the owners-file proposal after reading the branch's file and
comparing it with `want` (line 56), and its caller proposes only when main lacks it: not reproduced, judged not a hit.

**Acceptance tests** (`TheSecondSetUpWithTheSameAnswers`): files equal to main open no pull request (fails today:
`created_prs` holds `#1`); controls: settings that differ open one pull request; one equal file and one new file still
open it; the same changed answers twice leave one pull request.

**Size.** Core 0. Package: onboarding +10 (`publish.py`). No ceiling raise.

## KI-53: the cut-over lists the factory's own spec pull request as "held until it ends"

**Today.** `cutover.merge_marks` (`scripts/adoption/cutover.py:258`) returns every open pull request that carries a
`factory/merge` status by the machine's account; `held_changes` (line 268) keeps those whose text starts with
`ready; lands after the cut-over` or `held: `, and `steps_in_words` (line 242, "Held until it ends: #N") and
`held_notes` (line 466, "N approved changes ready; lands after the cut-over") read it. The merge job writes that mark on
any approved, passing change while `lander` is `old` unless `is_own_change` (`mergejob.py:2504`) says it is a plan or
lessons change (`task/<id>.p`, `.l`); a spec pull request (`task/<id>.s`) is not in that list, so the factory's own spec
pull request, written by the builder account, gets the mark and is listed. Reproduced on an adopting project
(`adoption: ''`, `lander: old`): a spec pull request `task/1.s` by the builder account, approved by the spec checker
and the owner, one machine pass, the status reads `ready; lands after the cut-over`, and `held_changes` returns `[1]`.

**Design.**
- The fix is in the reader, in the one function both readers share: `merge_marks(gh, cfg)` skips a pull request that is
  the factory's own spec change. New helper `own_spec(pr, cfg, me)` in `cutover.py`: the head ref matches
  `^task/[^/]+\.s$` and the author is one of `adopt.accounts(cfg, me)` (the builder, reviewers, runner or merger
  login), compared in lower case. The author is read from the pull request (`pr['user']['login']`), as the known-issue
  row says to do by hand.
- A build pull request (`task/<id>`) by the builder is still held and listed (it is the project's change waiting on
  the old queue's end); a spec-shaped branch by a person stays listed (the author check).
- Not done here, and named: making the merge job land (or never mark) the factory's own spec during a cut-over, by adding
  `.s` to `mergejob.is_own_change`. That is the other fix and it is in `mergejob.py` (track overlap); the reader's
  filter is enough for the line and does not decide it.
- Data: none. Migration: none.

**Search for the same fault.** Query: `grep -rn "merge_marks\|held_changes\|created_by_factory\|old_prs(\|is_own_change"
scripts --include=*.py`. Hits judged: `cutover.py:258 merge_marks` (the fault; the one place to fix); `cutover.py:268
held_changes` and `cutover.py:466 held_notes` (read `merge_marks`: fixed by it); `cutover.py:24 old_prs`, `:110
agents_stopped`, `:424` (use `created_by_factory`, which already excludes the factory's own, and a spec pull request is
recorded as the runner's opening by `adopt.record_openings`: not the fault); `cutover.py:75 own_label_off` and
`mergejob.py:2677,2787,3364`, `notes.py:136`, `infra/run.py:202`, `settingswords.py:73`, `health.py:159`, `adopt.py:122,440,
818` (all ask "is it the factory's own" the right way round); `mergejob.py:2504 is_own_change` and `:2994` (the
cause, in another track's file: not edited, named). Overlap: `mergejob.py` (read only).

**Acceptance tests** (`TheFactorysOwnSpecPullRequestInTheCutOver`): the spec pull request, approved and marked by the
real merge job, is not in `held_changes` (fails today: `[1]`); controls: the build pull request is held and listed; a
spec-shaped branch by a person is still listed; with nothing marked nothing is held.

**Size.** Core 0. Package: adoption +6. **The adoption ceiling (1,800) holds 1,799 now: raise it to 1,900** (or move
`own_spec` to `scripts/reporting`'s neighbour `management`, which has 57 spare; the engineer building it chooses).

## KI-56: the release step sets the published version

**Today.** The kit's version has one home, `scripts/sfk/__init__.py:4` (`__version__ = '0.9.1'`), repeated in
`pyproject.toml:3`, `uv.lock` and every "Version X.Y.Z." sentence. Between releases it shows the last published number
(a record written by a development build of 0.9.2 says `kit: 0.9.1`, `management/runs.py:62`; `factory --version`,
`chatstart/kitid.py:46` and the skill stamp, `onboarding/install.py:76`, say it too). The release step is step 3 of
`docs/PUBLISHING.md` (line 68): one command, `python3 - <<'VERSION'` (line 77), that holds `NEW = '0.9.1'` (line 82) as
a literal, and prose that names 0.9.1 in several places. So the step sets the number of the first public release and no other:
for 0.9.2 it sets 0.9.1 again, and nothing in the tree says to edit the literal. Reproduced: the guide's own command,
extracted from the page and run on a small tree whose version is 0.9.1 and asked for 0.9.2, leaves all four homes at
0.9.1.

**Design.**
- One tool, not a heredoc: `scripts/kitkeeping/setversion.py` (a runnable file with no relative imports, so
  `python3 scripts/kitkeeping/setversion.py 0.9.2` works from the working folder). `set_version(root, new)` does what the
  guide's command does today, with `new` an argument: reads the current version from `sfk/__init__.py`; refuses a `new`
  that is not `X.Y.Z` or is lower than the current one; sets `pyproject.toml`, `scripts/sfk/__init__.py` and the
  `name = "kilburn"` block of `uv.lock`; finds every tracked `*.md` outside `changes/` that holds `Version <old>.` and
  changes it; prints `<file> set to <new>` or `NOT CHANGED: look at the file by hand` for each; and exits 1 when any file
  was not changed.
- `docs/PUBLISHING.md` step 3 becomes "Set the version you are publishing" followed by that one line with the version as
  its argument, and the check lines read "prints <the version>". The CHANGELOG sentence and the commit message give
  `<the version>` where they give 0.9.1 now. (The change note says it; the step's other prose is the build's to edit.)
- The shape of the guide test that holds it: `tests/test_w22_publish_round.py:179` already reads the page's version
  command by the package name; it is changed to read the new line.
- The development tree keeps showing the last published number. A `.dev` marker in `__version__` was weighed and not
  chosen: `tests/test_documents.py:478,536` and the `Version X.` sentences compare `__version__` with the pages, and
  `uv.lock` would have to carry the marker too; the release command would still be the one that removes it.
- Data: none. Migration: none (no stored record changes; `kit` in records is read by the rules of its day, as before).

**Search for the same fault.** Query: `grep -rn "0\.9\.1" docs/PUBLISHING.md scripts --include=*.py --include=*.md`, and
`grep -rn "__version__" scripts --include=*.py`. Hits judged: `PUBLISHING.md:68,82,86,95,173` and the CHANGELOG entry
text (the literals: the fault, replaced by the argument and `<the version>`); `scripts/sfk/__init__.py:4`,
`pyproject.toml:3`, `uv.lock` (the three homes the tool sets); `export.py:87`, `runs.py:62`, `install.py:30,76,205,581`,
`uninstall.py:396`, `skillclash.py:71`, `kitid.py:11,46`, `command.py:46` (readers of `__version__`, never writers: not a
hit). README "Project status" and `docs/program/PRD.md:5` are the "Version X." pages the tool changes.

**Acceptance tests** (`TheReleaseStepSetsTheVersion`): the guide's command, asked for 0.9.2, sets every home to 0.9.2
(fails today: all four stay 0.9.1, because the literal is written); controls: asked for 0.9.1 it sets every home and
the README line and leaves a note under `changes/` alone; the kit's own tree has one version in its three homes and its
README.

**Size.** Core 0. Package: kitkeeping +45 (new file). **The kitkeeping ceiling (700) holds 676: raise it to 800**, or put
the file in `maintainers` (250 of 250, which would need the same raise).

## KI-67: `oldplan take` leaves out closed tasks and fills a blank field from its heading

**Today.** `oldshape.closed_rows` (`scripts/chatstart/oldshape.py:80`) marks a row `closed` only for a table row whose
status cell says done, and `tidy` calls it only for tables (lines 112 and 129). A ticked item (`- [x] Export a CSV
report`) is a plain `text` line, so `planconvert.prepare` (`planconvert.py:316`) quotes it and `plan ids` makes it a
requirement. Second fault, in the same table code: a row of a table of ids is rewritten from its cells by
`' | '.join(c for n, c in enumerate(row) if n != col and c)` (`oldshape.py:125`): a blank cell is dropped, so the
next cell's words stand where the field's should (`| T-3 | | open | ann |` becomes the requirement "open | ann" under
T-3, the status read as the task). Reproduced with `planconvert.prepare` on a plan with a ticked item and a table whose
third row has a blank task cell; `take` stores exactly what `prepare` returns.

**Design.** (My reading of "fills a blank field from its heading": a blank cell is written as its column's heading and
the word `(blank)`, never dropped and never replaced by a neighbour's words. If the owner meant another fill, the
heading is at hand in `info['head']` and the test names the one reading.)
- Closed items: in `tidy`, after the anchors are marked, a `text` line that is a list item whose box is ticked
  (`^\s*[-*+]\s*\[[xX]\]`) is marked `closed`, like a closed table row; `prepare` already skips `closed`, and `survey`
  and `report` already list them. The report gains one sentence for ticked items beside the table one (the existing
  `table rows say closed or done` sentence, held by `test_the_old_plan_of_a_real_project.py:1042,1060`, is left as is;
  the new one counts only list items: `N ticked items are no requirements, they are for oldplan evidence: lines ...`).
  Not marked closed: `~~struck~~` and "(done)" in prose (a sign too loose to take a task off the list on); stated in the
  note.
- Blank cells: in the id-table rewrite, build `rest` from `head` and `row`: each non-id cell `c` is kept as written, a
  blank one becomes `'%s (blank)' % plain(head[n])` (the header cell, or `column N` when the header has none). A
  trailing blank cell (`| T-1 | Login | Done | |`) is not written at all (no information), and a row of only an id
  stays `empty` as today.
- Data: none (the stored copy of the old plan is untouched; only the text handed to `plan ids` changes). Migration:
  none.

**Search for the same fault.** Queries: `grep -rn "\[xX\]" scripts --include=*.py` (hits: `planconvert.py:25 BOX`, a
sign that the file is a plan, not a closed-item reader: judged not a hit) and `grep -rn "' | '.join" scripts/chatstart`
(hit: `oldshape.py:125`, the fault). A third query, `grep -n "closed" scripts/chatstart/*.py`, shows `closed` is read in
`planconvert.prepare:316` (skips it) and `oldshape.survey/report` (counts it): both already take a ticked item once it
is marked. The no-id board (`oldshape.py:106`) keeps each row as written, blank cells and all: not a hit.

**Acceptance tests** (`TheOldPlansClosedTasksAndBlankFields`): a ticked item is no requirement (fails today: "Export a
CSV report" is quoted); a blank table field says `task (blank)` and is not filled from the next cell (fails today:
the requirement reads "open | ann"); controls: an open item, an open row are taken and a done row is not; a row with
every cell filled keeps its words.

**Size.** Core 0. Package: chatstart +28 in `oldshape.py` (the mark 6, the blank cells 8, the report sentence 14).
`chatstart` holds 5,562 of 5,600: 38 spare, enough, but the next group that touches it needs a raise.

## KI-68: the retry line of a parked card is the page's choice

**Today.** The words offered to the owner when a card is parked come from `choicewords.choices_text`
(`scripts/management/choicewords.py:24`), whose `line` helper ignores its first argument and ends every choice,
`Try again` included, with `(choose it on the page)`; the callers are in `runner.py:484,570,1008` (the park comments).
On a project with a page in practice mode the page has no buttons: `pagewords._press` (`pagewords.py:73`) says "There are
no buttons here: type this yourself" and prints one command, `approve-local --item card/N --version state:<mark>
--value VALUE`. So the card's retry line promises something the page does not have; the only way to retry is the typed
command. (Typing `--value VALUE` as printed is refused loudly by the record store, `approvals.py:99`, which the
existing test `test_w17_owner_commands.py:108` pins on purpose.) Reproduced: the comment for a card parked on a wait,
with `page_issue` set, `mode: practice` and no `approve_url`, reads `- Try again. The card runs again; no attempt was used.
(choose it on the page)`, while the page's sentence for the same item and version is the typed command.

I could not tell from the known-issue row alone which "retry line" was meant; this is the one line that says "retry" and
is wrong in exactly that setup (project with a page, practice mode). If the page's own `VALUE` placeholder was the
point, the design below also covers it, because the card's line carries the finished command.

**Design.**
- `choices_text(n, state, cfg)` already has the card number and its state, so it can name the exact command:
  `decisions.version_of(n, state)` is the version the page uses for the same park (`'state:' + park_mark`).
- A new function `choicewords.how(n, state, cfg, word)` returns the parenthesis: `choose it on the page` when
  `page.approve_url(cfg)` (buttons exist) or when the project has no page (`not cfg.get('page_issue')`: today's words are
  kept, held by `test_w22_choice_words_moved.py`); and, when it has a page and no buttons, the page's own command with
  this line's value: `pagewords.approve_command('card/%d' % n, version, word)` in a backtick pair, "type this in a
  terminal on the computer that runs the factory". `line` calls it with the choice's word (`drop`, `retry`, `restore`,
  `accept`...); `arrangement_text` (`choicewords.py:136`, "Retry (choose it on the page)") uses it too.
- The command is exactly the shape `pagerender.KIT_LINE` boxes (`--value [\w-]+`), so the page's renderer, which is in
  `scripts/reporting` (another track's folder) and reads this text only on the page, is not touched; the card comment is
  plain text on the card, not the page.
- Data: none. Migration: none.

**Search for the same fault.** Queries: `grep -rn "choose it on the page\|on the page)" scripts --include=*.py` (hits:
`choicewords.py:24` and `:136`, the fault; `parser.py:69` is the `choose` command's own help: not a hit) and `grep -rn
"VALUE" scripts --include=*.py` (hit: `pagewords.py:91`, the page's own placeholder, kept on purpose and pinned by two
tests; the retry command printed on the card has its own value). `factory.py:133` refuses `release-card` on a project
with a page and says "Use the buttons on the page, or the command it prints": the same promise of buttons in a project
without them; its words are the core's one sentence in `words.say` and are left (named for a later pass, not hit-judged
as the KI's line).

**Acceptance tests** (`TheRetryLineOfAParkedCard`): with a page and no buttons the retry line is the page's own command,
exactly `approve-local --item card/1 --version state:<mark> --value retry` (fails today: the line ends "(choose it on the
page)"); controls: with buttons the line says to choose it on the page; the page's own sentence for the same card and
version prints the command with `VALUE` and says there are no buttons.

**Size.** Core 0. Package: management +14 (`choicewords.py`). No ceiling raise (2,343 of 2,400). Overlap: none edited;
`page.py:offer` and `pagerender.py` only read what `pagewords` makes.

## KI-69: a blank mode is refused by `doctor`

**Today.** Two places read "anything but `real`" as practice. `setup.mode_lines` (`scripts/onboarding/setup.py:651`,
comment "anything else is practice: there is no third state") prints the practice NOTE and returns 0 for a blank mode, so
`doctor` finds no problem. And `common.owner_barred` (`scripts/sfk/common.py:682`, `(cfg or {}).get('mode') != 'real'`)
relaxes the rule for every mode but `real`, so with a blank mode the owner's own login that lands work is not an agent:
`approvals.who_problem('olive', cfg)` is `''` for `mode: ''` and `'olive is an agent account, never an owner'` for
`mode: 'real'`. `DEFAULTS['mode']` is `''` (`common.py:362`) and the settings guard allows it (`guardkeys.py:47`), so a
hand-edited settings file that drops `mode` lands here; set-up always writes it. Reproduced on both: `mode_lines` for a
blank mode returns 0 with only a NOTE, and `who_problem` is `''`.

**Design.**
- `mode_lines` begins with: `if cfg.get('mode') not in ('practice', 'real'): out('PROBLEM ' + words.problem(...)); return 1`
  with the sentence: what is wrong ("The settings leave `mode` blank"), what it means ("Nothing says whether this is
  practice or real work, so the kit cannot say what protects your approvals"), what to do ("Set `mode` to `practice` or
  `real` in .factory/config.json, then run doctor again"), through `sfk.words.problem` like its neighbours; the exact
  tokens `` `practice` or `real` `` stay in the sentence (the known-issue row and the test say it). A mode that is
  neither word and not blank (a typo) gets the same refusal, with the value quoted.
- `owner_barred`: the relaxation applies only to `mode == 'practice'` (`!= 'real'` becomes `== 'practice'`: one line
  changed, net 0). A blank mode now bars the owner's own landing login like real work (the strict reading: nothing says
  it is practice). This is the "counting the owner's own approval" part.
- Not changed, on purpose: `approvals.strength` (`approvals.py:179`, "there is no third state", pinned by
  `test_attacks_mode.py:93`): it chooses the protection word and a record's `via`, and a blank mode there stays the weakest
  word; `doctor`'s refusal is what makes the blank visible. The ten other `!= 'real'` readers (`sandbox.py:100,122`,
  `setup.py:713`, `account.py:120`, `choose.py:45`, `wizard.py:562` and others) only decide which words to say; each of them
  is reached only after `doctor`'s refusal for a blank mode, and none counts an approval.
- Data: none. Migration: a project whose settings blank the mode now gets one PROBLEM from `doctor` and a stricter owner
  rule; set-up writes the mode every time, so only a hand-edited file is affected. The existing tests that run `doctor`
  or `mode_lines` on settings built from `DEFAULTS` (blank mode) need `mode='practice'` in their settings: the build
  runs the fast set and lists them (the fixtures in `tests/fake.py` already say `practice`).

**Search for the same fault.** Query: `grep -rn "'mode'" scripts --include=*.py` and `grep -rn "!= 'real'" scripts
--include=*.py` (12 hits). Judged: `common.py:682` (counts approvals: the fault, fixed); `setup.py:651,653` (the refusal
point); `approvals.py:179,196` and `setup.py:713` (words and protection word; kept, above); `common.py:1208` (`== 'practice'`
for a stop: right as it is); `sandbox.py:94,100,122`, `inboxrules.py:29`, `hookcanary.py:361`, `accessline.py:26,66`,
`runner.py:1285`, `mergejob.py:1004`, `choose.py:45`, `account.py:120,148`, `wizard.py:501,562,578` (decide sandbox or
wording, never an approval, and each reads `== 'real'` or `!= 'real'` with the same blank-is-weaker result: not hits).

**Acceptance tests** (`ABlankModeInTheSettings`): `doctor` refuses a blank mode with exactly one PROBLEM that names
`mode` and `` `practice` or `real` `` and returns 1 (fails today: 0 and a NOTE); a blank mode does not count the owner's
own login as the owner's (fails today: `who_problem` is `''`); controls: practice is no problem and the owner's login
counts; real work bars the login; a blank mode still gives the `practice` protection word.

**Size.** Core 0 net (one changed line in `sfk/common.py`). Package: onboarding +8 (`setup.py`; with KI-50 3,706 + 18 =
3,724 of 3,800). No ceiling raise.

