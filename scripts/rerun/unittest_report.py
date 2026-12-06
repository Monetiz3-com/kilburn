"""The kit's own unittest runner for the second run: it runs the test files it is given from the folder it is given, and
writes `{"ended": true, "cases": {id: state}}` to the report path once, at the very end, by an atomic rename. A run that
ends early (the code under test ends the process) leaves no file. Run as a file: `python -E -s unittest_report.py
REPORT ROOT FILE...`; the exit status is zero only when every case passed, and 5 when no case was found."""

import json
import os
import sys
import unittest


class Cases(unittest.TestResult):
    """What each case did, by its id. A failing sub-test fails its case; an expected failure is a pass."""

    def __init__(self):
        super().__init__()
        self.cases = {}

    def note(self, test, state):
        if self.cases.get(test.id()) not in ('failed', 'error'):
            self.cases[test.id()] = state

    def addSuccess(self, test):
        self.note(test, 'passed')

    def addFailure(self, test, err):
        self.note(test, 'failed')

    def addError(self, test, err):
        self.note(test, 'error')

    def addSkip(self, test, reason):
        self.note(test, 'skipped')

    def addExpectedFailure(self, test, err):
        self.note(test, 'passed')

    def addUnexpectedSuccess(self, test):
        self.note(test, 'failed')

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.note(test, 'failed')


def main(argv):
    report, root, *files = argv
    os.chdir(root)
    sys.path.insert(0, root)
    suite = unittest.TestSuite()
    for name in files:
        if os.path.isdir(
            name
        ):  # a folder: the whole suite under it, found the way `unittest discover -s FOLDER` finds it
            suite.addTests(unittest.defaultTestLoader.discover(name))
        else:
            suite.addTests(unittest.defaultTestLoader.loadTestsFromName(name[:-3].replace('/', '.')))
    result = Cases()
    suite.run(result)
    tmp = report + '.part'
    with open(tmp, 'w') as f:
        json.dump({'ended': True, 'cases': result.cases}, f)
    os.replace(tmp, report)
    if not result.cases:
        return 5  # nothing was collected: the status pytest gives for it
    return 0 if all(v == 'passed' for v in result.cases.values()) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
