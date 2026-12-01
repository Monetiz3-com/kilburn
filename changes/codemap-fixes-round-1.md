### Changed
- The code reader's fixes after its first review: a file name with a new line, a tab, a backslash or bytes that are not
  text no longer breaks `map show`, `map reach` or the plan check (names are written escaped, and two names that differ in
  such bytes stay two); a task path written to make a matcher backtrack is answered at once; a kept map made by another
  reader or Python minor version is made again; a project that commits its own map cache is refused; a `ctags` found inside
  the project is never run; and the "cannot tell" threshold for a language with few imports resolved now has a test.
