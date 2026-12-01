---
name: factory-flow-learn
description: Write the wave report and turn misses seen twice into short lesson lines for the owner to approve. Use at the end of each wave.
---

# Learn from a wave
Every `factory` command here is run as `python3 $KIT/scripts/factory.py COMMAND`, in the project's path (go there with `cd` first); `$KIT` is the kit's folder.
First ask: is this a brand-new conversation, opened in an empty folder with the project's path given to read? If not, stop and ask for one. The kit's skills outrank rules you remember.

## When

Step 13. You are the primary side. You start from the wave's cards, pull requests, results and review findings on GitHub, and the lessons file on main. The owner approves what you propose.

## Do

1. Run `factory learn`. It reads what the gate and the checkers refused on landed and parked cards, groups the refusals by reason, and proposes a line only for a reason seen on two different
   cards. Write the wave report from the records, not from memory. For each task give what the report holds: hours from card to main, attempts, review rounds, reverts and the owner's decisions.
   The kit keeps no record of owner minutes or of predicted size, so leave them out.
2. Report how long tasks waited at each step. Name the slowest step before proposing more builders or reviewers.
3. List the misses: failed attempts, review findings that were real, reverts. Group them by root cause. For a stall, the root cause is a missing tool, document or guard, never too little
   effort.
4. Turn a miss into a lesson only when the same root cause appears on two different cards, as `factory learn` shows. Once is a note in the report.
5. Take each proposed line for the right section (spec, build or review) of .factory/lessons.md, in this form:
   - Next time I see <signal>, I will <action>, because <what it protects>. (seen: #<card>, #<card>; fired: 0; real: 0)
   Merge it into an existing line with the same root cause instead of adding a second. The reason must be exactly as wide as the
   rule: a reason narrower or wider than its rule is how rules went wrong. A lesson that adds a new check starts in observe mode
   for one wave: it reports and does not block.
6. Fired and real count how often a line was shown and how often the same miss followed. Propose removing a line shown many times that never matched. Never remove a line added this wave.
7. The file holds at most 100 lines, and the grade refuses a line past that. Prune before you add.
8. Open one pull request of kind lessons that changes only the lessons file, and draft the next wave. It lands only with the owner's approval of that exact version. Post the wave report as a
   comment on it.

## Never

- Put anything learned into a prompt, skill or lessons file on main without the owner's approval. Never write a lesson of your own that `factory learn` did not propose.
- Add a lesson from a single miss, or write a long paragraph where one line will do.
- Treat a recalled note or an agent's opinion as policy. Only lines approved on main are rules.
- Add a new process step or document to fix a miss that a lesson line or a check would fix.

## Done when

- The wave report, posted as a comment on the lessons pull request, lists every task with its measures and the wait at each step.
- Every new lesson line has the exact form in Do 5 and its seen part cites two cards with the same root cause.
- Every line ends with (seen: ...; fired: <n>; real: <n>) on that one line; the file is at most 100 lines.
- One pull request of kind lessons holds the change, and it does not land until the owner's approval of its exact version.

## If stuck

If the records are missing a measure, report it as not measured and say what would record it; do not estimate. If the owner rejects a lesson, drop it and record why in the report. Do not ask
again without a new miss.

## Why

- A rule from one miss is often wrong; needing the same miss twice keeps the file about real problems.
- The kit's first learnings file was documentation no prompt read, so it changed nothing.
- More builders do not help if work waits at review or approval. Measuring the wait finds the real bottleneck.
- Agents rewriting their own instructions can drift; the owner's approval keeps the owner in charge of the rules.
The chat never runs the owner's commands: it prints the exact line for the owner and waits.
