### Fixed
- The owner's `approval_sync` runs once in a machine pass, however many cards need records (a second call in the same
  pass does nothing, unless the first failed), and a file from the cloud store that was rejected is remembered by its
  content in the store folder (a hidden file, never a record) and not judged again until it changes or the public key does: 10,000 files that are not the
  owner's no longer cost seconds on every pass. At most 2,000 new files are judged in one sync; the rest wait and the
  page says so. The page note is one plain sentence while it is true (files not signed by the owner's key, or not whole
  records, and how many wait), with no names or numbers of hashes. A text value of the setting must write `{store}`
  bare (the kit quotes it); a quoted one is refused with a sentence before anything runs.
- The command `factory fresh --look` prints to carry out a plan names every path in one spelling, the real one (it
  had mixed the spelling a link gave with the real one), the old-plan refusal accepts, on purpose and said in a comment,
  a project reached by another name of it and a link inside it that leads back to it, and the removal commands of
  set-up's kept files assert that the project is named by an absolute path.
