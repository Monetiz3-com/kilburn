# An import the task's paths could create counts, written yet or not (S-F5)

An acceptance test that imports the code it judges was accepted when the import was wrapped so that a missing module
raised nothing. A dotted module name now counts by its name against the task's paths whether or not the file exists
yet, unless it already resolves to a standard or installed module (`resolves_elsewhere`); `find_spec` is read like the
other loaders. Test: `tests/test_attacks_sf5.py`; the old test of a failing import now expects this refusal.
