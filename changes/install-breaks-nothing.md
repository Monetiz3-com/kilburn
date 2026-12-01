### Added
- `project_checks`: the project's own check commands. `install` and set-up run them after writing and undo everything
  they wrote if one that passed before now fails, saying which. Set-up asks for them on an existing project.
- `rules_decision`: a file on main that records the owner's decision to open the project's own rules to the kit. On an
  existing project without it, install and set-up write only their own new files: an existing instruction file and the
  README are never touched (byte for byte), and the skills go to the user-level folder.
- `doctor` lists what an older kit left behind: commands an instruction file names that the kit no longer has, and
  skills in the folder from an older set.
- The stamp on an installed skill names the project and the kit version. The user-level folder is shared by every
  project on the computer, so `install` refuses to replace another project's newer set unless `--take-over` is given.
- A repository with no factory settings yet that already has an instruction file is treated as an existing project:
  `install` writes nothing into that file, puts the skills in the user-level folder and says so. Once set-up has
  written the settings, they decide.
