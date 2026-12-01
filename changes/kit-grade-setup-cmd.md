### Added
- `grade_setup_cmd`, a rule read from main, runs first in every grading worktree (for example `npm ci`). A grading
  worktree is a fresh checkout with no installed dependencies. Before this, a Node project's new acceptance test
  could not even load its test framework, and that read as "fails before the code exists", so the gate passed the
  spec; every later build would then fail its accept. A failed setup now fails the grade. Found by the first
  end-to-end run on a real project.
