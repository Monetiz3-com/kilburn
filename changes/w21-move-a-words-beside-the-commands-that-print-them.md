Three sets of words moved beside the commands that print them

What set-up says when the project's own tests do not pass (`gates.why_red`), one line about the folder of hidden checks
(`hidden.folder_report`) and the words for a folder with no settings (`factory.no_settings`) are now in
`scripts/onboarding/` and `scripts/commandline/`. Each is the same text as before: tests hold the words of each case
character for character, and the secret that a failing test's output may hold is withheld in them as before. The core
is shorter by the lines they took. Doctor's check of each outside service stays in the core: it starts a command with
a secret in its environment.
