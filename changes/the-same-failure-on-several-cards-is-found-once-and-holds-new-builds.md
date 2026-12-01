# The same failure on several cards is found once and holds new builds

When one failing line comes up on three cards within six hours, the runner treats it as one cause: no new build starts
until it stops coming, running ones go on, and one repair card is opened for it (once). The owner reads, in plain words,
which cards, and that the wait ends by itself. A failure a flaky tool makes on its own never counts. The count and the
hold are decided in the core; the sentences live in the new `scripts/circling/` package.
