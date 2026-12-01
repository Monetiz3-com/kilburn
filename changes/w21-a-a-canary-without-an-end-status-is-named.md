# A canary without an end status is a named problem of its profile

A profile's `canary` now has to name `exit`, the status the tool's run ends with when one test fails and one passes:
without it the grade could not tell a run the tool ended by itself from one the product ended or killed, so the profile
check names the missing key instead of leaving the run's end unchecked in silence.
