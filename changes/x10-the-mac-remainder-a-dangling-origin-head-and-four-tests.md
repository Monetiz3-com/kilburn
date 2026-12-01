### Fixed
- The deploy scan took the name of the branch that `refs/remotes/origin/HEAD` names without asking whether that branch is
  there. Newer git (2.48 and later, a current Mac's) makes that ref on a fetch, and a branch removed afterwards leaves it
  pointing at nothing, so the scan read a branch that did not exist and was sure of it. A HEAD that names no branch is no
  answer now: the fallbacks go on, and where none is clear the scan says it is not sure, with its sentence. The scan's check
  that its search found something at all is made only in a git repository.
- Four tests no longer depend on the computer they run on or on the folder they are run from: the test of an agent's sign-in
  copy is given the answer to "may this project reach a cloud" (which the computer answers from a deploy scan of the folder
  and from the cloud tools on its path) instead of asking; the test of the pages opens them by the repository's root path;
  the test of the refusal of two names that differ only by letter case uses the disk's own folding when it has it, and a
  stand-in link only where it has not.
