### Fixed
- The checks pass on GitHub's hosted runners. A first-day walk now hides the cloud tools in every folder of its path,
  not only /usr/local/bin (GitHub's Ubuntu images keep gcloud, gsutil, az and kubectl in /usr/bin). The release
  rehearsal makes the history it needs in its own copy, instead of needing the kit's own history, which a published
  copy does not have. The test of the agents line states the machine instead of measuring it, so a busy disk no longer
  changes the reason it reads. The fast jobs have 60 minutes, and the full job runs every test on all the runner's
  cores within 180.
