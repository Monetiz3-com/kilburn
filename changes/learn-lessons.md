### Added
- `factory learn [--out FILE]`: reads what the gate and the checkers refused (the comments the runner and the merge
  account posted on the cards' pull requests; an agent's own words are never evidence), groups the refusals by reason
  with numbers, hashes, quoted names and paths taken out, and for a reason seen on two different cards proposes one
  line in the agreed form for `.factory/lessons.md`, read from main. One miss, or the same miss twice on one card,
  proposes nothing. Each existing line gets how often it was shown (cards started after it landed) and how often the
  same miss followed; a line shown `lessons_remove_after` (5) times that never matched is proposed for removal. A
  reason that carries names or paths is never written into a line. `lessons_problems` is the check the grade of a
  lessons change applies: line 101 and a line not in the agreed form are refused. The command writes a proposal and
  never the lessons file itself.
- Limits: the evidence comes from open and merged pull requests, so a parked card whose pull request was closed
  without a merge is not read; the grade of a lessons change (the kit's merge job calling `lessons_problems`, and the
  owner's approval) is wired with the plan kind and is not part of this change. The cap is `lessons_max_lines`.
