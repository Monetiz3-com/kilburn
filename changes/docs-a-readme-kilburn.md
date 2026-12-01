### Changed
- `README.md` leads with what Kilburn is and does, from `docs/POSITIONING.md`: the name and tagline line, the short
  description and where the name comes from, four short lines (who it is for, what it needs, how to start, what is
  proven and where the status is), why building with frontier models breaks down (the failures this build met, each
  recorded in the build ledger), what Kilburn does about it, what it is built for, the ten faults by name, the demo,
  set-up, how it works with the flow picture, what you need per mode, the documents, how it compares, the roadmap
  (planned, not built), contributing, and "Project status" with every status sentence it held before.
- `tests/test_documents.py` reads the renamed sections where they now are ("Project status", "How it works"); no
  assertion changed. `README.md` joins the list in `tests/test_doc_positioning.py`.
