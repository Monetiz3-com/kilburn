When a plan names a path that matches no file, the plan check now says both ways out in plain words: the closest folder
that exists, and "if the task creates this file, list it under creates". The half-built project's walk plans a file its
task creates, so its plan now lists it under `creates` and puts it in a folder the project has; the demo is green again.
The page on the plan files names `creates` and `reach`.
