Set-up and `init` now say, before the first question and before any call to GitHub, which repository they act on
("settings are at PATH; repository: X"), and stop when the settings file, the owner's typed answer and the folder's
remote do not name one repository. The refusal names the two that differ, says "you said" for an answer, never "I
found", and gives the one command that makes them one. Before, the settings file's name won over the folder's address,
nothing was printed, and a mismatch was found only later by doctor. `init` also refuses to write in a project that
already has a history of commits and points to `setup`; a dry run still only says what it would write.
