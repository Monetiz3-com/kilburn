# The plan check says to push when the local main is ahead

The plan check reads the map of origin's main. When the file a task names was added in commits the local main has and
origin has not, it said only that the path "matches no file", and the builder looked for a misspelling that was not
there. It now adds that the local main is ahead of origin and to push first if the file is in what origin lacks. With
nothing ahead, it says nothing about a push. Through the real plan check with a commit that was not pushed
(`tests/test_w22_map_skipped.py`, with a helper switch `ahead` in `tests/test_plan_map.py`; fails without the sentence).
