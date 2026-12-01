# No red test in the public copy or on main

Two tests failed on a released tree. The check that no file names an organisation of the maintainers failed in the
public copy, because the public address names the organisation that publishes it; the publisher's own address, as the
release filled it in, is now allowed, and the name anywhere else still fails (a test with a made-up name proves both).
The release rehearsal failed on a release commit, whose release edits are done before its address is filled; it now
sees either as a released tree and skips.
