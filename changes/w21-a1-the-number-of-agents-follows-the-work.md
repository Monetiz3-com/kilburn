### Changed
- The number of agents follows the work. `parallel` stays the most agents at once; `agents_least` (default 1) is the
  fewest. The runner starts as many agents as there are cards waiting, but never more than the computer can hold:
  memory is what is free now (what is available to a new program, not what is installed), and a memory that cannot be
  read gives the least. No new build starts while `build_pause_reviews` (default 3) cards wait for a review.
  `review_reserve` (default 1) slots are kept for reviewers while a review waits. A model family that hit its usage
  limit in the last hour runs `agents_least` agents at a time until one of its runs works; each family is counted on
  its own. All of it is read from the cards on GitHub. The page and `factory status` say in plain words how many
  agents can run, of how many are allowed, and the one reason that holds the number lowest.
