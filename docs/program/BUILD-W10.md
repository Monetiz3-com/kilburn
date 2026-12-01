# Build wave 10: ready to publish, and the go-ahead

This is a plan, as of 26 November 2026, for wave 10 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The owner will publish the kit as open source once it is finished, and will not use it on a real project before then.
This wave is what "finished" means. The same rules as [wave 2](BUILD-W2.md).

## R1. A stranger can read it, install it and trust it

- **Why:** the first reader of a public repository knows nothing about how it was built.
- **What:** the README says in its first screen what the kit is, who it is for, what it needs (two model tools on
  subscriptions, two agent accounts, no hosted runs), what is proven and what is not, and how to start; the licence,
  the security policy, the contribution rules and the code of conduct are current and agree with the code (the size
  rule in the contribution rules states the real number and the plan for it, not a number the code left behind long
  ago); every command a document shows exists and parses; the example project runs from a clean checkout with the
  commands the README gives. Nothing in the tree names a person, a company, a private project, an account, a computer
  or an address: a test scans the whole tree with the kit's own scanner and a list of forbidden kinds.
- **Where:** `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/`, `examples/`, one test.
- **Done when:** the test that runs every command shown in the documents passes; the example runs from a clean copy;
  the tree scan is clean; the README's "what is not proven" matches the ledger.
- **Not building:** a website, a package on a registry.

## R2. How to publish without publishing the past

- **Why:** a repository's history carries what its tree no longer does: authors' names and addresses, private project
  names in old messages and old versions of files.
- **What:** `docs/PUBLISHING.md`, written for the owner in plain steps: publish from a clean snapshot of the finished
  tree as a new history, not by switching the working repository to public; what a snapshot keeps (every file, the
  licence, the change log) and what it leaves behind (old commits, their authors and messages, old pull requests and
  their comments); how to check the snapshot before it goes out (the tree scan of R1, and a look at the one commit's
  author); and what to switch on afterwards (on a public repository the hosted checks cost nothing, so the kit's own
  checks can run again there). `factory publish-check` runs the checks and prints what it found; it changes nothing.
- **Where:** `docs/PUBLISHING.md`, a small command in `scripts/factory.py`.
- **Done when:** `publish-check` on a tree with a planted name reports it and exits non-zero; on the finished tree it
  is clean; the document's steps were followed once into a scratch folder and produced a repository with one commit.
- **Not building:** publishing. The owner does that.

## R3. The go-ahead

- **Why:** "all tests pass" has been said before about work that then failed in use. The go-ahead is a procedure, not
  a feeling.
- **What:** on one frozen commit, with every task in the ledger at PASS: (1) the full suite, the lint and the
  change-note check, run by the coordinator; (2) the whole walk of T32 and `factory demo`; (3) both walk-throughs
  repeated from scratch by fresh auditors who have not seen the earlier reports, one on a new project and one on a
  copy of a half-built project with the network blocked, each classifying every case again; (4) a whole-tree review by
  a fresh reviewer for duplicate names, dead code and anything the agreed process does not reach. A gap or a blocker
  goes back as a task and the round is run again on the new commit. The go-ahead is given when two rounds in a row
  find nothing that is not either fixed or on the list of what only a real run can show. That list, with what the
  first real run must check for each item, is the last section of the README.
- **Where:** `docs/program/BUILD-LEDGER.md` records each round: the commit, who ran what, the counts, what went back.
- **Done when:** the ledger shows two clean rounds in a row on named commits, and the README's last section lists what
  remains for a real run.
- **Not building:** the real run itself: one trivial task on a practice repository on the owner's own computer, which
  comes after the go-ahead and before any real project.
