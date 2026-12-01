# The vocabulary tests see a refused word whatever its capitals

`tests/test_w22_vocabulary_printed.py` and `tests/test_w22_vocabulary_skills.py` fail on a refused word at the start of
a sentence as well as in the middle of one ("The Always-on machine", "Config problems"). The rule for a printed line
that starts with "a person:" now holds for any line of a string, not only its first, and a docstring of an async
function is left alone like any other. "Always-on" is a refused word again: "checks machine" is the one name.
