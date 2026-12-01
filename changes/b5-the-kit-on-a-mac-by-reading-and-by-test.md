# The kit on a Mac, by reading and by test

Nobody has run the kit on macOS, so every shell-out and platform dependency was read. Three things failed there and are
fixed. `os.sysconf('SC_PHYS_PAGES')` does not exist on macOS, so the runner counted no memory and gave zero agent slots
(now `sysctl -n hw.memsize`, and an unreadable memory is no cap at all). A Mac's disk treats `.GIT`, `.Factory` and
`.GITHUB` as `.git`, `.factory` and `.github`, which the hook's closed folders and the merge job's forbidden paths did
not (both now compare without case). Two names that differ only by case are a plan-check problem, because a Mac keeps
only one. A test holds that no command the kit runs uses a flag only GNU tools have, that a temporary folder reached
through a link is judged alike, and that a socket path fits under a Mac's temporary folder. What only a Mac can show is
in the README's last section (34 and 35).
