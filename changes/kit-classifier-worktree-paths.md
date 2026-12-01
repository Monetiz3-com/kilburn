### Fixed
- The built-in classifier no longer blocks a builder's writes to its own files. Claude Code sends absolute paths,
  and the default worktree sits under `.factory/work/`, so every Write a real builder made read as "tamper" and was
  blocked. The hook now shows the classifier each path inside the agent's own worktree relative to it, in file
  arguments and in Bash commands. Paths outside the worktree are left whole. Found by the first live run of a
  headless Claude Code agent through the hook. The live check's stand-in now sends absolute paths too.
