The full set runs the grade against the real Maven, Gradle, jest and vitest (offline, with the packages this machine
already holds; each case skips with its reason when a tool or its packages are missing). An honest build lands, each
way of faking a pass a build can plant is refused with the line check on and again with it switched off, and the one
fake that does land (a JUnit extension found by itself, outside the acceptance folder) and the one honest build that is
refused (the shipped vitest command, whose report carries colour codes in the grade's clean environment) are counted as
expected failures that flip when they are closed.
