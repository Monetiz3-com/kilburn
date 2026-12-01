### Fixed
- An empty project with an empty origin is a new project: an origin that was asked and holds no commit, in a folder with none, holds nothing, so
  no place is "not read" and no deploy sign is found; the look asks the origin as set-up and doctor do. An origin that
  cannot be asked is still not read.
- The look's last line names the real first step: `git init` for a folder that is not under git, and, while set-up's
  settings pull request is open and not merged, that the settings wait for their merge (`fresh --yes` says the same, at
  once).
- With a terminal missing, `fresh` says the command asks at a terminal and names `--answers FILE`, not set-up; the
  "asking the remote" line says the folder has no remote when it has no address.
