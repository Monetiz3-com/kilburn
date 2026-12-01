# The skills and the card template use one name for each thing

The skills and the card template a user receives now keep to the words the documentation standard chose. A skill says
"the agent that wrote it" where it said "writer" or "author", "checks machine" where it said "always-on machine",
"pull request" where it said "PR", "status page" where it said "board", and "the owner" where it said "a person" for
the one whose decision counts. "Job", "checker" and "observe mode" stay: the code uses each of them for its own thing.
`tests/test_w22_vocabulary_skills.py` fails on a refused word in a skill or a template. The words of the skills' Never
lines changed in `docs/SKILLS.md` the same way, so the page still says what the skills say.
