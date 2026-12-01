### Changed
- When a grade fails, the machine runs it once more on the same version before anything counts. A pass the second
  time goes on, marked unstable on the page with both results (`factory/unstable`).
- A failure with the same first failing line as the attempt before skips what is left of that rung: the card moves up
  the ladder with that line as the reason. The merge job names the line in its failed grade.
- A spec that reaches its round limit gets one deciding run by the planning side, whose reason is kept on the card,
  before the card is parked.
- Two failures are compared by a short hash of the whole first failing line (`[fl:xxxxxxxx]`, first in the grade's
  description, so GitHub's 140-character cut never takes it). Hosted grading has no second look: the workflow grades.
