### Fixed
- `factory fresh --look` and `factory fresh --yes` get past the settings check on a project whose tracked settings hold
  keys this version no longer has (an older install). The look says them in "What I found" (five names and a count). The
  yes leaves them out of the new settings, keeps the old file beside as `.factory/config.json.older-DATE` in the same
  settings pull request, and says which were left out. Every other command stays refused, and for such a project (the
  look would call it an older install) says it was set up with an older version and that `factory fresh --look` is the
  way in; `doctor` says the same sentence and goes on.
- `must_stay` in the answers file is read yes, no or not sure (and true or false) as the other answers are; "no" is no
  longer read as yes, and a word it does not know is refused.
- With no settings on the project, the look's last line says to run set-up first, and `fresh --yes` says so at once
  instead of after reading the whole project.
