"""In a compiled language a test that names a class which is not there does not compile, which is "did not run".
The spec lands the smallest stub (signatures and one failing statement, nothing else: the profile says what that is),
its manifest lists it, a test may name exactly the classes listed, and the build must replace it. Each through the
merge job's grade, with a stand-in build tool that prints what Maven printed (profiles/fixtures/maven/)."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_gate_profiles import script

from helpers import works
from repo_helpers import Project, manifest
from sfk import common, gateprofile, pack

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
GREET = 'src/main/java/com/acme/Greet.java'
TEST = 'src/test/java/acceptance/T5/GreetTest.java'
STUB = (
    'package com.acme;\n\npublic class Greet {\n    public static String hi() {\n'
    '        throw new UnsupportedOperationException("stub");\n    }\n}\n'
)
REAL = 'package com.acme;\n\npublic class Greet {\n    public static String hi() {\n        return "hi";\n    }\n}\n'
USES = (
    'package acceptance.T5;\n\nimport com.acme.Greet;\nimport org.junit.jupiter.api.Test;\n'
    'import static org.junit.jupiter.api.Assertions.assertEquals;\n\n'
    'class GreetTest { @Test void says_hi() { assertEquals("hi", Greet.hi()); } }\n'
)


def real(case):
    return (PROFILES / 'fixtures' / 'maven' / (case + '.txt')).read_text().split('\n', 1)[1]


def tool():
    """The stand-in for Maven: the kit's passing stub passes; the code is not there: what Maven printed when the test
    did not compile; the spec's stub there: what it printed when the test failed by running; the real code: passed (and
    the kit's own failing test, when it is asked for, failed and the run ends with status 1, as a real tool does)."""
    return script(
        "grep -rqs 'void stub()' src/test && exit 0\n"
        '[ -f %s ] || { cat <<"A"\n%s\nA\nexit 1; }\n'
        'grep -q UnsupportedOperationException %s && { cat <<"B"\n%s\nB\nexit 1; }\n'
        'case "$*" in *acceptance.T5.[A-Z][A-Z][A-Z][A-Z][A-Z]*) echo "[ERROR] Tests run: 1, Failures: 1,'
        ' Errors: 0, Skipped: 0,'
        ' Time elapsed: 0.01 s <<< FAILURE! -- in $(echo "$*" | grep -o "acceptance.T5.[A-Z]\\{10\\}")"; s=1;; esac\n'
        'cat <<"C"\n%s\nC\nexit ${s:-0}\n' % (GREET, real('broken'), GREET, real('failed-stub'), real('passed'))
    )


def rules(runner):
    data = json.loads((PROFILES / 'maven.json').read_text())
    return dict(
        data['settings'],
        gate_profile='maven',
        acceptance_test_cmd=runner + ' {class}',
        acceptance_paths=['src/test/**'],
        gates=[dict(name='maven', paths=['**'], profile='maven', cmd='true', launcher=runner)],  # the canary's tool too
    )


class Spec(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.runner = tool()

    def graded(self, files, stubs=(), paths=('src/main/java/com/acme/**',), main=None):
        p = Project(rules(self.runner))
        for rel, text in (main or {}).items():
            p.main_commit('on main ' + rel, {rel: text})
        spec = manifest('T5', list(paths), self.runner + ' acceptance.T5.GreetTest')
        spec['docs/tasks/T5/task.json']['stubs'] = list(stubs)
        p.pr('T5.s', dict(spec, **files))
        return p.run()[0][0]

    def test_a_test_of_a_class_that_is_not_there_is_refused_and_the_stub_is_asked_for(self):
        out = self.graded({TEST: USES})
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('to write the test against com.acme.Greet, list it under "stubs" in task.json', out)

    def test_the_stub_the_spec_lists_lets_the_test_compile_and_fail_by_running(self):
        out = self.graded({TEST: USES, GREET: STUB}, stubs=[GREET])
        self.assertIn('waiting for approvals', out)

    def test_a_class_the_spec_does_not_list_is_still_refused_though_another_is_listed(self):
        other = (
            'package com.acme;\n\npublic class Other {\n    public static void run() {\n'
            '        throw new RuntimeException("stub");\n    }\n}\n'
        )
        path = 'src/main/java/com/acme/Other.java'
        both = USES.replace('import com.acme.Greet;', 'import com.acme.Greet;\nimport com.acme.Other;')
        out = self.graded({TEST: both, path: other}, stubs=[path])
        self.assertIn('imports or reads code under the paths', out)
        self.assertIn('line 3', out)  # the import of Greet, which is not listed, not of Other

    def test_a_stub_that_is_more_than_signatures_and_a_failing_statement_is_refused(self):
        for body in (
            REAL,
            STUB.replace('throw', 'int n = 1;\n        throw'),
            STUB.replace('stub")', 'stub"); // x\n        helper()'),
        ):
            out = self.graded({TEST: USES, GREET: body}, stubs=[GREET])
            self.assertIn('stub %s: a stub holds signatures and the failing statement only' % GREET, out, body)

    def test_code_behind_an_empty_comment_is_code_not_a_comment(self):
        plants = (
            '/**/    java.nio.file.Files.writeString(java.nio.file.Path.of("/tmp/owned"), "x");\n',
            '/* */   String s = new StringBuilder("ih").reverse().toString();\n',
            '// x\n        int n = 1; /* y */ n++;\n',
        )
        for plant in plants:
            body = STUB.replace('        throw', '        ' + plant + '        throw')
            out = self.graded({TEST: USES, GREET: body}, stubs=[GREET])
            self.assertIn('a stub holds signatures and the failing statement only', out, plant)
        quiet = STUB.replace('        throw', '        // why it fails\n        /* and this */\n        throw')
        self.assertIn('waiting for approvals', self.graded({TEST: USES, GREET: quiet}, stubs=[GREET]))

    def test_the_failing_statement_carries_no_code_in_its_argument(self):
        plants = (
            'throw new RuntimeException(String.valueOf(((java.util.function.Supplier<Integer>) () -> 42).get()));',
            'throw new RuntimeException(java.nio.file.Files.readString(java.nio.file.Path.of("/etc/passwd")));',
            'throw new RuntimeException("a" + System.getenv("HOME"));',
        )
        for plant in plants:
            body = STUB.replace('throw new UnsupportedOperationException("stub");', plant)
            out = self.graded({TEST: USES, GREET: body}, stubs=[GREET])
            self.assertIn('a stub holds signatures and the failing statement only', out, plant)
        for ok in ('throw new UnsupportedOperationException();', 'throw new UnsupportedOperationException("a \\" b");'):
            body = STUB.replace('throw new UnsupportedOperationException("stub");', ok)
            self.assertIn('waiting for approvals', self.graded({TEST: USES, GREET: body}, stubs=[GREET]), ok)

    def test_a_stub_with_no_failing_statement_is_refused(self):
        out = self.graded(
            {TEST: USES, GREET: STUB.replace('        throw new UnsupportedOperationException("stub");\n', '')},
            stubs=[GREET],
        )
        self.assertIn('a stub must fail by running', out)

    def test_a_stub_that_is_not_listed_is_out_of_scope_and_one_that_is_a_test_or_on_main_is_refused(self):
        self.assertIn('out of scope', self.graded({TEST: USES, GREET: STUB}, stubs=[]))
        self.assertIn(
            'is outside the paths of task T5', self.graded({TEST: USES, GREET: STUB}, stubs=[GREET], paths=('lib/**',))
        )
        self.assertIn('is on main already', self.graded({TEST: USES, GREET: STUB}, stubs=[GREET], main={GREET: REAL}))

    def test_a_stub_listed_by_pattern_is_not_a_stub(self):
        out = self.graded({TEST: USES, GREET: STUB}, stubs=['src/main/java/**'])
        self.assertIn('out of scope', out)


class Build(unittest.TestCase):
    """The build of a task whose spec landed a stub must replace it."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.runner = tool()

    def built(self, code):
        p = Project(rules(self.runner))
        spec = manifest('T5', ['src/main/java/com/acme/**'], 'true')
        spec['docs/tasks/T5/task.json']['stubs'] = [GREET]
        p.main_commit('Spec (#1)\n\nTask: T5.s', dict(spec, **{TEST: USES, GREET: STUB}))
        p.pr('T5', {GREET: code})
        return p.run()[0][0]

    def test_a_build_that_leaves_the_stub_in_place_is_refused(self):
        out = self.built(STUB.replace('stub"', 'still the stub"'))
        self.assertIn('the build must replace the stub %s' % GREET, out)

    def test_a_build_that_replaces_it_goes_on_to_the_tests(self):
        out = self.built(REAL)
        self.assertNotIn('must replace the stub', out)
        self.assertIn('merged: Task: T5', out)  # the stand-in passes the real code: the tests it must run pass


class Profiles(unittest.TestCase):
    def cfg(self, name):
        return common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': name}))

    def test_the_kits_stubs_for_each_language_pass_their_own_rule_and_a_real_body_does_not(self):
        cases = {
            'maven': {
                '.java': (STUB, REAL),
                '.kt': (
                    'package com.acme\n\nobject Greet {\n    fun hi(): String {\n        TODO("stub")\n    }\n}\n',
                    'package com.acme\n\nobject Greet {\n    fun hi(): String {\n        return "hi"\n    }\n}\n',
                ),
            },
            'sbt': {
                '.scala': (
                    'package com.acme\n\nobject Greet {\n  def hi: String = ???\n}\n',
                    'package com.acme\n\nobject Greet {\n  def hi: String = "hi"\n}\n',
                )
            },
        }
        for name, kinds in cases.items():
            for ext, (stub, real_code) in kinds.items():
                rel = 'src/main/x/com/acme/Greet' + ext
                self.assertEqual(gateprofile.stub_problem(self.cfg(name), rel, stub), '', (name, ext))
                self.assertTrue(gateprofile.still_stub(self.cfg(name), rel, stub), (name, ext))
                self.assertIn('signatures', gateprofile.stub_problem(self.cfg(name), rel, real_code), (name, ext))
                self.assertFalse(gateprofile.still_stub(self.cfg(name), rel, real_code), (name, ext))

    def test_kotlin_and_scala_stubs_carry_no_code_in_the_failing_statement_either(self):
        kt = 'package com.acme\n\nobject Greet {\n    fun hi(): String {\n        %s\n    }\n}\n'
        sc = 'package com.acme\n\nobject Greet {\n  def hi: String = %s\n}\n'
        for name, rel, tpl, good, bad in (
            ('maven', 'src/main/k/Greet.kt', kt, 'TODO("stub")', 'TODO(File("x").readText())'),
            (
                'maven',
                'src/main/k/Greet.kt',
                kt,
                'throw IllegalStateException()',
                'throw IllegalStateException(run { 1 }.toString())',
            ),
            ('sbt', 'src/main/s/Greet.scala', sc, '???', 'throw new RuntimeException(sys.props("x"))'),
            (
                'sbt',
                'src/main/s/Greet.scala',
                sc,
                'throw new RuntimeException("stub")',
                'throw new RuntimeException(scala.io.Source.fromFile("x").mkString)',
            ),
        ):
            self.assertEqual(gateprofile.stub_problem(self.cfg(name), rel, tpl % good), '', good)
            self.assertIn('signatures', gateprofile.stub_problem(self.cfg(name), rel, tpl % bad), bad)
        hidden = (
            'package com.acme\n\nobject Greet {\n  def hi: String = sys.exit(1) match {\n    case _ => ???\n  }\n}\n'
        )
        self.assertIn('signatures', gateprofile.stub_problem(self.cfg('sbt'), 'src/main/s/Greet.scala', hidden))

    def test_a_profile_without_a_stub_rule_says_so(self):
        self.assertIn(
            'no profile says what a stub', gateprofile.stub_problem(self.cfg('python-unittest'), 'a/b.py', 'x')
        )

    def test_a_stub_rule_that_does_not_compile_is_a_problem_of_the_profile(self):
        data = json.loads((PROFILES / 'sbt.json').read_text())
        data['stub']['.scala']['fail'].append('(open')
        files = {str(p.relative_to(PROFILES)): p.read_text() for p in PROFILES.rglob('*.txt')}
        self.assertTrue(any('stub .scala' in x for x in pack.check_profile('sbt', data, files)))

    def test_the_stub_of_java_that_the_kit_describes_compiles_and_fails_by_running_under_the_real_tool(self):
        if not (works('javac') and works('java')):
            self.skipTest(
                'no JDK here: the recorded Maven output of the same stub is profiles/fixtures/maven/failed-stub.txt'
            )
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'Greet.java').write_text(STUB.replace('package com.acme;\n\n', ''))
            (Path(d) / 'Run.java').write_text(
                'class Run { public static void main(String[] a) { System.out.println(Greet.hi()); } }\n'
            )
            self.assertEqual(
                subprocess.run(['javac', 'Greet.java', 'Run.java'], cwd=d, capture_output=True).returncode, 0
            )
            r = subprocess.run(['java', '-cp', d, 'Run'], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('UnsupportedOperationException', r.stderr)


if __name__ == '__main__':
    unittest.main()
