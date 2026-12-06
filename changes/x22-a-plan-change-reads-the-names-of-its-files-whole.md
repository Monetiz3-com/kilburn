### Fixed
- `factory plan open` read the files you changed from `git status` as text with quotes and escapes, so a name with an
  accented letter or a quote (`café.md`, `q"uote.md`) or a staged rename of such names came back as a name that is not a
  file. The pull request was then made without those files and the run said it had succeeded. The names are now read
  as git writes them for a program (separated by NUL, nothing quoted), a rename gives both paths, and the commit holds
  each file as `git add` would store it. The pull request's commit is made on top of your branch's tip, so any commits of
  yours that are not pushed yet are part of it, as they were before.
