"""A fault in the trace holds the tasks it is about and no others: the queue run on a project's main (the in-memory
GitHub), with the plan check's own refusal of the same trace."""

import copy
import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from test_queue import commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import queue

PRD = tp.PRD.replace('a user can export a report as CSV', 'a user exports (spec: docs/functional/a.md)').replace(
    'finishes in 5 seconds', 'finishes in 5 seconds (spec: docs/functional/a.md)'
)
LINE = 'def export_report(rows):'
TRACE = {
    'R-1': {'touches': [{'path': 'src/export.py', 'quote': LINE}]},
    'R-2': {'touches': [{'path': 'src/speed.py', 'quote': 'def rows_per_second(n):'}]},
}


class AFaultInTheTrace(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.cfg.update(parallel=4, project='existing', map='off')
        self.gh = FakeGitHub()
        commit(self.root, 'src/export.py', LINE + '\n    return rows\n')
        commit(self.root, 'src/speed.py', 'def rows_per_second(n):\n    return n\n')
        commit(self.root, 'docs/plan/requirement.md', tp.REQUIREMENT)
        commit(self.root, 'docs/program/PRD.md', PRD)
        commit(self.root, 'README.md', tp.README)
        a, b = tp.task('A', ['R-1'], paths=['src/export.py']), tp.task('B', ['R-2'], paths=['src/speed.py'])
        commit(self.root, 'docs/plan/wave-1.json', tp.wave([a, b]))

    def trace(self, text):
        commit(self.root, 'docs/plan/trace.json', text if isinstance(text, str) else json.dumps(text))

    def run_queue(self):
        out = []
        queue.run(self.root, self.cfg, self.gh, out=out.append)
        keys = sorted(queue.MARK.search(i['body']).group(1) for i in self.gh.issues_.values())
        return keys, out

    def test_a_good_trace_opens_every_card(self):
        self.trace(TRACE)
        self.assertEqual(self.run_queue()[0], ['wave-1/A', 'wave-1/B'])

    def test_a_quoted_line_that_is_gone_holds_the_tasks_of_that_requirement_only(self):
        self.trace(
            dict(TRACE, **{'R-1': {'touches': [{'path': 'src/export.py', 'quote': 'def export_report_old(x):'}]}})
        )
        keys, lines = self.run_queue()
        self.assertEqual(keys, ['wave-1/B'])
        self.assertTrue(any('wave-1/A' in x and 'held' in x and 'not in that file on main' in x for x in lines), lines)

    def test_a_trace_that_cannot_be_read_holds_every_task_that_needs_one(self):
        self.trace('{"R-1": ')
        keys, lines = self.run_queue()
        self.assertEqual(keys, [])
        self.assertTrue(any('held' in x and 'not valid JSON' in x for x in lines), lines)

    def test_an_entry_for_a_requirement_no_task_serves_holds_the_tasks_that_need_a_trace_and_not_nothing(self):
        self.trace(dict(TRACE, **{'R-9': {'nothing_exists': 'x'}}))
        keys, lines = self.run_queue()
        self.assertEqual(keys, [])
        self.assertTrue(any('R-9' in x and 'held' in x for x in lines), lines)

    def test_on_a_plan_with_no_spec_requirement_a_trace_fault_still_holds_every_task(self):
        commit(self.root, 'docs/program/PRD.md', tp.PRD)  # no requirement carries a spec mark
        for bad in ('{"R-1": ', json.dumps(dict(TRACE, **{'R-9': {'nothing_exists': 'x'}}))):
            self.trace(bad)
            keys, lines = self.run_queue()
            self.assertEqual(keys, [], bad)
            self.assertTrue(any('held' in x for x in lines), lines)

    def test_a_requirement_from_a_spec_with_no_trace_holds_its_tasks(self):
        self.trace({'R-2': TRACE['R-2']})
        self.assertEqual(self.run_queue()[0], ['wave-1/B'])


if __name__ == '__main__':
    unittest.main()
