# The proof of the hidden checks leaves the core

The planted-fault proof that the hidden checks catch something (the list of faults, the planting, the record of which
wave was proven and the page's notes about a wave that was not) moves from `scripts/sfk/hidden.py` into
`scripts/hiddenproof/`, unchanged. It runs the core's own grade and only reports; what a check is, where it may live
and the refusal of a check whose text is in the repository stay in the core.
