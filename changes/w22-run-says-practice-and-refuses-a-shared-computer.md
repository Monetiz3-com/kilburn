### Added
- In practice mode `run` says at every start that agents act under the owner's own sign-in and are not protected from
  each other.
- `run` and `machine` refuse to start where the environment marks a shared build server (`CI`, `GITHUB_ACTIONS` and the
  like), with the sentence that the kit is not for shared computers.
