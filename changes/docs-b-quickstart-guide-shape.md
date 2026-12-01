### Changed
- `docs/QUICKSTART.md`: written in the guide shape of the document standard: one sentence of what the page gets you, "Before you start",
  one numbered step at a time each with its command and what you should see, "If something goes wrong" (the troubleshooting
  that sat inside the steps, in one place), "Next". Nothing a reviewer passed was dropped: set-up's words, the clone line
  with its placeholder and the order merge, protect, install are held by the same tests. `tests/test_documents.py` reads
  the new headings.
