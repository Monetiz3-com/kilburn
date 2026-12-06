### Added
- `goal_replans_max` (0 by default: no limit). With a number, once the cards of one goal (a task and the tasks that
  `replaces` it, one after another) have failed more times than the number allows, the queue opens no card for any
  other task of that goal, and the page asks once: allow one more try, or drop the goal for good. A card that is
  running goes on to finish. A replacement's card records its goal (`Goal root:`), so a goal stays one when tasks are taken out of the plan. A card counts as failed when it ran out of attempts, was closed by hand, was closed as done
  with its change not on main, or was dropped; a wait, a plan change that sent a card back, and a card that landed do not
  count. A drop is final: to try the goal again, write a task without `replaces`.
- The queue says, as a note, when a task that does not say `replaces` repeats the title or the files of a task whose
  card failed.
