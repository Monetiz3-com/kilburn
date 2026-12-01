A server that does not start in the runner's own gate is "not run", not a failure

When the test servers did not start in the runner's own gate, the gate posted a failure whose words said no change was
blamed, and the runner read a failing gate as the builder's attempt. It now posts a pending "not run" with the server's
last lines, once, and the card waits without an attempt, as the checks machine already did.
