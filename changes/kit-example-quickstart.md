### Added
- `docs/WHY_IT_WORKS.md`: each practice the kit encodes, with its public source (Anthropic, OpenAI, DORA, GitHub, Uber, Cognition, Cursor), links checked live; the first project's "before" numbers, with "after" left to measure.
- README: "Runs on free GitHub", which plans and repositories the kit works on, with no Enterprise merge queue, Mergify or Graphite needed.
- An example project, `examples/hello`, with a scripted stand-in agent and a ten-minute solo quick start
  (`docs/QUICKSTART.md`) (FK-505). `tests/test_example.py` takes it from issue to landed with real agent processes,
  a local remote and a `gh` stand-in (FK-503).

### Changed
- **The v0.2 kit is removed** (FK-501). `extras/` is gone; its learnings, failure register and cycle are kept in
  `docs/history`. The `legacy` CI job now checks that nothing uses the removed code.
