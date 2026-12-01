### Changed
- The owner's forward commands (`approve-local`, `cutover`, `release-card`, `resume`) refuse when standard input is not a
  terminal ("This is the owner's command. Type it yourself in a terminal; a chat's approval is not yours.") and ask the
  owner to type the item's name. `halt` and `pause` still work from anywhere: stopping is always safe.
- `approve-local` refuses an item or version the status page does not show now (also when no page has been written), and
  the record names the whole version.
- A record the owner's command wrote carries a keyed mark (an HMAC over item, version, value, who, time and strength);
  the key is made at set-up, outside the project. A record without a valid mark is refused: "this approval was not
  made by the owner's command", or, with no key yet, "this project has no approval key yet: run set-up again". Only a
  record that stops where it stands needs no mark: a pause of a team, card, role or side, the halt, a hold. The same
  word on a pace, first or other order is marked, so it cannot lift one.
- Without the mark a record can only add a stop; it can never end, shorten or replace one: an unmarked pause is
  accepted only in the plain numbered form the stopping command writes, never with an `until:`, and a resume is always
  marked.
- Every reader of the approval store (the page, the runner, the controls, the release, the decisions, the hand-over and
  the infrastructure card) takes the key and the store from main, as the merge job does, through the one function that
  opens the store. With no settings on main, or settings that cannot be read, there is no store, and the page says
  "approvals are read once the settings are on main".
- One sentence about the limit, in set-up's summary, on the status page in practice mode, in the first-hour guide and in
  the threat model: a chat that can use your computer can type for you and read what you can read, so an approval given
  on this computer is only as safe as that chat; in real mode the approval is the signed click on the page. The threat
  model also says that `choose` and `takeover` are not tied to a terminal, and why.
- Every skill that mentions an approval says the chat never runs the owner's commands; the pages agree that in practice
  mode the owner types one line per approval and in real mode clicks on the page.
- A stop dated more than five minutes ahead of now is no stop, and a marked or signed answer of the owner (a resume, an
  approval) ends an unmarked stop on the same item dated up to five minutes past it, so a stop dated in the future
  cannot jam the owner. The stop commands mark their records too where a key exists. Who may approve (`owners`,
  `approval_accounts`) is read from main with the key and the store, so the page agrees with the merge job.
- A mark is checked wherever it stands, also on a stop: a stop with a wrong mark is refused, and only a mark that checks
  (or a signature that checks) makes a record the owner's, so a junk mark cannot hold a stop past the owner's resume.
