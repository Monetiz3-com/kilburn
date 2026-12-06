### Fixed
- The owner's choice for a goal whose replans are used up (one more try, or drop) is written by the machine's account and
  was read only under the runner's, so with a pool of accounts it was ignored. It is now read from the kit's own accounts
  (never an agent's), a drop stays whatever happens to the goal's cards afterwards, and a goal is looked up by its task id
  when a task has moved to another wave.
