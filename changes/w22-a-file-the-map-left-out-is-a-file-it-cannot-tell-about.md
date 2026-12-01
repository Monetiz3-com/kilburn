# A file the map left out is a file it cannot tell about

A file the map did not read (generated, or too large) was reported by `map reach` as "no file or folder", and the plan
check asked no reach claim of a task that changes it, because it was filed with the paths that match nothing. It is now
filed apart: `map reach` says it cannot tell who imports it ("not read closely enough, a language read by name only or a
file left out as generated or too large"), and the plan check asks the task's reach claim as for any file it cannot
tell about. A name that is no file at all is still said so. Held through the real commands
(`tests/test_w22_map_skipped.py`; the plan test fails with the old matching).

A task that names a generated file and says how it is made (`regenerates`) is not asked for that file's importers: the command makes the file, as `creates` does for a new one (`tests/test_plan_scope.py` holds the test).
