### Changed
- `docs/FAQ.md`: the answers on practice and real mode, on Docker and on cost give real mode's two ways, as the
  README's table has them: agents in a container (the default, which refuses to start an agent outside it), or, by the
  owner's recorded choice (`factory choose where this-computer`), on this computer with the reach of the owner's
  account; Docker or Podman is needed only for the first, and Kilburn does not set containers up yet.
- `docs/HOW-IT-WORKS.md` (the glossary's practice and real mode row, and the dispatch step), `docs/COMPARISON.md` (cost)
  and `THREAT_MODEL.md` (three sentences that said "real mode's container"): each now says what the code does, with
  agents in a container or on this computer by the owner's choice read from main.
