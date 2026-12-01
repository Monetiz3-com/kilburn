# After a drop, the cards that needed it are an owner item with two choices (S-F6)

A card that depends on a dropped card used to wait in silence for ever. It now waits for a person: the runner parks it
(`park_on_dropped`), says in words which dropped work it needs, and offers the two choices that exist: drop it too, or
restore the dropped card (`restore`, new: the dropped card is opened again at the choice it had, the other card goes
on). The choice is a value of the card's own item, so the page, the comment, the owner's record and `release` agree.
Test: `tests/test_attacks_sf6.py`.
