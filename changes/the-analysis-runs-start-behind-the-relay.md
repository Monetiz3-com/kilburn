### Fixed
- The analysis's model runs (the description of the code, a choice at set-up, and `factory map ask`) could not start
  behind the relay, the way real work runs every agent: the relay took a card number from the run's folder name, and
  these runs serve no card, so each one stopped before the model started. They now have an identity of their own,
  with no branch, which pushes, opens, reviews and reads nothing in the repository.
