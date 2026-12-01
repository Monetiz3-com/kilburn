# Build wave 5: the owner's page and approvals

This is a plan, as of 25 November 2026, for wave 5 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Steps 4 and 11 of the [Master PRD](PRD.md), and its section on the health dashboard. The same rules as [wave
2](BUILD-W2.md): test first, standard library only, every subprocess through `common.run`, fail closed, settings that
judge a change read from main, one change note, all three checks clean before the commit. A task may be adjusted when
the wave before it lands; the coordinator edits this file, not the builder.

The design in one paragraph: the machine writes the page from facts it computed. The owner signs in and presses a
button. A small function, which holds no GitHub key, checks that the item and its exact version are on the page as
waiting, and writes one record to a store that only it can write. On its next pass the machine reads the records,
checks each one, and acts. Only such a record counts as the owner's decision.

## T16. The page as a file

- **Why:** the owner reads one page; everything on it must be something the machine computed.
- **What:** `factory page --out DIR` writes `page.json` and one `index.html` that needs nothing from the network. In
  this order: waiting for you (plans, specs of risky tasks, cards cleared for landing, choices on parked cards,
  releases, lessons), each with its exact version and one plain sentence on what approving does; in progress; waiting,
  each with its reason; landed; the last release. Buttons post to the address in config; with no address set the page
  says where to approve instead. Text that came from an issue or a pull request is shown as text, never as markup. The
  same facts give the same bytes.
- **Where:** `scripts/sfk/page.py` (from T4), one template file.
- **Done when:** a card title containing markup is shown escaped; two runs on the same facts are byte-identical; an
  item appears under "waiting for you" only with an exact version; the page opens with no network.
- **Not building:** the sign-in or the function.

## T17. Approval records: one format, one store, one reader

- **Why:** every decision the owner makes must be the same kind of thing, checked in one place.
- **What:** a record is one small JSON file: the item, its exact version, the value (approve, hold, drop, simpler,
  more, promote), who, when, and through what. The store is a directory of write-once files named by the hash of their
  content. The reader refuses a record that is malformed, names someone not in `owners` on main, names a version other
  than the item's current one, offers a value that item does not take, or was already applied. A setting on main,
  `approval_source`: `records` or `review`; with `records` the lander (T8) takes the owner's approval only from this
  reader. A command from config on main may copy new records in from a remote store.
- **Where:** a new `scripts/sfk/approvals.py`; `flow.py` and `mergejob.py` where T8 reads the owner's approval.
- **Done when:** each refusal has a test; a record for an older version does not land the newer one; the same record
  applied twice acts once; with `approval_source: records` an approving GitHub review by an owner login does not
  count.
- **Not building:** the function, or the remote store.
- **Built in two parts:** the module with its refusals first; the wiring of `approval_source` into the lander
  after T8.

## T18. The approval function

- **Why:** the button needs something to call that cannot be used to approve anything the machine did not mark ready.
- **What:** one file, standard library only, with one entry `handle(event, store, page)`: it takes the identity the
  sign-in gateway has already verified (and refuses a request without one), the item, the version and the value; it
  accepts only an identity on its allowed list, only an item that the current `page.json` lists as waiting with that
  exact version, and only a value that item offers; it writes one record (T17) and answers in one plain sentence. It
  holds no GitHub credential and cannot read the repository. The cloud binding is a thin wrapper kept apart from the
  logic.
- **Where:** `cloud/approve_handler.py`, tests with an in-memory store.
- **Done when:** a request with no verified identity, an identity not on the list, a version that is not the one on
  the page, an item that is not waiting, and a value the item does not offer are each refused with a test; pressing
  twice writes one record; the handler imports nothing outside the standard library.
- **Not building:** the sign-in itself, or deploying it (wave 6 template).

## T19. The machine acts on the owner's decisions

- **Why:** a record does nothing until the machine applies it, once, and says what it did.
- **What:** each pass of `factory machine` copies in new records and applies each valid one: approve marks the owner's
  approval for that version (and shows it on the change as a status, for people reading GitHub); hold keeps a card
  from landing; drop, simpler and more are the choices of T3; promote is the release of wave 6. Several plain cards
  may be approved by records written together. A refused record is listed on the page with its reason; it is never
  dropped silently.
- **Where:** `scripts/sfk/mergejob.py` (the pass), `approvals.py`, `page.py`.
- **Done when:** an approve record lands a cleared card on the next pass and not before; a held card does not land; a
  record for a card that changed since is shown as refused on the page; applying is idempotent across two passes and a
  crash between them.
- **Not building:** release.

## T20. The daily summary

- **Why:** the owner agreed to one short message a day.
- **What:** `factory summary` writes at most twenty plain lines: what landed since the last one, how many items wait
  for the owner with the page address, what is stuck and why. Titles only, cleaned as the page cleans them. The
  machine sends it once a day through a command from config that reads the text on its input, and only when something
  changed or something waits.
- **Where:** a new `scripts/sfk/summary.py`; the machine pass.
- **Done when:** two runs on the same day send once; a day with nothing new and nothing waiting sends nothing; a title
  containing a secret-like string is withheld; the text has no local path, login or address.
- **Not building:** any particular mail service.
