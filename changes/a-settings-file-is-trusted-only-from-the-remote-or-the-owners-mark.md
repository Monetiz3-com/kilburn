### Fixed
- A settings file counts as the kit's own only when the tip of the origin's default branch (the name and the tip asked of the remote, not read from a local ref) holds the identical file, or the owner's keyed mark in the approvals store stands on its digest; the copy of the digest kept on the computer is only a hint, and a local ref that was repointed is not believed.
