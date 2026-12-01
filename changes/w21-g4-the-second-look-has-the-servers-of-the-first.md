A second look at a failed grade has the test servers the first look had

A grade that failed is run once more before it counts, to tell a failure from an unstable test. That second run was made
without the project's test servers, so a suite that needs one failed again with "connection refused" and a flaky first
failure could never be called unstable. Both looks now run through one function that starts the servers around the
grade, so the second can no longer differ from the first.
