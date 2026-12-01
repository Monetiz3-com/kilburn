The real-runner file also runs the tree's guards against the real Maven, Gradle, jest and vitest: a build whose product
moves the work tree's commit, writes a git setting or leaves a link out of the folder while the runner runs the test is
refused in the guard's words, and an honest build still lands. A FIFO left in the tree is not refused under Maven and
Gradle (counted as an expected failure that flips when a guard lands).
