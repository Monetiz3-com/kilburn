A fast run left about three thousand temporary folders, and a computer's disk filled. Every test process now removes
what it made when it ends (its home, the stand-in `gh` and every project fixture), `tests/fast.py` points the run at a
folder of its own and fails if anything is left in it (it says how many), and a test runs a small part of the set in a
child process and checks the same. The product leaked one folder per set-up (the one it makes to work out its own
files); it is removed now, with a test.
