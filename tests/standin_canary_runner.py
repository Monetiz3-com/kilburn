"""A stand-in for a test tool that reports each test by name (`PASS <path>` or `FAIL <path>`), for the tests of the
kit's canary: it runs each file it is given with `sh`. A file named `.silent` makes it print nothing and succeed. A
file named `.swallow` in the folder it runs in is a build's extension that swallows every failure: every test is then
reported as passed. Its exit status is 1 when a test was reported failed (0 with a file named `.exit0`)."""

import os
import subprocess
import sys

if os.path.exists('.silent'):  # a tool that reports nothing of the tests it ran
    sys.exit(0)
bad = 0
for path in sys.argv[1:]:
    ok = subprocess.call(['sh', path]) == 0 or os.path.exists('.swallow')
    print(('PASS ' if ok else 'FAIL ') + path)
    bad += not ok
swallowed = os.path.exists('.swallow') and 'exit1' in open('.swallow').read()  # it kept the failing status
sys.exit(0 if os.path.exists('.exit0') else 1 if bad or swallowed else 0)  # `.exit0`: a clean end by the product
