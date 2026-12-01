### Added
- A plan waiting for the owner's approval shows one screen on the page (the issue body, `page.json` and `index.html`),
  computed from the plan pull request's own files at its exact head: what you get (the requirements not retired), what
  you do not get (the later list and its reasons), the monthly cost, what was assumed for you (the requirement file's
  `Assumption:` lines) and what is needed from you and by when. A section the plan does not fill says so ("not stated
  in the plan") and a long one is cut with a count. The PRD template has two new sections, `Monthly cost` and `Needed
  from you`.
- A plan or lessons pull request waiting for the owner is offered on the page under `plan/<pull request number>` (or
  `lessons/<n>`) with the pull request's exact head as the version, the one name the merge job reads: approve and hold for a
  clean plan; hold, and accept for a plan only, while the checker's questions are open and the owner's records are in use
  (under `review` the merge job cannot honour accept, so it is not offered, nor in the park comment nor by `release-card`).
  The one-screen summary is on that item.
