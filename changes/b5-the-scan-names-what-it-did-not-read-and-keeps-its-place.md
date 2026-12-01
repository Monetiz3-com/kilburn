# The scan names the generated folders it did not read, and only a tree scan ends its place to go on from

The last line of `factory scan <folder>` now says how many byte-for-byte copies and how many files in generated folders it
did not read, and which folders those were (for example dist, vendor, build), so the owner knows what was left out. A scan
that guards a push or a publish (not the owner's whole-tree scan) no longer removes the place a stopped tree scan keeps
in `.factory/scan-state.json`.
