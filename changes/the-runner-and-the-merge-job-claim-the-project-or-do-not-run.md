A runner that cannot claim the project on GitHub no longer falls back to the weaker mark on the page issue: it does not
run, and says so ("I could not claim this project on GitHub, so I do not run: another runner may hold it"). The claim
now carries a generation, a count that rises each time the project passes to a new holder (a takeover, a stale claim, a
freed one); a renewal by the same holder keeps it. Every call of the runner's GitHub client that writes (comments,
labels, statuses, merges, branches, pull requests, issues, files) first checks that this process still holds the
current generation, reading GitHub at most every twenty seconds and at once after the clock jumps, so a runner that
wakes up after a takeover writes nothing, and every later write of it is refused too. The merge job has a claim of its
own on a second ref, with the same rules and the same check, so two computers do not land at once. The tests run two real
clones of one origin: both start and only one admits; with the claim unavailable neither runs; and a takeover while the
old runner sleeps leaves its writes refused.

A folder copied from another one (a restore, a synced folder, a snapshot) takes an id of its own: the runner's id is kept
with the real path of the folder and the place of its git folder (never the name of the computer, so a rename or a
container with a new name keeps its runner), so a copy or a moved folder is never the same runner; the old id is kept
as an earlier id of the folder and the stop for its claim says so and names `factory takeover`. An id of an earlier kit
(no place on it) is replaced once the same way, and the file is made under a lock, so two first reads end with one id. The
runner's writes after a pass (the page, the daily summary, the lessons pull request, the heartbeat) go through the same
fenced client. The writes that do not (the plan branch, the release's two pushes to the production branch and the summary command) are named in
the `takeover` section of docs/COMMANDS.md. The first claim of a project is generation 1.
