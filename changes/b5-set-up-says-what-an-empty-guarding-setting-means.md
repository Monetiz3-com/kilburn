# Set-up says what it means that a setting that guards the project was left empty

On an existing project the interview asked about the project's own checks, the documents its checks protect, its id pattern
and the old merge queue, and when the answer was empty it said nothing: the written settings simply held an empty list. Six
settings guard the project in that way (SETTINGS.md says what each empty one means): `project_checks` (set-up cannot tell it
broke the project), `frozen_docs` (a plan, a spec or a build may change a document the project's own checks protect),
`id_pattern` (the project's own ids may collide with the default ones), `old_queue_label` and `old_queue_workflow` (the cut-over
has nothing to freeze, and the old queue's last run cannot be checked), and `status_creators` (a CI that posts results under an
account that is not named has its failures ignored). Each now gets one plain sentence (what was left out, what that means, what to do) only when its answer is
empty, on the short list shown once at the end of set-up; the interview also asks, now, for the logins the project's CI posts
its results as. The sentences are data in `templates/setup-empty.json`. A test answers each and sees only that sentence go.
Not built yet: proposing the project's own CI checks by name (waits for a home for the workflow reader).
