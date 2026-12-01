### Fixed
- An older install's key is a name on a list the kit keeps (`scripts/freshstart/oldkeys.py`, 72 names, built from every
  revision of the settings' defaults in the repository's history, the earlier generation's included, with `train` and
  `poll_minutes`): `common.older_keys` judges by it, letter case ignored. Any other unknown name is a misspelling or the
  project's own and stays refused with its "did you mean", for the look and the yes too. A test holds the list to the
  history, and CONTRIBUTING (rule 6) says a setting removed in a release is added to it in the same change.
- A settings name is said cut at 40 characters, with control characters escaped, and "a setting whose name looks like a
  secret" when the name or what follows any of its separators has the shape of a secret, in every sentence.
- A settings file on main that begins with a byte-order mark is read by the one reader (`GitHub.file_on`).
- An origin that lists nothing cannot be told from one that hides every ref, so the scan says "the origin shows no
  branch: I have read nothing of it"; only the owner's word (`project: new` in an answers file, or set-up's own
  answer), a folder with no commit and no file of the owner's that git does not list, makes it a new project.
