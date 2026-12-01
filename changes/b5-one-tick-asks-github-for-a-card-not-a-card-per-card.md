# A tick's overlap check asks GitHub once, not once for every other card

At a builder's start a card is compared with the other live cards, and for each later card the check read that card's pull
requests: one request per pair of cards, so a tick over a hundred cards made about 7,700 requests (a token is allowed a few
thousand an hour). It reads the open pull requests once for the card and asks about a later card's only when it has one:
the same tick makes about 2,800 (28 a card, as at ten cards), and a test holds the cost of a card at a hundred cards to
no more than one and a half times its cost at ten.
