### Fixed
- On a Mac the deploy-sign scan could report no sign for a script whose only sign was `scp`, `aws`, `az` or `cdk`, and
  say nothing: its pattern for `git grep -E` held `\b`, which the Mac's regular expressions read as the letter b. Every
  pattern the kit gives git as `-E` is now plain POSIX (the word edge is written out), a test lists each place that gives
  one and fails on a new one that is not held to the same rule, and a search that finds nothing in any file is said as
  "not read", never as "no signs".
- git 2.48 and later write `refs/remotes/origin/HEAD` on every fetch, so a look that writes nothing wrote into `.git` on
  a current Mac. Every fetch and pull of the kit now passes `remote.origin.followRemoteHEAD=never` in the one place git is
  started (an older git ignores the key); a test puts a git that behaves like the new one in front of the look.
- Taking a project over into a new folder now says, before it copies anything, when two of its names differ only by
  letter case and the disk would keep one of them. The upload gate's run behind a link covers the modules that hold these.
- A read of a folder outside the project, written through a link (a Mac's temporary folder), was let through: the
  secret file found there was named by its real path and the command's own folder by the link's, so the guard did not
  see that the read reached it. They are now named in one spelling.
- The going-back command's check that a file is inside the project, and the test of two more files of the old install,
  held by one name of the project's folder only; they hold by the name a link gives it and by its real name, and still
  refuse a link below the project and a way out of it.
