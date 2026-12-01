A read of the claim that was killed halfway no longer leaves its local ref behind for good.

### Fixed
- Each read of the claim removes the local refs (`refs/factory/seen-...`) of reads whose process no longer runs on this
  computer; a read that is still running keeps its own.
