Every read of the project's claim goes into a local ref of its own, so two processes on one clone no longer lose it.

### Fixed
- The claim was read into one shared local ref. A runner's loop and a doctor, status, takeover or merge-job pass (or two
  runner starts, or the runner and the lander reading different refs) deleted each other's read, and a read said "no
  claim" while it stood; a fenced runner that read so marked itself lost. Each read now fetches into a ref named by its
  process, thread and count, and removes it after.
- This replaces the lock of the earlier fix, which held for threads only.
