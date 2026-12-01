The look at a project's scripts reads the files git lists as tracked or not ignored (`git ls-files -co`), so a build
output folder the project's own ignore file keeps out (`.next/`, `coverage/`, `target/`) is never walked and cannot make
the look "incomplete"; with no git it walks and skips the dependency and build folders. It reads only regular files: a
link, a pipe, a socket or a device with a script's name is skipped and counted, so a pipe cannot hold up a launch. The
three bounds are settings (`look_files`, `look_bytes`, `look_seconds`), none of them a guard (a larger one only costs
time); when one is hit the guard says what is true and what to do: "this project has more script and build files than
Kilburn reads (N; the limit is M): put generated folders in the ignore file, or raise the limit in the settings".
