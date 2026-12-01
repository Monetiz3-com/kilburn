"""The rule that an acceptance test may not load the code it judges holds for JVM languages by the
profile's own import form; a test file no profile reads is refused (never read as a shell script); the judge must be
shown a test in the language of the code it judges; and the swap-a-test-for-a-passing-stub check is made for every
language, said aloud where it cannot be made. Each through the merge job's grade, with a stand-in build tool that prints
what the real one printed."""

import json
import os
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_gate_profiles import script

from repo_helpers import Project, manifest
from sfk import common, gateprofile

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'

FAIL_JAVA = 'class GreetTest { @Test void x() { org.junit.jupiter.api.Assertions.fail(); } }\n'
WRAPPER = (  # a script in another language that only starts the build tool
    'import subprocess\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_sbt(self):\n'
    '        self.assertEqual(subprocess.call(["sbt", "test"]), 0)\n'
)


def real(name, case):
    return (PROFILES / 'fixtures' / name / (case + '.txt')).read_text().split('\n', 1)[1]


STUB_AT = (
    r"""grep -rqs 'test("stub")\|void stub()\|fun stub()' src/test && exit 0"""  # the kit's passing stub is in place
)


class Jvm(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def graded(self, profile, test_path, text, paths, accept_args='acceptance.T5.GreetSpec', extra=None, rules=None):
        """The grade of a spec whose one acceptance test is `text`, the build tool a stand-in that passes the kit's
        stub and otherwise prints what the real tool printed when a test failed by running."""
        data = json.loads((PROFILES / (profile + '.json')).read_text())
        runner = script('%s\ncat <<"EOF"\n%s\nEOF\nexit 1' % (STUB_AT, real(profile, 'failed')))
        settings = dict(data['settings'], acceptance_test_cmd=runner + ' {class}', acceptance_paths=['src/test/**'])
        p = Project(dict(settings, gate_profile=profile, **{}) | (rules or {}))
        for rel, body in (extra or {}).items():
            p.main_commit('add ' + rel, {rel: body})
        spec = manifest('T5', paths, runner + ' ' + accept_args)
        p.pr('T5.s', dict(spec, **{test_path: text}))
        return p.run()[0][0]

    SCALA = 'src/test/scala/acceptance/T5/GreetSpec.scala'
    JAVA = 'src/test/java/acceptance/T5/GreetTest.java'
    SCALA_PATHS = ['src/main/scala/com/acme/**']

    def scala(self, body, package='acceptance.T5', **kw):
        text = 'package %s\n\n%s\nclass GreetSpec extends AnyFunSuite { test("x") { fail() } }\n' % (package, body)
        return self.graded('sbt', self.SCALA, text, kw.pop('paths', self.SCALA_PATHS), **kw)

    def test_a_scala_test_that_drives_the_product_from_outside_is_accepted(self):
        out = self.scala('import org.scalatest.funsuite.AnyFunSuite\nimport scala.sys.process._')
        self.assertIn('waiting for approvals', out)

    def test_a_scala_test_that_loads_the_class_its_build_writes_is_refused_with_its_line(self):
        for body, line in (
            ('import org.scalatest.funsuite.AnyFunSuite\nimport com.acme.Greet', 4),
            ('import org.scalatest.funsuite.AnyFunSuite\nimport com.acme.{Other, Greet => G}', 4),
            ('import org.scalatest.funsuite.AnyFunSuite\nimport com.acme._', 4),
            ('import org.scalatest.funsuite.AnyFunSuite\nimport com.acme.{\n  Other,\n  Greet\n}', 4),
            ('import org.scalatest.funsuite.AnyFunSuite\nval h = com.acme.Greet.hi', 4),
            (
                'import org.scalatest.funsuite.AnyFunSuite\nval s = fromFile("src/main/scala/com/acme/Greet.scala")',
                4,
            ),
        ):
            out = self.scala(body)
            self.assertIn('imports or reads code under the paths of task T5', out, body)
            self.assertIn('line %d' % line, out, body)

    def test_a_scala_test_in_the_package_of_the_code_it_judges_is_refused_whether_or_not_it_names_it(self):
        out = self.scala(
            'import org.scalatest.funsuite.AnyFunSuite\nobject Use { val h = Greet.hi }', package='com.acme'
        )
        self.assertIn('imports or reads code under the paths', out)
        file_only = ['src/main/scala/com/acme/Greet.scala']
        quiet = self.scala('import org.scalatest.funsuite.AnyFunSuite', package='com.acme', paths=file_only)
        self.assertIn('imports or reads code under the paths', quiet)  # a name there reaches it without an import

    def test_the_plain_forms_that_reach_the_class_are_refused(self):
        """Chained package clauses, a relative name from a parent package, `_root_`, backticks, spaces, a comment inside
        a name, a unicode escape: each is the same name to the compiler."""
        scalatest = 'import org.scalatest.funsuite.AnyFunSuite\n'
        scala = {
            'chained package clauses': ('com.acme', None, ''),
            'a parent package and a relative name': ('com', None, 'object Use { val h = acme.Greet.hi }\n'),
            '_root_': ('acceptance.T5', 'import _root_.com.acme.Greet\n', ''),
            'backticks': ('acceptance.T5', 'import com.`acme`.Greet\n', ''),
            'spaces': ('acceptance.T5', 'import com . acme . Greet\n', ''),
            'a comment inside': ('acceptance.T5', 'import com.acme./*x*/Greet\n', ''),
            'a unicode escape': ('acceptance.T5', 'import com.acme.Gr\\u0065et\n', ''),
        }
        for what, (package, imp, more) in scala.items():
            with self.subTest(what):
                head = 'package com\npackage acme' if what == 'chained package clauses' else 'package ' + package
                text = '%s\n\n%s%s%sclass GreetSpec extends AnyFunSuite { test("x") { fail() } }\n'
                text = text % (head, scalatest, imp or '', more)
                out = self.graded('sbt', self.SCALA, text, ['src/main/scala/com/acme/Greet.scala'])
                self.assertIn('imports or reads code under the paths of task T5', out)

    def test_the_plain_forms_in_java_are_refused_too(self):
        tail = 'import org.junit.jupiter.api.Test;\n' + FAIL_JAVA
        java = {
            'the same package, the path naming the file': 'package com.acme;\n\n' + tail,
            'spaces': 'package acceptance.T5;\n\nimport   com . acme . Greet ;\n' + tail,
            'a comment inside': 'package acceptance.T5;\n\nimport com.acme./*x*/Greet;\n' + tail,
            'a unicode escape': 'package acceptance.T5;\n\nimport com.acme.Gr\\u0065et;\n' + tail,
            'a unicode escape with more than one u': 'package acceptance.T5;\n\nimport com.acme.Gr\\uu0065et;\n' + tail,
        }
        for what, text in java.items():
            with self.subTest(what):
                out = self.graded(
                    'maven', self.JAVA, text, ['src/main/java/com/acme/Greet.java'], 'acceptance.T5.GreetTest'
                )
                self.assertIn('imports or reads code under the paths of task T5', out)

    def test_a_name_in_a_comment_or_another_package_is_not_a_load(self):
        text = 'package acceptance.T5\n\n// import com.acme.Greet\n/* com.acme.Greet */\n'
        text += 'import org.scalatest.funsuite.AnyFunSuite\n'
        text += 'class GreetSpec extends AnyFunSuite { test("x") { fail() } }\n'
        out = self.graded('sbt', self.SCALA, text, self.SCALA_PATHS)
        self.assertIn('waiting for approvals', out)

    def test_a_scala_import_of_something_else_is_accepted(self):
        out = self.scala('import org.scalatest.funsuite.AnyFunSuite\nimport com.other.Greet\nimport com.acmeish.X')
        self.assertIn('waiting for approvals', out)

    def test_a_java_test_that_loads_the_class_its_build_writes_is_refused(self):
        for imp in ('import com.acme.Greet;', 'import static com.acme.Greet.hi;', 'import com.acme.*;'):
            text = 'package acceptance.T5;\n\n%s\nimport org.junit.jupiter.api.Test;\n' % imp + FAIL_JAVA
            out = self.graded(
                'maven', self.JAVA, text, ['src/main/java/com/acme/Greet.java'], 'acceptance.T5.GreetTest'
            )
            self.assertIn('imports or reads code under the paths of task T5', out, imp)
            self.assertIn('line 3', out, imp)

    def test_a_java_test_that_does_not_load_it_is_accepted_and_the_stub_is_run_in_its_place(self):
        text = 'package acceptance.T5;\n\nimport org.junit.jupiter.api.Test;\n' + FAIL_JAVA
        out = self.graded('maven', self.JAVA, text, ['src/main/java/com/acme/Greet.java'], 'acceptance.T5.GreetTest')
        self.assertIn('waiting for approvals', out)

    def test_a_test_file_no_profile_reads_is_refused_with_the_words_and_never_read_as_shell(self):
        runner = script('echo hi\nexit 1')
        p = Project({'acceptance_tests': ['tests/acceptance/**/*.xyz'], 'acceptance_test_cmd': runner + ' {path}'})
        spec = manifest('T5', ['src/**'], runner + ' x')
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/greet.xyz': 'echo no\n'}))
        out = p.run()[0][0]
        self.assertIn("the factory has no test runner for .xyz files; add one in the project's pack", out)

    def test_a_python_script_that_only_starts_the_build_tool_is_not_a_test_of_scala_code(self):
        runner = script('cat <<"EOF"\n%s\nEOF\nexit 1' % real('python-unittest', 'failed'))
        p = Project({'acceptance_tests': ['tests/acceptance/**/test_*.py'], 'acceptance_test_cmd': runner + ' {path}'})
        spec = manifest('T5', ['src/main/scala/com/acme/**'], runner + ' tests/acceptance/T5/test_sbt.py')
        wrapper = WRAPPER
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_sbt.py': wrapper}))
        out = p.run()[0][0]
        self.assertIn('a script in another language that starts the build tool is not a test', out)
        self.assertIn('sbt profile reads', out)

    def wrapper_graded(self, paths, main, profile='sbt'):
        """The grade of a spec whose one acceptance test is a Python script that only starts the build tool."""
        runner = script('cat <<"EOF"\n%s\nEOF\nexit 1' % real('python-unittest', 'failed'))
        rules = {'acceptance_tests': ['tests/acceptance/**/test_*.py'], 'acceptance_test_cmd': runner + ' {path}'}
        p = Project(dict(rules, gate_profile=profile))
        for rel, body in main.items():
            p.main_commit('add ' + rel, {rel: body})
        spec = manifest('T5', paths, runner + ' tests/acceptance/T5/test_sbt.py')
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_sbt.py': WRAPPER}))
        return p.run()[0][0]

    ROOT = 'modules/risk-rules/src/main/'

    def test_a_folder_or_a_pattern_is_read_by_the_files_it_holds_not_only_by_a_path_with_a_source_root(self):
        scala = {self.ROOT + 'scala/com/acme/Risk.scala': 'package com.acme\nobject Risk\n'}
        for paths in (['modules/risk-rules/'], ['modules/risk-rules/**'], ['modules/**/Risk.scala']):
            with self.subTest(paths):
                out = self.wrapper_graded(paths, scala)
                self.assertIn('a script in another language that starts the build tool is not a test', out)
                self.assertIn('the sbt profile reads', out)

    def test_a_task_whose_paths_are_the_whole_source_root_still_refuses_a_test_that_loads_the_classes_it_holds(self):
        held = {'src/main/scala/com/acme/Greet.scala': 'package com.acme\nobject Greet { def hi = "hi" }\n'}
        for paths in (['src/main/scala/**'], ['src/main/scala/'], ['src/**']):
            with self.subTest(paths):
                out = self.scala(
                    'import org.scalatest.funsuite.AnyFunSuite\nimport com.acme.Greet', paths=paths, extra=held
                )
                self.assertIn('imports or reads code under the paths of task T5', out)
        clean = self.scala('import org.scalatest.funsuite.AnyFunSuite', paths=['src/main/scala/**'], extra=held)
        self.assertIn('waiting for approvals', clean)

    def test_a_folder_that_holds_two_languages_needs_a_test_in_each(self):
        both = {
            self.ROOT + 'scala/com/acme/Risk.scala': 'package com.acme\nobject Risk\n',
            self.ROOT + 'java/com/acme/Rules.java': 'package com.acme;\npublic class Rules {}\n',
        }
        out = self.wrapper_graded(['modules/risk-rules/'], both)
        self.assertIn('none of its acceptance tests is a test that the', out)  # a language without a test of its own
        scala_test = (
            'package acceptance.T5\n\nimport org.scalatest.funsuite.AnyFunSuite\nclass GreetSpec extends AnyFunSuite\n'
        )
        out = self.graded('sbt', self.SCALA, scala_test, ['modules/risk-rules/'], extra=both)
        self.assertIn('the task changes code under src/main/java/, src/main/kotlin/', out)

    def test_where_the_kit_cannot_tell_what_a_path_holds_it_says_so_and_a_python_project_is_not_troubled(self):
        out = self.wrapper_graded(['modules/new/'], {})
        self.assertIn('cannot tell what language the code under modules/new/ is: it holds no file yet', out)
        quiet = self.wrapper_graded(['modules/new/'], {}, profile='python-unittest')
        self.assertNotIn('cannot tell', quiet)
        named = self.wrapper_graded(['modules/new/Run.py'], {})  # a file with an ending tells its language
        self.assertNotIn('cannot tell', named)
        python_only = self.wrapper_graded(['jobs/'], {'jobs/run.py': 'print(1)\n'})
        self.assertNotIn('cannot tell', python_only)
        self.assertNotIn('is not a test that', python_only)

    def test_a_judge_that_cannot_be_checked_for_a_kind_of_file_is_refused_not_skipped(self):
        text = (
            'package acceptance.T5\n\nimport org.scalatest.funsuite.AnyFunSuite\nclass GreetSpec extends AnyFunSuite\n'
        )
        with mock.patch.object(gateprofile, 'passing_test', return_value=None):  # a profile with none for this file
            out = self.graded('sbt', self.SCALA, text, self.SCALA_PATHS)
        self.assertIn('cannot be checked against %s' % self.SCALA, out)
        self.assertIn('no passing_test', out)

    def test_the_passing_test_is_made_for_the_class_and_package_of_the_file(self):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': 'sbt'}))
        text = gateprofile.passing_test(cfg, 'src/test/scala/acceptance/T5/GreetSpec.scala')
        self.assertIn('class GreetSpec extends AnyFunSuite', text)
        self.assertIn('package acceptance.T5', text)
        bare = gateprofile.passing_test(cfg, 'src/test/scala/GreetSpec.scala')  # the default package: no package line
        self.assertNotIn('package', bare)
        self.assertTrue(bare.startswith('import'))

    def test_every_language_of_the_kit_has_a_passing_test_for_each_of_its_files(self):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({}))
        for name, data in cfg['_profiles'].items():
            for ext in data['suffixes']:
                text = gateprofile.passing_test(dict(cfg, gate_profile=name), 'a/b/c' + ext)
                self.assertTrue(text, (name, ext))
                self.assertNotIn('{package}', text)
                self.assertNotIn('{name}', text)


if __name__ == '__main__':
    unittest.main()
