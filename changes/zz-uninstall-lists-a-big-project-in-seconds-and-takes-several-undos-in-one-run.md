# `fresh uninstall` lists a big project in seconds and takes several undos in one run

- The list no longer compares every folder under `.factory` with every tracked path (quadratic: 600 s and more with tens of thousands of tracked files). A folder is asked in one lookup of a set, and an agent work area is one unit that is not walked. A project of 30,000 tracked files, 12,000 runner folders and a 20,000-file work area is listed in about a second.
- A look over a few seconds says "Still looking: ..." every three seconds.
- `--undo` takes several `NUMBER:TOKEN` items in one run (separated by commas): one list, one typed token, and each removal named before it works.
- The kit's own copies of a tool's sign-in and the stand-in files beside them (`.factory/signin/...`, also inside a run's own folder) are the runner's files, not "yours".
