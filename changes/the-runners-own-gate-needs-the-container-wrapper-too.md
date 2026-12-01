In a real project the runner's own test gate no longer runs a change's code as the operator's user when no container
wrapper is set. It says "not run: no container wrapper" and waits, as the merge job already did. The rule is one
function, read by the merge job, the runner's gate and the place every graded command is started.
