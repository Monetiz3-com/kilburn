"""Java and Kotlin projects of the shape the large public ones have (scripts/codemap), found by measuring them at size.
Every test builds a real git project and goes through `factory map ...`."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo

SRC = 'core/src/main/java/org/acme/'


OUTER = 'package org.acme;\npublic class Outer { public static class Node { public enum Protocol { A } } }\n'
EXT = (
    'package org.acme\n\nfun <T : Any> runIt(x: T) = x\nfun String.shout() = this\nval LIMIT = 3\n'
    'class Impl { fun member() = 1 }\nprivate fun hidden() = 2\n'
)
USE = (
    'package org.acme.app\n\nimport org.acme.runIt\nimport org.acme.shout\nimport org.acme.LIMIT\n'
    'import org.acme.hidden\nfun go() = runIt(1)\n'
)


def project():
    r = Repo()
    app = 'app/src/main/java/org/acme/app/'
    r.commit(
        {
            'core/build.gradle': 'plugins { id "java" }\n',
            'app/build.gradle': 'plugins { id "java" }\n',
            SRC + 'build/Cache.java': 'package org.acme.build;\npublic sealed interface Cache permits Local {}\n',
            SRC + 'build/Local.java': 'package org.acme.build;\npublic final class Local implements Cache {}\n',
            app + 'Main.java': 'package org.acme.app;\nimport org.acme.build.Cache;\npublic class Main { Cache c; }\n',
            SRC + 'Outer.java': OUTER,
            app
            + 'Nested.java': 'package org.acme.app;\nimport org.acme.Outer.Node.Protocol;\npublic class Nested {}\n',
            'core/src/main/kotlin/org/acme/Ext.kt': EXT,
            'app/src/main/kotlin/org/acme/app/Use.kt': USE,
            SRC + 'Kinds.java': 'package org.acme;\n@FunctionalInterface\npublic non-sealed interface Open {}\n',
            SRC
            + 'Marker.java': 'package org.acme;\n@Retention(RetentionPolicy.RUNTIME)\npublic @interface Marker {}\n',
            'core/build/classes/Out.java': 'package out;\npublic class Out {}\n',  # real output: left out
        }
    )
    assert r.run('build')[0] == 0
    return r


class JavaShape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = project()
        cls.f = {f['path']: f for a in cls.r.map()['areas'] for f in cls.r.area(a['id'])['files']}

    def test_a_package_named_build_under_src_is_source_not_an_output_folder(self):
        self.assertNotIn('skipped', self.f[SRC + 'build/Cache.java'])
        self.assertEqual(self.f[SRC + 'build/Cache.java']['how'], 'rules')
        main = self.f['app/src/main/java/org/acme/app/Main.java']
        self.assertEqual({(i['to'], i['kind']) for i in main['imports']}, {(SRC + 'build/Cache.java', 'file')})

    def test_a_class_nested_two_deep_is_followed_to_its_file(self):
        nested = self.f['app/src/main/java/org/acme/app/Nested.java']
        self.assertEqual({(i['to'], i['kind']) for i in nested['imports']}, {(SRC + 'Outer.java', 'file')})

    def test_kotlin_top_level_functions_and_values_are_followed_to_their_file(self):
        use = self.f['app/src/main/kotlin/org/acme/app/Use.kt']
        got = {(i['to'], i['kind']) for i in use['imports']}
        self.assertIn(('core/src/main/kotlin/org/acme/Ext.kt', 'file'), got)
        self.assertEqual(len([g for g in got if g[1] == 'file']), 1)  # runIt, shout and LIMIT: one file
        self.assertIn(('org.acme.hidden', 'unresolved'), got)  # a private function is not importable

    def test_java_non_sealed_types_and_annotation_types_are_names_of_their_file(self):
        self.assertEqual([x['name'] for x in self.f[SRC + 'Kinds.java']['symbols']], ['Open'])
        self.assertEqual([x['name'] for x in self.f[SRC + 'Marker.java']['symbols']], ['Marker'])

    def test_a_build_folder_beside_the_sources_is_still_an_output_folder(self):
        index = (self.r.folder() / 'index.tsv').read_text()
        self.assertIn('core/build/classes/Out.java\t-\t-\tvendored', index)


if __name__ == '__main__':
    unittest.main()
