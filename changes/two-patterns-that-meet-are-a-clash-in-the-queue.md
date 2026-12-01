### Fixed
- The queue now sees that `src/api*.py` and `src/api.py` (or `src/api_v2.py`) can name the same file, and holds the second card back; a pattern is matched against the other path, and two patterns are judged by their literal starts, so a doubt over-blocks and a miss does not happen.
