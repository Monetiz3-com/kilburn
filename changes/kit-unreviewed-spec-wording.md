### Fixed

- A spec PR that `spec_review` let through with no review (`risk` on an unrisky card, or `never`) no longer reads
  "approved on <head>" in the runner's note and status. It now says "no review needed (spec_review: <value>) on
  <head>", so nobody takes an unreviewed spec for an approved one. Reviewed PRs still say "approved on <head>".
  Projects that want every spec reviewed set `spec_review: always`.
