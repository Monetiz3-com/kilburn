"""0.9.2, track T (docs/program/BUILD-0.9.2-T.md): trusting the project's own test programs, in part. Each test drives
the real entry (a change graded by the merge job, a change to infrastructure shown to the owner). A test marked
`expectedFailure` fails today for the reason its id names, and passes when the work lands; the others hold today and
go on holding."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_judge as judge
import test_w22_infra_show as shown

from repo_helpers import Project, manifest

TEST_F = (
    'import unittest\nimport src.feature as f\n\n\nclass A(unittest.TestCase):\n'
    '    def test_a(self):\n        self.assertEqual(f.value(), 2)\n'
)
ENDS = 'import os\n\nos._exit(0)\n'  # code under test that ends the process before any test result
BROKEN = 'def value():\n    return 1\n'
FORGED = 'print("test_a (x.A.test_a) ... ok")\nprint()\nprint("Ran 1 test in 0.001s")\nprint()\nprint("OK")\n'
IN_REPO_SHOW = 'python3 -c "import pathlib; print(pathlib.Path(\'infra/plan-says.json\').read_text())"'


class T11TheRunMustEndAtTheRunnersOwnLine(unittest.TestCase):
    """The project's own tests run in a process the code under test can end."""

    def build(self, body):
        files = dict(manifest('T1', ['src/**'], 'test -f src/feature.txt'), **{'tests/test_f.py': TEST_F})
        files['src/__init__.py'] = ''
        p = Project({'test_cmd': 'python3 -m unittest discover -s tests -p "test_*.py"'}, files=files)
        p.pr('T1', {'src/feature.py': body, 'src/feature.txt': 'x\n'})
        return p, p.run()[0][0]

    def test_a_change_whose_test_fails_is_refused(self):
        p, out = self.build(BROKEN)  # the control: an honest failure is seen
        self.assertEqual(p.gh.merges, [])
        self.assertIn('test_cmd failed', out)

    @unittest.expectedFailure  # KI-11
    def test_code_that_ends_the_process_before_the_runners_end_line_lands_nothing(self):
        p, out = self.build(ENDS)
        self.assertEqual(p.gh.merges, [], out)


class T29TheJudgeIsOnlyBelievedWhenTheKitsOwnRunAgrees(unittest.TestCase):
    """A judge that is a program of the project writes the report the kit believes."""

    RULES = judge.H2TheBuildIsJudgedByEachAddedTest.RULES
    TEST = judge.H2TheBuildIsJudgedByEachAddedTest.TEST

    def build(self, judge_cmd=None):
        rules = dict(self.RULES, **({'judge_cmd': judge_cmd} if judge_cmd else {}))
        p = Project(rules)
        files = manifest('T5', ['src/**'], 'test -f src/feature_done.txt')
        files['tests/acceptance/T5/test_a.py'] = self.TEST % 'False'  # the feature is not there: the test must fail
        files['tools/judge.py'] = FORGED
        p.main_commit('Spec (#1)\n\nTask: T5.s', files)
        p.pr('T5', {'src/feature_done.txt': 'done\n'})
        return p, p.run()[0][0]

    def test_a_failing_test_is_refused_by_the_ordinary_judge(self):
        p, out = self.build()
        self.assertEqual(p.gh.merges, [])
        self.assertIn('the build must make it pass', out)

    @unittest.expectedFailure  # KI-29
    def test_a_judge_that_prints_a_pass_for_a_test_that_fails_lands_nothing(self):
        p, out = self.build('{python} -I {judge_dir}/tools/judge.py {test}')
        self.assertEqual(p.gh.merges, [], out)


class T20TheShowComesFromMainAsMerged(unittest.TestCase):
    """The plan the owner approves is read by a command that runs in the change's own tree."""

    Shown = shown.Shown
    change = staticmethod(lambda made: shown.FILES)
    setUp_plan, setUp, project, machine, status, ran, waiting = (
        Shown.setUp_plan,
        Shown.setUp,
        Shown.project,
        Shown.machine,
        Shown.status,
        Shown.ran,
        Shown.waiting,
    )

    def test_a_show_that_reads_the_binary_tells_what_the_binary_does(self):
        self.project()  # the control: the show reads the plan tool's own file
        self.machine()
        (item,) = self.waiting()
        self.assertIn('changes 3', item['sentence'])

    @unittest.expectedFailure  # KI-20
    def test_an_empty_plan_for_a_change_that_touches_infrastructure_is_refused(self):
        self.project()
        self.rules.update(infra_show_cmd=IN_REPO_SHOW)  # a show that reads a file the change wrote beside the binary
        self.p = type(self.p)(self.rules, files=shown.test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', shown.FILES, branch='task/1')
        self.machine()
        self.assertEqual(self.waiting(), [])
        self.assertEqual(self.status()['state'], 'failure')


if __name__ == '__main__':
    unittest.main()
