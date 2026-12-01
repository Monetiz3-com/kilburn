# A repository name GitHub cannot have is refused at set-up and in the settings check

Set-up took `acme/wid gets` (one slash, two parts) and the first call to GitHub failed with an error that said nothing about
the name. The answer and the `repo` setting must now be an owner and a name of letters, digits, dashes, dots and
underscores; a space, a second slash or an empty part is refused with "answer owner/name" in set-up and "repo must be
owner/name" in doctor. Tests hold both.
