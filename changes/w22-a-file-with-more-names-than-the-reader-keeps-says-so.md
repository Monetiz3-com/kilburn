# A file with more names than the reader keeps says so

The readers keep the first 400 names of a file (600 for Scala) and cut the rest without a sign. A file the Python or
the rules readers cut now carries `cut` in its record, `factory map show FILE` says "The reader kept the first N names
of this file and left the rest: a name may be missing", and `factory map find` says which files with a text hit had
their names cut, so a missing name hit is not read as "no such name". The Scala reader's own cut is not marked yet.
`tests/test_w22_map_names_cut.py` builds a file of 450 functions in Python and in JavaScript and goes through the real
commands; each place that carries the sign was shown failing when the sign was taken out.
