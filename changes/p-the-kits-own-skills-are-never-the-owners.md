The kit's own installed skills are no longer taken for the owner's. After `factory install` for both tools, `factory doctor`
printed a line "a skill of your own ... Rename it" for each of the kit's skills in each tool's folder, and set-up then
asked the owner to type `go on` over dozens of problems that were the kit's own files. A skill the kit installed (its
stamp is there and holds the digest of the text above it) is never a clash; a skill of the owner's of the same name still
is, whether it carries the name alone, the kit's text without the stamp or a stamp that does not match; and an older copy
of a kit skill has a sentence of its own ("an older copy: run `factory install --tool NAME` for its tool").

The advice for a skill of the owner's with a kit name changes both the folder's name and the `name:` line inside its file
(one command), because a tool may go by either, and following it leaves nothing for doctor to say; before, a renamed
folder with the old name inside was still called a clash and the advice led to `X-old-old`.

A stamp marks what the kit wrote and is no proof of origin: a skill is the kit's own current copy only when its whole text
equals what the kit writes for it now (through the project's formatter, when there is one), and no field the file says
about itself is trusted any more (the `src:` field was; a hostile text with the kit's digest in it was reported as nothing
and kept as current by a second install). Any other text under a stamp that still matches it is reported as out of date
and replaced by `factory install` (the way an update arrives, also when the kit's text changed under the same version);
a stamp that does not match its text is an edited copy, with `--force` to restore it; a copy written by a newer version has its own sentence; only a folder with one of the kit's names
can get the older, newer or edited sentences, and the check, doctor and set-up's own check now share one decision (doctor
reads the two home folders and the project's own folder). The rename command no longer dies on a folder name with a
backslash and a digit.
