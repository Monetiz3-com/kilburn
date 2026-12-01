"""Build files that a hostile project could write to make a reader stall: every pattern that reads one (sbt, Gradle,
Maven, npm and pnpm workspaces) finishes in time that grows with the size of the file. Each case is a shape that made a
pattern go back over its input, at a size where going back takes many seconds."""

import tempfile
import time
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from readers import buildtools, modules, sbt

LIMIT = 30  # seconds, a backstop against a hang: linear reading of a file this size takes hundredths, a square minutes

SBT = {  # name: (size, text of that size)
    'a name in a run of blank lines': (300000, lambda n: 'val a =' + '\n' * n + 'x'),
    'lines that are only blanks, then val': (150000, lambda n: ('\n   ') * n + 'val'),
    'in and a run of spaces': (600000, lambda n: 'lazy val a = project in' + ' ' * n + 'x'),
    'dependsOn and open parentheses': (600000, lambda n: 'lazy val a = project.dependsOn(' + '(a' * n),
    'a val and a run of dots and spaces': (600000, lambda n: 'lazy val a = project' + ' ' * n + '.' + ' ' * n),
}
FILES = {  # name: (file name, size, text)
    'gradle include in a run of blank lines': ('settings.gradle', 60000, lambda n: '\n' * n + 'x'),
    'workspaces opened over and over': ('package.json', 15000, lambda n: '"workspaces":[' * n),
    'pnpm dashes in blank lines': ('pnpm-workspace.yaml', 60000, lambda n: 'packages:' + '\n' * n + 'x'),
}


class HostileBuildFiles(unittest.TestCase):
    def took(self, run, text):
        start = time.monotonic()
        run(text)
        return time.monotonic() - start

    def test_the_sbt_readers_are_linear(self):
        for name, (n, make) in SBT.items():
            for reader in (modules.sbt, sbt.projects):
                self.assertLess(self.took(reader, make(n)), LIMIT, '%s: %s' % (reader.__module__, name))

    def test_the_gradle_and_workspace_readers_are_linear(self):
        for name, (fname, n, make) in FILES.items():
            folder = Path(tempfile.mkdtemp())
            (folder / fname).write_text(make(n))
            self.assertLess(self.took(buildtools.module_dirs, folder), LIMIT, name)

    def test_an_artifact_id_of_open_property_braces_is_read_in_linear_time(self):
        dep = '<project><artifactId>r</artifactId><dependencies><dependency><artifactId>%s</artifactId></dependency>'
        start = time.monotonic()
        modules.graph({'pom.xml': dep % ('${' * 600000), 'm/pom.xml': '<project><artifactId>x</artifactId></project>'})
        self.assertLess(time.monotonic() - start, LIMIT)

    def workspaces(self, text):
        folder = Path(tempfile.mkdtemp())
        (folder / 'package.json').write_text(text)
        for name in ('a', 'b'):
            (folder / 'pk' / name).mkdir(parents=True)
        return buildtools.module_dirs(folder)

    def test_only_the_top_levels_workspaces_count(self):
        both = {'pk/a', 'pk/b'}
        self.assertEqual(self.workspaces('{"scripts":{"workspaces":"echo"},"workspaces":["pk/*"]}'), both)
        self.assertEqual(self.workspaces('{"workspaces":{"packages":["pk/*"]}}'), both)
        self.assertEqual(self.workspaces('{"dependencies":{"workspaces":["pk/*"]}}'), set())
        self.assertEqual(self.workspaces('{"workspaces":"pk/*"}'), set())
        self.assertEqual(self.workspaces('["workspaces"]'), set())
        self.assertEqual(self.workspaces('{"workspaces":["pk/*"'), set())  # does not parse: none
        self.assertEqual(self.workspaces('[' * 100000), set())  # nested too deep to read: none

    def test_the_readers_still_read_the_usual_files(self):
        self.assertEqual(
            modules.sbt('lazy val a = project.dependsOn(b, (c % "test"))\nlazy val b = project\n'), {'a': ['b']}
        )
        self.assertEqual(sbt.projects('lazy val api = (project in file("modules/api"))'), [('api', 'modules/api')])
        folder = Path(tempfile.mkdtemp())
        (folder / 'package.json').write_text('{"workspaces": ["packages/*"]}')
        (folder / 'packages' / 'a').mkdir(parents=True)
        self.assertEqual(buildtools.module_dirs(folder), {'packages/a'})


if __name__ == '__main__':
    unittest.main()
