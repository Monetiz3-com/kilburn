The files the kit keeps in the old folder itself (the note a push leaves in `.factory/state`, and its working and run
folders) are no longer reported as uncommitted work, asked about, or counted when a new home is made: only the owner's
own untracked or changed files are. This also removes a timing flake in which the typed plan name, which begins with
the commit's id, was taken for the answer "commit it first" when it began with the letter c.
