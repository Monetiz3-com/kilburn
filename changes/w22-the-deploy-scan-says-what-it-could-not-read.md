### Fixed
- The scan for what can put a project live no longer turns a place it could not read into "no": a failed search, a file
  git cannot give, a file longer than is read, a failed fetch of the origin, an unknown default branch and the file of
  submodules are each said as "not read: ...", and an answer that rests on one is "not sure". The branch is the one the
  origin names as its own, read after a fetch; the settings do not choose it. A project is not taken for the kit by two
  file names: only the folder of the kit that is running, inside the project and not tracked by it, is left out, and
  only the kit's own files in `.factory/`. More signs are found: a Makefile or a package script that runs a script that
  is one, `twine upload`, a restart over `ssh`, a post to a hook address, `kubectl set image` and `rollout`,
  `ansible-playbook`, `docker compose up -d`, `gh release create`, `gh-pages`, a workflow of another repository, a cloud
  token in any style, `permissions: write-all` and any file in a folder named `deploy` or `release`.
- An address is shown without its login in every form (a password that holds `@` or `/`, the scp form, a name and token
  with no scheme); where the form is not understood only the fact that it holds a login is said.
- The call on a folder with a past takes its facts strictly: a fact that is missing or of the wrong type is a question,
  never a guess; a new project that holds a danger is a question; wiring outside the repository is a hazard on its own.
- The plan's critique and check are refused when the tool that wrote the plan or the one that would judge it is not
  known and two families are required; names are made plain (width forms, case, zero-width characters) before they are
  compared; the owner is told plainly when one family judges its own plan.
- The refusal to run on a shared build server reads more markers and says it is a sign read from the environment.
