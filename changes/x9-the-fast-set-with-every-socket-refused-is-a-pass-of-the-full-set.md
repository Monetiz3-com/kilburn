The full set has one more pass: the fast set with every socket refused, as in a reviewer's sandbox that forbids them
(`python3 tests/fast.py --no-sockets`, a folder with a `sitecustomize.py` on the path of every test process); it must end
with no failure, and a test that needs a socket and does not say so is found there. The finder of unmarked tests now also
reads set-ups, module-level tests, helpers that call helpers, and the calls that start an async server or a listener. The
chat-start check no longer needs the network in a test. The stand-ins of the infrastructure modules put back only the
module-table entries they set, so a module first imported while they were on is one object afterwards and the order of
the files no longer decides what a test patches. The set-up attack test holds under pytest as under the kit's runner (it
takes the set-up and tear-down of the file whose class it uses), and CONTRIBUTING names the kit's runner as the
supported one. The Mac list of what to capture on the next run has the lines for the one failure not seen elsewhere.
