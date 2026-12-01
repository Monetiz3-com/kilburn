### Added
- `docs/POSITIONING.md`: the one source of the product's name in the documents (Kilburn), its tagline, the short
  description, where the name comes from, twelve problems the build itself met (each recorded in the build ledger),
  what Kilburn does about each, the projects it is built for, what is planned and not built, and where it stands. The
  repository, the `factory` command, the package names and the copyright line keep their names.
- `tests/test_doc_positioning.py`: each document in its list carries the header line of `docs/POSITIONING.md` as its
  line 3, under its title, word for word; no listed document uses a superlative outside quoted text; the name is never
  split by a line break. A writer adds a page to the list in the change that puts the line under its title.
