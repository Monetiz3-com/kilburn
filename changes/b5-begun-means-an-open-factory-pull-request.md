# A card waits on a higher card only while that card's factory pull request is open

At a builder's start a card holds on a lower-numbered live card whose manifest paths overlap, and on a higher-numbered one
only when that card has begun. "Begun" has always meant the card's own pull request is open; with the pull requests now read
once for the card, it means an OPEN pull request of the factory's (a stranger's does not count). A higher card whose factory
pull request was closed (a failed attempt waiting to be rebuilt) therefore no longer makes the lower card wait, and both may
build on overlapping paths until one opens a pull request. The page's order of cards is unchanged (by card number); a card
that waits still shows its hold line in its own row.
