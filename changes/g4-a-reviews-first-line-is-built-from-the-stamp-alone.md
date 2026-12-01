The merge job builds the first line of an agent's approving review from the runner's stamp alone: every `family=` the
review's own text brings is dropped (a text with two of them used to keep the first as its family), and the stamp's
family is added when the runner's line has one. Two runner lines for one review that name different families make that
review count for no family. A model request whose provider is not a text (a list, an object, a number) is refused by the
relay with the sentence for another role's provider, and no longer raises on the relay's thread.
