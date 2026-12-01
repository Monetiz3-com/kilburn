# The machine's own urgent card can land its spec while main is red

`mergejob.repairs_main` took only an all-digit `Task:` id, so the spec pull request of the urgent card the machine opens
for a red main (`Task: 500.s`) was held "not run: main red" and the card stayed in the spec stage with main red. It now
takes the card's number with or without the `.s`: the spec and the build of that one card are graded and landed while
main is red, and nothing else is. The forgery guards stay as they were: the card must be the machine's own
(`selfreport.is_machine_card`) and carry `Fixes: main`. `tests/test_attacks_sf8.py` drives a real machine pass on a red
main with the card's spec pull request (graded, not held), and the same spec for a card a person opened (still held);
putting back the all-digit rule fails the first.
