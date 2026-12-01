# A card a person opened waits for a live card on overlapping paths

The queue compared only the cards it opened. At its build start, every card is now compared with the other live cards
(building, gating or in review) by their task manifests on main, through the queue's own `clash`: it waits, with a plain line
naming the other card and the paths that overlap ("#2 build waits on #1 (its paths overlap at src/a/b/**)"), and starts
by itself when the other card lands or closes. A card waits for one that has begun (its pull request is open) or that comes
before it in number, so two cards never wait for each other.
