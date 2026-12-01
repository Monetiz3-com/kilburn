### Fixed
- `tests/test_w13_page.py`: the tests of what is read back after a release keep their own clock. Since the read-back
  learned to ask again for `release_readback_minutes` before it calls a deploy failed, one of them waited ten real
  minutes, and every push that ran that file timed out. No product code changes.
