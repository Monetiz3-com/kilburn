# No command of the change can move the tree it is graded in

The merge job records the commit its merge made, before any command of the project runs, and after every command (the
set-up, the fast check, each gate, each acceptance run, the hidden checks: all go through one place) it looks again: a
tree whose commit or index moved (`git reset --hard main`, a rewritten `.git`) or a setting that steers git that
changed (`git replace`, a hook, a config) refuses the job in plain words, and never reads as a pass. The landing
composes a fresh tree no command ran in, so what lands is what was graded; and the job holds git's baseline in memory for the life of the tree, so
a `refs/replace` or a setting a command left in the shared repository stops the next job with the words for undoing it
and uses nobody's attempt. The direct git call that made the merge now goes through the same helper.

A refusal made by a command of main's own test (the pass that tests main alone, before any change is graded) used to
leave `machine_once` as an uncaught exception, because only the per-change path caught it. It is now read as main red,
with the words, and the record is carried: the next watch (the release's push and the runner's tick start inside one)
refuses to start until the setting is undone or accepted, and nothing is pushed to a remote a command planted
(`test_a_setting_planted_by_a_grade_command_in_the_machine_pass_is_carried_to_the_release_watch`).
