### Fixed
- The way past the settings check for `fresh --look` and `fresh --yes` opens only for keys an older version wrote: a name
  close to a setting this version has (a misspelling) stays refused with its "did you mean", and so does a file that
  carries a `kit_setup` stamp that does not match (set-up wrote it and a hand changed it). The decision is one core
  function (`older_keys`).
- The names of such keys are cleaned, cut at 40 characters and, when one looks like a secret, not said, in the look,
  the yes and the refusal. The look's Next line says first when the yes would refuse the settings as they are. The
  dated copy of the old file takes a free name (`-2`, `-3`) and says it. `doctor` says the older-install sentence once,
  naming the keys. A settings file with a byte-order mark is read. `must_stay: not sure` is printed as treated as yes.
