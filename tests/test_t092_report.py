"""0.9.2, track T: the reader of a run's report file (`rerun.report`). It reads a file the kit chose, never the text a
test program printed, and answers nothing for a file it cannot trust."""

import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from rerun import report

OK = (
    '<?xml version="1.0"?><testsuites><testsuite name="s" tests="2">'
    '<testcase classname="t.A" name="a"/><testcase classname="t.A" name="b"/></testsuite></testsuites>'
)
BAD = (
    '<testsuites><testsuite><testcase classname="t.A" name="a"><failure message="x"/></testcase>'
    '<testcase classname="t.A" name="b"><error/></testcase><testcase classname="t.A" name="c"><skipped/></testcase>'
    '<testcase classname="t.A" name="d"/></testsuite></testsuites>'
)


class Reads(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, self.dir, True)

    def put(self, text, name='r'):
        p = self.dir / name
        p.write_bytes(text if isinstance(text, bytes) else text.encode())
        return p

    def test_a_junit_file_gives_each_case_its_state(self):
        self.assertEqual(report.read(self.put(OK), 'junit'), {'t.A::a': 'passed', 't.A::b': 'passed'})
        got = report.read(self.put(BAD), 'junit')
        self.assertEqual(got, {'t.A::a': 'failed', 't.A::b': 'error', 't.A::c': 'skipped', 't.A::d': 'passed'})
        self.assertEqual(report.failed(got), ['t.A::a', 't.A::b', 't.A::c'])

    def test_a_file_that_is_not_a_trustworthy_report_gives_nothing(self):
        for name, text in {
            'empty': '',
            'not xml': 'OK, 1 passed',
            'no case': '<testsuites/>',
            'a case twice': '<testsuites>' + '<testcase classname="a" name="b"/>' * 2 + '</testsuites>',
            'a case with no name': '<testsuites><testcase/></testsuites>',
            'a type declaration': '<!DOCTYPE x [<!ENTITY a "aaaa">]><testsuites><testcase name="b"/></testsuites>',
        }.items():
            with self.subTest(name):
                self.assertEqual(report.read(self.put(text), 'junit'), {})
        self.assertEqual(report.read(self.dir / 'missing', 'junit'), {})  # how an early end shows
        self.assertEqual(report.read(self.put(OK), 'unknown kind'), {})

    def test_a_link_and_a_file_over_the_limit_give_nothing(self):
        real = self.put(OK, 'real')
        (self.dir / 'link').symlink_to(real)
        self.assertEqual(report.read(self.dir / 'link', 'junit'), {})
        old, report.LIMIT = report.LIMIT, 10
        self.addCleanup(setattr, report, 'LIMIT', old)
        self.assertEqual(report.read(real, 'junit'), {})

    def test_the_kits_own_json_needs_its_end_mark_and_known_states(self):
        good = json.dumps({'ended': True, 'cases': {'a': 'passed', 'b': 'failed'}})
        self.assertEqual(report.read(self.put(good), 'json'), {'a': 'passed', 'b': 'failed'})
        for name, text in {
            'no end mark': json.dumps({'cases': {'a': 'passed'}}),
            'end mark false': json.dumps({'ended': False, 'cases': {'a': 'passed'}}),
            'no case': json.dumps({'ended': True, 'cases': {}}),
            'a state of its own': json.dumps({'ended': True, 'cases': {'a': 'fine'}}),
            'a key twice': '{"ended": true, "cases": {"a": "failed", "a": "passed"}}',
            'a list': '[1]',
            'not json': 'OK',
        }.items():
            with self.subTest(name):
                self.assertEqual(report.read(self.put(text), 'json'), {})

    def test_printed_text_is_never_read(self):
        """A pass block a test program printed is not a report: the reader takes a file or nothing."""
        printed = 'Ran 1 test in 0.001s\n\nOK\n'
        for kind in ('junit', 'json'):
            self.assertEqual(report.read(self.put(printed), kind), {})


if __name__ == '__main__':
    unittest.main()
