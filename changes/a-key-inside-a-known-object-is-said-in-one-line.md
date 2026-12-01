### Added
- The look and doctor say, in one line each (five and a count), a key that an object with a fixed set of keys holds
  (`sandbox`, `agent_budget`, `accounts`, `tokens`) and this version does not know: "KEY inside sandbox is not a setting
  the kit knows; it is kept as it is and does nothing". Nothing is refused or dropped; the name is said as every
  setting's name is (cut, escaped, none that looks like a secret).

### Fixed
- The answers file's `project` is read after trimming and folding case (`New`, ` new `), and any other value (a list,
  `newish`, empty) is refused in one sentence naming `new` and `existing`.
- A folder that holds only a link, even one that leads nowhere, is not new: any entry besides git's own folder counts.
- A settings name with an unbroken run of 20 letters or digits is not said (no part of it is a word); ordinary long
  names with separators are.
