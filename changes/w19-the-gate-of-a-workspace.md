# The gate of a large workspace, and a plan by area

- Adoption runs the project's set-up command (`grade_setup_cmd`, the one the merge job honours) in the clean checkout
  before it runs the gate, so a healthy workspace is not called failing for want of its installed packages.
- The proof that the tests catch a fault works on one copy of the project and plants the fault in one area (a package
  of a workspace) at a time, up to three, linking installed packages in every package folder into the copy, not only
  the top one. A package with a runner of its own gets only its own tests run. Before, it planted in every source file
  of two full copies.
- Set-up recognises a workspace's own runner (pnpm, npm workspaces, cargo) when the top folder has no test script.
- A wave file may name its `area`; the plan check refuses an area that leaves the project and a task whose paths are
  outside it. The planning skills plan an adopted project by ONE area, chosen with the owner from the top page of the
  code map.
