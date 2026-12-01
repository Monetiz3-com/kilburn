The page's wording of waits, stops and counts moved to the reporting package

What the page says about a model side that waits, test servers that never start and a full run that failed or is
overdue (`pagenotes`), what stops the queue (`queuewords`, with the finding of it left in `queue.stops`), how many agents
run at once and why (`agentwords`) and what a refused press means (`pressedwords`) are now in `scripts/reporting/`. The
words are the same: tests hold them character for character. What decides each (the holds, the queue's order, the
agents' number, the refusal of a press) stays in the core, which is shorter by the lines that only said it.
