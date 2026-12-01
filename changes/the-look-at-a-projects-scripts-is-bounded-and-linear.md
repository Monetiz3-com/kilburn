The look at a project's scripts, make files, recipes and package scripts (the by-name list the guard refuses) reads each
text once and follows who runs whom with a worklist, so a project with thousands of scripts is judged in a couple of
seconds, not minutes. It reads at most 20,000 files, 40 MB and ten seconds, never follows a link, and skips the
dependency and build folders. When a bound is hit the list says so (`incomplete:`) and the guard refuses a run by name or
of a file inside the project, with a sentence, until the owner has looked: it takes the careful side because a script that
was not read cannot be judged.
