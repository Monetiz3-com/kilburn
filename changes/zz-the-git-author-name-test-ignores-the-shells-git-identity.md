The test of the computer's own git user name no longer reads a git identity exported in the shell that runs the tests;
it builds its own environment, so an upload from a shell with such variables set gives the same result.
