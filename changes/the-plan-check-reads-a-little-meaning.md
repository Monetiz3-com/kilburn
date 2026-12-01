# The plan check reads a little meaning

`factory plan check` now refuses an acceptance line that has no number and no word like shows, returns or refuses (nothing a
person or a test could see happen), and a task that changes a path the kit classes as risky while carrying no risk mark. Each
refusal is one sentence naming the line. The check looks only for those words; it does not judge whether the acceptance is
right, and its help says so. The trace has a third state: an entry with `touches` and a `missing` line is partly done, the plan
screen and the planner's brief show both halves, and it is never counted as traced. The as-is facts of an adopted project now
list the places that are unimplemented, the tests that are skipped and the TODO marks, and say that the kit leaves the
project's own skipped tests as they are.

An acceptance line longer than three hundred characters is refused as too long to be read, before any word is looked for; the words are read as tokens, so no line can make the check slow. A line in a language the check does not read passes with a note that a person reads it. The risky-path refusal names the label of the glob that matched, reads `creates` as well as `paths`, and ignores case and the direction of a slash. The words of what is missing need at least three letters or digits.

Every CODEOWNERS file GitHub reads (the root, `docs/` and `.github/`) is a risky path. The check reads English: write acceptance lines in English for now.
