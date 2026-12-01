A practice project (no container wrapper set) now runs staging and production after a landing, as a real one does. Before,
the release step was skipped for want of a wrapper that only real mode needs, with no word on the page. A real project
without the wrapper still stages nothing, and its pass says why.
