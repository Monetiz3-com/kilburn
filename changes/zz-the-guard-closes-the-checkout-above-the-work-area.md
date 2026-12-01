An agent no longer reads the owner's own checkout above its work area. A read, by any reading command or the tool's own
file read, of a path that resolves to a hidden file of the project is refused as hidden wherever it is reached from (the
owner's checkout, another work area, a link), and a read of the rest of the checkout, of another work area or of the
folder of the owner's records is refused as outside the work area; the run's own folders, its home and its temp folder
are still read. The whole records folder beside the project is closed to writes as well as reads, by any path, where
only its approvals folder was. Doctor's line "old instruction files hidden from agents: verified" now also tries a read
of a hidden file by its path in the owner's checkout, and says so when the guard does not refuse it. The sentence for a
sign-in tool's name says "file" for a file such as `.npmrc` and "folder" for a folder. The pre-push hook lets a push with
nothing to send through, and never prints an empty branch name.
