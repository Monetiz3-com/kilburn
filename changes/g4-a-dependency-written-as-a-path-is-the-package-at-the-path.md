A dependency written as a path (`"depx": "file:../dep"`, also `link:` and `portal:`) is read as a use of the package at
that path, whatever key it is written under, so `turbo run build --filter pathuse` is refused when that package deploys,
as it is for a use under its real name. A path that points at another package, or out of the project, is no use of the
deploying one.
