A judging command (`accept` of a manifest) whose quotes are never closed is now refused by the manifest lint, with the
words "accept cannot be read as a command", where the merge job raised an uncaught error while it ran the command.
