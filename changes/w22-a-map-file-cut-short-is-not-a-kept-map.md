# A map with a file cut short is not a kept map

The check that a map is kept looked only that its five files were there, so a zero-byte or truncated `index.tsv` left by
a partial copy still counted as kept and the plan check read it. `map.json` is now written last and records the size of
each of the five files as written (`sizes`); a map is kept only when every file has the size recorded, so a file that is
empty, cut or grown since is not kept, `map check` says so and `map build` makes the map again. A map made before this
change records no sizes and is made again once. `tests/test_w22_map_whole.py` empties, cuts and grows each of the five
files and goes through the real commands; each of the three lines was shown failing when taken out.
