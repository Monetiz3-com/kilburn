The tests of the mount probe have a second stand-in for the operator's wrapper (tests/probe_wrapper_standin.py), steered
only by files beside it, with ten reports for it (tests/fixtures/probe/): the wide shape recorded from this sandbox's
kernel (scrubbed to what the rules read) and nine constructed ones (the narrow shape, a Mac's, a host mount, privileged,
root, an extra capability, confinement off, a read mount two levels into a system folder, no attr file), each saying on
its first line which it is.
