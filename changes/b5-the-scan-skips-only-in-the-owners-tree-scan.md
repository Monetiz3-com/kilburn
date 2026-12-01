# Only the owner's whole-tree scan leaves files out; the scan's state holds no value

The binary, copied and generated skips apply only to `factory scan <folder>`, the scan the owner starts. A scan that guards
something going out (the plan check before a push, the publish check, the gate) reads every file named to it, a file
with a NUL byte at the top included. A stopped scan's file `.factory/scan-state.json` is ignored by the plan check, holds
only each hit's kind and length (never a value), and `--resume` goes on after the last file by name, so a file added
or removed between the runs does not shift it. The comments read for the lessons step ask only for the comments changed
since the oldest task pull request.
