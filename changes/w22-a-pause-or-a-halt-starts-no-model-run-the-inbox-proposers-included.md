# A pause or a halt starts no model run, the inbox proposer's included

The machine's pass started the inbox proposer's model run whatever the owner had said: under a pause of the team or the
owner's halt it still ran, against the words "no agent starts". It now asks `halts.agents_held` first, the question the
runner's own pass asks, and a pause or a halt starts no model run of any kind. What is said is still kept and read, and
a landing already approved still lands under a pause. Held by `tests/test_w22_halt_machine.py`, through the real machine
pass: the run with no pause is there (the control), and under a pause and under the halt it never starts.
