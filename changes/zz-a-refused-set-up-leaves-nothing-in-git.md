A refused set-up no longer leaves anything in `.git`: the kit's record of what it wrote (`kit-made.json`) and the
pointer to the origin's default branch are now rows of the run's own list, taken back when the run is refused or stops
(and kept, as before, when it ends well). A refused set-up after a good one leaves the good one's record as it was, and
a run that stops for any cause takes back the two marker lines it added to a project's own master document.
