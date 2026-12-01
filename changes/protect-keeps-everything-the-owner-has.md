`factory protect --replace-existing` no longer weakens an owner's protection. It builds what it sets from what the
branch has, in the shape a write takes, and only raises what the factory needs: a count to the larger, a rule that must
be on to on, the factory's checks added (a check tied to an app keeps its app), its landing account added to the
pushers; force pushes and deleting the branch are turned off. Every other field (dismissal and bypass lists, linear
history, conversation resolution, branch locking, fork syncing, the number of reviews) is kept, and each change is
printed as "now X, becomes Y" before anything is done. The branch's repository rulesets are read too: when any apply,
`protect` names them and what the factory needs in them and refuses `--apply`, since the kit does not edit rulesets.
The owners-file branch is finished on a re-run (the pull request or the file that a failed run left out), and a branch
of that name with other content is named and left alone. The reader of workflows that start on a push now finds the
`on` key as a word, a list, a block or flow map and in quotes, matches branch patterns, follows an alias the safe way,
and lists workflows that may run after another workflow or a release apart.
