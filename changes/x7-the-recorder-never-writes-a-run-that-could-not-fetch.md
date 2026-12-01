The recorder of the profile fixtures no longer writes a run in which the tool could not fetch what it needs (a resolve
or download failure, a 429 from a package site): the file stays as it was, the case is tried once more after a pause,
and the recorder ends with a non-zero status naming the cases it could not record.
