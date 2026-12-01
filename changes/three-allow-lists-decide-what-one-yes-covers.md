### Changed
- What one yes covers in a project's own tracked tool settings is decided by three allow-lists, and whatever is on none
  of them keeps the typed words (one stop, one sentence, and the count of the others). A hook: a plain test, lint or
  format command of a known tool with options from a closed short list for that tool and no other word (no path, no
  `..`, no positional word, no other option, no `=` value that is not a plain name). An environment entry: a harmless
  name (CI, NO_COLOR, LANG, LC_*, TZ, NODE_ENV and a few more) with a plain value. An allow rule: only a narrow one (an
  allow-listed check, a read-only git verb, `git add`, `git commit`, `ls`, a read of a path inside the project). The
  question says that a package manager's `test` or `run NAME` runs whatever script the project keeps under that name.
  The other tool's permissive modes (full access sandbox, approval never, an inherited environment, a hooks table) are
  the strict stop, and a multi-line `notify` array is shown whole or as not shown, never as its first bracket.
