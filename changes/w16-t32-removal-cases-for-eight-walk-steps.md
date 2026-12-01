# Eight more walk steps have a removal case

`tests/test_end_to_end.py` takes away the code of one piece and the walk must stop at the step that needs it. New cases:
the spec is checked and reviewed (the planning side's review of a spec dropped from the risk table), the spec lands on
main (landed ids of specs hidden), the builder builds (the decision to run the builder dropped), the gate passes on the
rebuilt build (a failed gate no longer sends the build back), the machine waits for the owner's record (the owner's
approval of a build dropped, a plan's kept), a second plan adds (only the first wave file read), the owner's record lands
the card (an owner's record no longer counts for a build) and the page shows it done (the page counts nothing as
landed). "The owner answers the question and the fixed plan is pushed" has no product code of its own: the walk plays
the owner with git, and the plan check on the pushed version is the next step, so it has no removal case. Tests only.
