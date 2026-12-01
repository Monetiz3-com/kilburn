"""What each supported Python's unittest, and pytest, really print for the four runs a judging command can make.
Recorded from the real runners (Python 3.9 to 3.13; pytest 8.4 on 3.9 and 9.1 on 3.13), traceback lines left out: the
kit reads these lines to decide whether a test ran and failed by running (`acceptance_ran_patterns`,
`acceptance_norun_patterns`). A next format change shows in `tests/test_runner_outputs.py` without that Python
installed."""

UNITTEST = {
    '3.9': {
        'failing': [
            'F',
            'FAIL: test_a (tests.acceptance.T5.test_a.A)',
            'AssertionError: False is not true',
            'Ran 1 test in 0.000s',
            'FAILED (failures=1)',
        ],
        'empty': ['Ran 0 tests in 0.000s', 'OK'],
        'import': [
            'E',
            'ERROR: test_imp (unittest.loader._FailedTest)',
            'ImportError: Failed to import test module: test_imp',
            "ModuleNotFoundError: No module named 'nosuchmodule'",
            'Ran 1 test in 0.000s',
            'FAILED (errors=1)',
        ],
        'syntax': ['SyntaxError: invalid syntax'],
    },
    '3.10': {
        'failing': [
            'F',
            'FAIL: test_a (tests.acceptance.T5.test_a.A)',
            'AssertionError: False is not true',
            'Ran 1 test in 0.000s',
            'FAILED (failures=1)',
        ],
        'empty': ['Ran 0 tests in 0.000s', 'OK'],
        'import': [
            'E',
            'ERROR: test_imp (unittest.loader._FailedTest)',
            'ImportError: Failed to import test module: test_imp',
            "ModuleNotFoundError: No module named 'nosuchmodule'",
            'Ran 1 test in 0.000s',
            'FAILED (errors=1)',
        ],
        'syntax': ['SyntaxError: invalid syntax'],
    },
    '3.11': {
        'failing': [
            'F',
            'FAIL: test_a (tests.acceptance.T5.test_a.A.test_a)',
            'AssertionError: False is not true',
            'Ran 1 test in 0.000s',
            'FAILED (failures=1)',
        ],
        'empty': ['Ran 0 tests in 0.000s', 'OK'],
        'import': [
            'E',
            'ERROR: test_imp (unittest.loader._FailedTest.test_imp)',
            'ImportError: Failed to import test module: test_imp',
            "ModuleNotFoundError: No module named 'nosuchmodule'",
            'Ran 1 test in 0.000s',
            'FAILED (errors=1)',
        ],
        'syntax': ['SyntaxError: invalid syntax'],
    },
    '3.12': {
        'failing': [
            'F',
            'FAIL: test_a (tests.acceptance.T5.test_a.A.test_a)',
            'AssertionError: False is not true',
            'Ran 1 test in 0.000s',
            'FAILED (failures=1)',
        ],
        'empty': ['Ran 0 tests in 0.000s', 'NO TESTS RAN'],
        'import': [
            'E',
            'ERROR: test_imp (unittest.loader._FailedTest.test_imp)',
            'ImportError: Failed to import test module: test_imp',
            "ModuleNotFoundError: No module named 'nosuchmodule'",
            'Ran 1 test in 0.000s',
            'FAILED (errors=1)',
        ],
        'syntax': ['SyntaxError: invalid syntax'],
    },
    '3.13': {
        'failing': [
            'F',
            'FAIL: test_a (tests.acceptance.T5.test_a.A.test_a)',
            'AssertionError: False is not true',
            'Ran 1 test in 0.002s',
            'FAILED (failures=1)',
        ],
        'empty': ['Ran 0 tests in 0.000s', 'NO TESTS RAN'],
        'import': [
            'E',
            'ERROR: test_imp (unittest.loader._FailedTest.test_imp)',
            'ImportError: Failed to import test module: test_imp',
            "ModuleNotFoundError: No module named 'nosuchmodule'",
            'Ran 1 test in 0.000s',
            'FAILED (errors=1)',
        ],
        'syntax': ['SyntaxError: invalid syntax'],
    },
}

PYTEST = {
    'pytest 8.4 on Python 3.9': {
        'failing': [
            'E       AssertionError: False is not true',
            'FAILED tests/acceptance/T5/test_a.py::A::test_a - AssertionError: False is no...',
            '1 failed in 0.01s',
        ],
        'empty': ['no tests ran in 0.00s'],
        'import': [
            "E   ModuleNotFoundError: No module named 'nosuchmodule'",
            'ERROR tests/acceptance/T5/test_imp.py',
            '1 error in 0.09s',
        ],
        'syntax': ['E   SyntaxError: invalid syntax', 'ERROR tests/acceptance/T5/test_syn.py', '1 error in 0.09s'],
    },
    'pytest 9.1 on Python 3.13': {
        'failing': [
            'E       AssertionError: False is not true',
            'FAILED tests/acceptance/T5/test_a.py::A::test_a - AssertionError: False is no...',
            '1 failed in 0.01s',
        ],
        'empty': ['no tests ran in 0.00s'],
        'import': [
            "E   ModuleNotFoundError: No module named 'nosuchmodule'",
            'ERROR tests/acceptance/T5/test_imp.py',
            '1 error in 0.09s',
        ],
        'syntax': ['E   SyntaxError: invalid syntax', 'ERROR tests/acceptance/T5/test_syn.py', '1 error in 0.09s'],
    },
}

# a runner that is not installed for the python3 on the path: the interpreter's own line, from Python 3.9
MISSING_RUNNER = ['/usr/local/bin/python3: No module named pytest']
