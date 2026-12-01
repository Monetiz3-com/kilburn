Every other route that writes into the owner's project now goes through the same safe write as `oldplan take`: install
(`.claude/skills` as a link out of the project is refused, with the sentence), `init --apply` (all its files are looked
at before the first is written; a `.gitignore` that is a link is refused), the formatter route all of them share (a
link or a file with a second name is neither written nor handed to the formatter), the status-document pointer lines,
the hand-over note, the as-is file, the pack copy, the status page file and the settings file. Uninstall looks at every
file of an item before it edits the first, so a refusal leaves no half state; a link, a second name and a read-only file
are each held by a test.
