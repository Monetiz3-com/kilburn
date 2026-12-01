### Added
- The contract of a task carries a design part: a section `Design` with five lists, **Changes**, **Adds**,
  **Follows**, **Data** and **Tests**, one name per line as `- <path>` or `- <path>::<symbol>`. The merge job's
  task-lint refuses a spec whose design part is badly formed or too long (ten names to a list, four times that to
  the part). The settings `spec_design` (`off`, `check` by default, `require`) and `design_lines` say how it is
  judged; both are read from main. `tasks.design_names` gives the lists to the map's check of the names. The spec
  skill and the spec checker's skill describe the part; `docs/FORMATS.md` and `docs/SETTINGS.md` say it in words.
