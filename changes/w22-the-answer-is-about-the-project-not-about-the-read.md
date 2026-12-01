### Fixed
- An old fetch no longer voids the owner's typed "no": how the read went (the age of the last fetch, a failed fetch, an
  unknown branch) is said as "not read: ..." and makes an answer that nobody typed "not sure", but it is no part of the
  version of the typed answer, which changes only when a file or a setting's value does. The stale fetch is its own
  sentence: "the origin was last fetched on <date>: run doctor to look again".
- A UTF-8 byte-order mark is dropped before a file is read; only UTF-16 and UTF-32 marks and NULs are "not plain text".
- The threat model names the four careful places and says that a quiet read can make a "no" that nobody typed look
  believed; the list of what only a real run shows has the scan's own item.
