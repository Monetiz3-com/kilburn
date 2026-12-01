Every grade is made in one place, with the project's test servers up

The servers a project's tests need were started by whoever asked for a grade, so some grades ran without them: the
second look at a failed grade, the parent's accept, the runner's own gate and the proof of the hidden checks. Every
grade of a checkout (the first and second look, the runner's gate, the test of main, the full run and the hidden checks'
proof) is now made in one function that starts them, so none can leave them out.
