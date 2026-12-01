Two tests in the fast set passed or failed by whether pytest was installed for the machine's own python3. Every test process now
has `pytest` and `python3 -m pytest` as a stand-in (tests/standin_pytest.py) found before any installed copy: it runs
the unittest-style files the fixtures write and prints the lines the real tool prints (recorded in runner_outputs.py). Any
other `python3` is the python running the tests. A guard fails a fixture that reaches the installed pytest by another road.
The fast set and the demo pass under a Python 3.9 with no pytest and under 3.13 with it.
