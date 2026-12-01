# A change to a task's goal, acceptance lines or paths reaches its card (S-F9)

A change to the acceptance lines, the paths or the goal of a task already being built never reached its card. The card's
signature (`plan.requirement_signature`) now holds a hash of each of those fields beside its requirements, so the card
goes back to the spec step with its approvals void, and its note names what changed ("the task's acceptance changed on
main"). A card built before this change keeps the signature it has, and a change to the title alone sends nothing back.
Test: `tests/test_attacks_sf9.py`.
