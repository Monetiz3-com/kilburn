# The map's words say what happened, and one reads as one

`factory map show AREA --match PATTERN` with no file matching used to say "there are only 0, so --from 1 shows none"
though `--from` was not given. It now says "No file of this area matches PATTERN" and what `--match` takes: one path (a
file, or a folder and all under it) or a pattern (`*` and `?` inside a name, `**` across folders), never part of a name.
The overview said of the largest areas "each has tests" while `map show tests` said no test was found for the area
called tests: an area that is nothing but tests is now left out of that claim ("the areas that are not tests themselves
have tests"), so the two agree. And a count of one reads as one: "1 line", "1 commit", "1 change", "1 time", "1 hit".
Every one is held by a test that goes through the real command (`tests/test_w22_map_words.py`).
