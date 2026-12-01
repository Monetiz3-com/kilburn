"""The gate's language rule: a path that begins with a wildcard and names a language is judged by it, case does not
hide a root, a file that is not the language's is not its code, and an empty list is said properly."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import common, gateprofile

PY_TEST = ['tests/acceptance/test_x.py']


def problem(paths, added=PY_TEST, held=(), profile='sbt'):
    return gateprofile.language_problem(
        {'gate_profile': profile, '_profiles': common.gate_profiles()}, added, paths, held
    )


class TheLanguageRule(unittest.TestCase):
    def test_a_path_that_begins_with_a_wildcard_is_judged_by_its_extension(self):
        for path in ('**/Foo.scala', '*.scala', '**/deep/Foo.SCALA'):
            self.assertIn('none of its acceptance tests is a test that the', problem([path]), path)
        self.assertEqual(problem(['**/Foo.scala'], added=['src/test/scala/FooSpec.scala']), '')  # a test it reads
        self.assertIn('java', problem(['**/Foo.java'], profile='maven'))

    def test_a_wildcard_path_that_names_no_language_is_the_cannot_tell_refusal(self):
        for path in ('**/*', '*', '**/*.{scala,java}'):
            self.assertIn('cannot tell what language', problem([path]), path)
        self.assertEqual(problem(['**/*.py']), '')  # a language no profile with roots reads: not troubled

    def test_a_root_is_found_without_regard_to_case(self):
        self.assertIn('none of its acceptance tests', problem(['SRC/MAIN/JAVA/Foo.java'], profile='maven'))
        self.assertIn('none of its acceptance tests', problem(['Src/Main/Scala/**']))

    def test_a_file_under_a_folder_of_that_name_that_is_not_code_is_not_judged_as_code(self):
        self.assertEqual(problem(['docs/src/main/java/-notes.md'], profile='maven'), '')
        self.assertEqual(problem(['src/main/java/README.md'], profile='maven'), '')
        self.assertIn('none of its acceptance tests', problem(['docs/src/main/java/Foo.java'], profile='maven'))

    def test_a_brace_group_or_a_wildcard_inside_the_roots_path_names_its_language_by_its_extension(self):
        for path in ('{src,lib}/**/*.java', 'src/main/*/Foo.java', 'src/*/java/Foo.java', '**/{a,b}/Foo.JAVA'):
            self.assertIn('none of its acceptance tests', problem([path], profile='maven'), path)
        self.assertEqual(problem(['{src,lib}/**/*.java'], added=['src/test/java/FooTest.java'], profile='maven'), '')
        self.assertEqual(problem(['{src,lib}/**/*.py'], profile='maven'), '')  # a language no profile with roots reads
        self.assertIn('cannot tell what language', problem(['{src,lib}/**/*'], profile='maven'))
        self.assertIn('cannot tell what language', problem(['src/*/x/*.{java,kt}'], profile='maven'))

    def test_a_brace_group_alone_is_a_pattern_and_a_profile_with_no_roots_reads_no_pattern(self):
        self.assertIn('none of its acceptance tests', problem(['{a,b}/Foo.java'], profile='maven'))
        no_roots = {'suffixes': ['.java'], 'source_roots': []}  # a profile with no source roots has no code to judge
        self.assertFalse(gateprofile.in_roots(no_roots, ['**/Foo.java', '{a,b}/Foo.java', 'src/*/Foo.java']))

    def test_an_empty_list_is_said_properly(self):
        said = problem([])
        self.assertIn('the task names no path', said)
        self.assertNotIn('under  is', said)


if __name__ == '__main__':
    unittest.main()
