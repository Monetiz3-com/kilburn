The proof that the project's tests can fail now breaks one file at a time (at most ten, `proof_sample_files`, spread
evenly over the sorted files) and says "The tests noticed a fault in N of M files", with the sample stated when it is
one. A suite that notices a fault in fewer than a quarter of them (`proof_notice_percent`) fails the proof with a
sentence that says what to add or how to accept it. On an existing project the proof runs on a clean copy of the default
branch as it is saved, so an untracked helper file does not make it pass, and it warns about unsaved work. The proof
hands back the seconds its clean run took, and `projectasks/proofnotice.py` turns them into the question "your tests took
N minutes, allow up to M?".
