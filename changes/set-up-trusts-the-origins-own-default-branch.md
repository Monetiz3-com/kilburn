### Fixed
- Set-up on a fresh clone trusts a settings file only when the origin's own default branch holds the same file; the branch's name comes from the origin, never from the file being judged, so a forged file pushed on another branch is not trusted.
- "This file is read by" is found with one search over every tracked file, and the checks that read instruction files are found in tests, package scripts, workflows and build files, with the newer instruction file names; a git hook without its execute bit is not counted.
