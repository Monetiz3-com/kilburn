# A spec writer's or re-cutter's notes about the code reach the proposal too

A spec is opened on `task/<n>.s` and a re-cut on `task/<n>.r`, but the notes proposal took the card number only from
`task/<n>`, so the notes of those pull requests were recorded and then dropped. It now accepts the `.s` and `.r`
suffixes as well. A test lands a spec pull request through the merge job and sees its recorded note in the proposal.
