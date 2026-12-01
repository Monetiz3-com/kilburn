# A red main can be repaired by the factory's own urgent path (S-F8)

While main was red, every change was "not run: main red", including the fix for it. The one change for the card the
machine itself opened for the red main (its account wrote it, its text says `Fixes: main`) is now graded and landed
while main is red (`repairs_main`; its grade composes main with the change, so it passes only when the change makes
main pass). Every other change stays "not run: main red", and a card a person opened with the same words gets no
such way through. Tests: `tests/test_attacks_sf8.py`, through the machine pass.
