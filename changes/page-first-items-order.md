### Changed
- The page's first items come in one order, built in one place (`page.first_items`): a secret found, main failing its own
  tests, production or staging broken or rolled back, nothing checked since a time, changes held; then the items waiting for
  the owner's decision, then everything else. They have their own section at the top of the page, and a later task adds its
  item under its kind there, never in front of the list. One test states the whole order.
- "Nothing has been checked yet" is said only where a card has been opened (a runner is then expected to run), and in its
  place in that order, fourth. `doctor`'s practice-strength problem is said in three parts, and the shared test config says
  `mode: practice`.
