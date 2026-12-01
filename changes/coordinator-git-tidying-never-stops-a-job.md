# Git's own tidying never stops a job

Newer git starts tidying a repository in the background after a fetch, and a repack writes `.git/info/refs`, a listing
git keeps for serving over the web. The kit's guard reads every file that steers git, so on a busy Mac a tidy that
landed in the middle of a job made the guard refuse the job and every one after it. The kit's own git now starts no
background tidying, and that listing is not read as something that steers git; every file that does steer it still
is. Found by a run of the tests on a Mac with the newest git.
