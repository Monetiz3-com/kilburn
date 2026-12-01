### Fixed
- `docs/COMPARISON.md`: the kit's spec row and the close of "From a requirement to a spec grounded in the code" say
  that the merge job refuses a spec citing, under Changes or Follows, a file or name not in the code map, for the
  languages the map reads, tested only against stand-ins.
- `docs/EXISTING-PROJECTS.md`, `docs/LARGE-PROJECTS.md`: the map turns on for a new project once `main` holds source
  code in a language the map reads; a README, a Dockerfile or shell scripts alone do not count.
