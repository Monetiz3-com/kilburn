# The queue does not open a task again when GitHub's listing is behind

The queue reads the cards it opened from GitHub's listing. A listing a moment behind (it does not show the two cards made
by the pass before) made the next pass open a second card for each of the same tasks. The queue now also counts the cards
this process opened in the last ten minutes. A test makes the listing lag after a pass and sees no second card.
