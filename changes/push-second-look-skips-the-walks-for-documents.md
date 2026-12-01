### Changed
- `tests/push.py`: the second look after a second merge leaves the walks out when one side of the merge changed
  documents only. A push of documents on a busy branch lost the race ten times in a row while its second look ran
  the walks again.
