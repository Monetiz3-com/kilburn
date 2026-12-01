### Changed
- `docs/FORMATS.md`: a spec's `paths` must lie inside the paths of the plan task it serves (its `wave_task`); a spec or re-cut
  that names a path outside them, and the build of a spec that already landed so, is refused ("the owner approved only the
  plan task's paths: change the plan to widen it"); a card with no plan task is not held to this. The design lists Changes
  and Adds must name only files under the manifest's `paths`; Follows may name any file. The `reach` row says the plan
  check's note names the areas that import the files the task changes. `tests/test_formats_doc.py` holds the refusal, the
  kinds and the design lists to the merge job and runs `wider` on both sides of the line.
