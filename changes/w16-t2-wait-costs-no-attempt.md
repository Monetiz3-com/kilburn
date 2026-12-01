# A usage-limit wait on a retry costs no attempt, and now a test says so

When checks fail and the builder is sent back, the retry is already counted; if that retry is then cut short by a usage
limit, the runner puts the count back. No test failed when that step was removed. The new test runs a builder whose
checks fail, then a retry that prints a usage-limit message, and asserts the card's failed-attempt count is where it was
and the wait is named. Removing the reset (`for k in counted: state[k] = ...` in the wait branch) fails it. Test only.
