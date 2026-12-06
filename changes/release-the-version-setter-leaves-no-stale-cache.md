### Fixed
- **The version setter no longer leaves a stale cache behind.** `scripts/releasing/setversion.py` imported the kit's code,
  which cached it, then rewrote the version in that same file. Written in the same second and at the same size, the old
  cache still looked valid, so the next `import sfk` gave the old version and the release's own doc tests failed. The
  setter now writes no cache and removes any cache of a code file it rewrites.
