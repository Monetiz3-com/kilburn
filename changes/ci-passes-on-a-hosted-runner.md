### Fixed
- The checks pass on GitHub's hosted runners. A first-day walk now hides the cloud tools in every folder of its path,
  not only /usr/local/bin (GitHub's Ubuntu images keep gcloud, gsutil, az and kubectl in /usr/bin). The release
  rehearsal makes the history it needs in its own copy, instead of needing the kit's own history, which a published
  copy does not have. The test of the agents line states the machine instead of measuring it, so a busy disk no longer
  changes the reason it reads. A test process drops the variables a build server sets (CI, GITHUB_ACTIONS and the
  rest of the kit's own list), which made the kit refuse inside the tests. The container test, run for the first time
  on a machine with Docker, now expects the kit's scripts where the box mounts them read only, and checks that the box
  cannot write there. The tests state the machine's free memory instead of reading it (a busy macOS runner had less
  than one agent needs, so no agent started), and the template repositories they copy run no git maintenance in the
  background, whose lock file broke a copy now and then. The fast jobs have 90 minutes (300 on macOS),
  and the full job runs every test on all the runner's cores within 180.
- `factory run` says each line as it happens when its output goes to a pipe (a chat, a log), as `factory machine`
  already did: until now every line of a pass reached the reader only when the command ended.
- The page's count of source files no gate guards no longer walks .git, the kit's own folder or the dependency
  folders before dropping them: on a large project it took most of the time of each pass.
- The test that a huge folder's map is cut fast measures what the huge folder adds over the same pass on a small one,
  not the whole pass: a hosted macOS runner took 20.2 seconds for the pass itself, over the 20-second bound meant for
  the cut alone.
