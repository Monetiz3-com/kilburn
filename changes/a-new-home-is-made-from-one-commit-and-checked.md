### Added
- The package that takes over a project can make a new home: a new folder with the files of one commit, built under a
  temporary name beside the target and renamed into place only when git's own tree of the new commit matches the old
  commit's, file by file. It leaves out the old agent-instruction files and tool folders, the folders the look named,
  every hosted workflow not kept by name, code-owner entries, tracked files that hold a secret and the old master
  document (kept as history), prints that list first, carries no history, remote, hook or configuration, and refuses a
  target that is not empty or lies inside the source, a source that is not a git repository, a commit that does not
  exist and a disk too small for the copy. Uncommitted work is listed and never copied.
- The making runs under a marker beside the target: a later run says an earlier take-over did not finish and takes back
  exactly the folder that run made (only a plain folder beside the target, never a link), and a marker of another
  source or commit refuses. The steps of carrying out the call keep a state record in the new home, run the project's
  own quick check there and report what is red without stopping, and write the note in the old folder only with the
  owner's yes.
- `factory fresh --state NEW_HOME` says a take-over's state record in plain words: the old commit, each step as done or
  waiting, how many files were left out, uncommitted files not copied, and an unfinished take-over's marker. A link that
  points outside the project is left out and named, and the quick check also knows a Makefile's `test` target.
- A take-over takes back only what it can prove it made: a temporary folder beside the target that holds the run's own
  token, never a name read from the marker. The temporary folder is made fresh and only that one is removed; the archive
  lives inside it; the state record is written whole or not at all, names its own folder and the hash of its left-out
  list, and is said as unreadable or "not this folder's" when it is not. The take-over runs nothing and copies nothing
  without the owner's recorded yes, and the project's own checks run with the kit's cleaned environment.
- The project's own test commands run only after their own question, asked in plain words (they run as the owner and
  can read the home folder and change any file); a no leaves them not run in the record. The owner's yes must be exactly
  true, is given the plan (source, commit, target, leave-out list) and is recorded with its key, and a rerun for another
  plan refuses. A link at the note's name is never written through, a leave-out pattern that matches nothing is said, and
  clean-up escapes the target's name and names any folder it left alone.
- The record remembers what was done and is never taken for the owner's yes: the yes step is asked on every run, the
  plan (now with the hosted workflows kept) is recomputed and compared with the record's key and plan, and the copy is
  believed only when the folder holds the made-by token the record names. The question about running the project's own
  checks, and the note's, are typed answers: the real input needs a terminal and a reply that is not text is a no. A
  folder at the note's name is said, tool folders in another case are left out, and a folder left empty goes with them.
- `newhome.matches(home, plan)` answers whether a new home's HEAD is exactly the copy a plan describes, recomputed from
  the source repository and the plan each time (one commit, the same tree as the source commit with the plan's
  left-outs applied), never from the state record or the made-by token.
