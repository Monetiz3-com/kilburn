### Fixed
- A typed "no" about a deploy no longer stands over files nobody listed or searched: when the list of files or the search
  fails (a damaged, shallow or blob-less clone read offline), the answer is not believed and the sentence says so ("I
  could not read the project's files this time, so I do not know whether your answer still holds: run doctor"); such a
  read is a version of its own, so an answer typed over a clean read is void too; and a "no" is not recorded while the read
  fails. A failed read is not kept by the scan's one-pass memory.
- The scan no longer adds its own notes to what it remembered of the origin's branch.
