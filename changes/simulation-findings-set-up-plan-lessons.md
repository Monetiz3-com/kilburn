### Added
- Set-up switches on the sorting of work nobody planned (`sort_cards`) for a new project and says so; an adopted
  project that only observes sorts nothing until its cut-over.
- Every problem `plan check` shows, and the queue's refusal to open cards from a plan with a problem, is three plain
  sentences (what happened, what it means, what to do) with the file and line in brackets.
- A lesson line carries its reason: "Next time I see <signal>, I will <action>, because <what it protects>." A line with
  no reason is refused by the lessons grade, and proposed lines carry one.
- A build's pull request must have an `Unproven:` section saying what remains unproven: the builder's prompt and the
  build skill ask for it, the merge job's check refuses a build without it, and the page shows it beside the card.
- A card on the page says who gave its verdict: checked by one AI, checked by two different AIs (different families),
  or not checked.
- `doctor` says a model tool's pre-tool guard is "installed, not yet seen working" until a recorded run shows it
  stopping a call; it never says "supported".
- The README's last section lists the five real-run checks the lessons name (a live request after a release, a rollback
  drill, deleting practice tokens, the monthly cost, GitHub's request limits with several agents), and the owner skill
  gains three practices code cannot hold: no date before one task has landed and been timed, a ruling names what was
  read, a repeated request means the first was lost.

### Tests
- `tests/test_attacks_unplanned.py` (S-D1), `test_attacks_plan_words.py` (S-D2), `test_attacks_lessons.py` (S-D3),
  `test_attacks_guard_seen.py` (S-D4), `test_attacks_unproven.py` (S-D5), `test_attacks_verdict.py` (S-D6); S-D7 and
  S-D8 are held by `test_documents.py` and `test_flow_skills.py`.
