### Fixed
- A project reached through a link (a Mac keeps `/var` as a link to `/private/var`, so every temporary folder and many
  home folders have two names) is one folder to every check that compares paths. Fixed where two spellings were
  compared as text: the made-by check of a take-over folder (a source spelled through a link no longer makes the
  folder "not the copy this plan describes"), the list of what a set-up wrote (the settings written by an answers run
  were left out of the commands that remove them), the list of what the going-back command removes (it stopped on a
  path outside the project's own spelling), the "outside the project folder" refusal of an old plan file, the
  refusal of a script of the project's checkout from an agent's work area, and the closed folders a glob is matched
  against. Each still refuses what it refused: a link inside the project, a file outside it, a closed folder named by
  either spelling. The note for the old folder names the new home by its real name.
