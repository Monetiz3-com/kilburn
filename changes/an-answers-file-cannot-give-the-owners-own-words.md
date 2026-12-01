### Fixed
- An answers file can no longer give the owner's yes or choice: `write`, `publish`, `mode`, `one_family_ok` and the other typed keys are refused with a sentence each, and the typed key for a merge that goes live is `deploy_goes_live`.
- A yes that contradicts itself ("yes, but no", "yes please do not write it") is asked again, not taken as yes.
- A private name that begins with `#` is kept without it and the owner is told; a name under three characters is refused in words; the list of names is put in the repository's own exclude file before anything else can commit it.
