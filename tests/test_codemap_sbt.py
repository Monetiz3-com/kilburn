"""sbt builds, Scala tests, notebooks, worksheets and query files in the map (scripts/codemap). Every test
builds a real git project and goes through `factory map ...`."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo

SBT = (
    'ThisBuild / scalaVersion := "2.13.12"\n'
    'lazy val root = (project in file(".")).aggregate(core, api, util)\n'
    'lazy val core = (project in file("core"))\n'
    '  .settings(name := "core")\n'
    'lazy val api = project.dependsOn(core)\n'
    'lazy val util = Project("util", file("modules/util"))\n'
)


def sbt_project():
    r = Repo()
    pad = '// pad\n' * 300  # an area under 500 lines would be joined with its small neighbours
    r.commit(
        {
            'build.sbt': SBT,
            'project/plugins.sbt': 'addSbtPlugin("a" % "b" % "1")\n' + pad,
            'project/build.properties': 'sbt.version=1.9.7\n',
            'core/src/main/scala/p/Foo.scala': 'package p\nclass Foo\n' + pad,
            'core/src/test/scala/p/FooSuite.scala': 'package p\nclass FooSuite { new Foo }\n' + pad,
            'api/src/main/scala/q/Api.scala': 'package q\nclass Api\n' + pad,
            'api/src/it/scala/q/Flow.scala': 'package q\nobject Flow { new Api }\n' + pad,
            'modules/util/src/main/scala/u/U.scala': 'package u\nclass U\n' + pad,
            'modules/util/src/main/scala/u/Helper.scala': 'package u\nimport org.scalatest.funsuite.AnyFunSuite\n'
            'object Helper { new U }\n' + pad,
            'modules/util/src/main/scala/u/UnitSpecs.scala': 'package u\nclass UnitSpecs { new U }\n' + pad,
            'modules/util/src/main/scala/u/Plain.scala': 'package u\nclass Plain { new U }\n' + pad,
        }
    )
    return r


class Sbt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = sbt_project()
        assert cls.r.run('build')[0] == 0
        cls.areas = {a['id']: a for a in cls.r.map()['areas']}

    def test_each_sbt_sub_project_is_an_area_with_its_tests_inside_it(self):
        for aid in ('core', 'api', 'modules__util'):
            self.assertIn(aid, self.areas)
        core = self.r.area('core')
        self.assertEqual(
            {f['path'] for f in core['files']},
            {'core/src/main/scala/p/Foo.scala', 'core/src/test/scala/p/FooSuite.scala'},
        )
        self.assertTrue(self.areas['core']['has_tests'])

    def test_sbts_own_project_folder_is_an_area_of_its_own(self):
        paths = {f['path'] for f in self.r.area('project')['files']}
        self.assertEqual(paths, {'project/plugins.sbt', 'project/build.properties'})

    def test_a_scala_test_is_found_by_name_by_place_and_by_import(self):
        tests = {t['path'] for a in self.areas for t in self.r.area(a)['tests']}
        self.assertIn('core/src/test/scala/p/FooSuite.scala', tests)  # `*Suite` and src/test/scala
        self.assertIn('api/src/it/scala/q/Flow.scala', tests)  # src/it/scala, no name that says so
        self.assertIn('modules/util/src/main/scala/u/Helper.scala', tests)  # it imports scalatest, nothing else says so
        self.assertIn('modules/util/src/main/scala/u/UnitSpecs.scala', tests)  # `*Specs`
        self.assertNotIn('modules/util/src/main/scala/u/Plain.scala', tests)


def nb(cells, kernel='python', extra=None):
    meta = {'kernelspec': {'language': kernel, 'name': kernel}} if kernel else {}
    return json.dumps(dict({'nbformat': 4, 'metadata': meta, 'cells': cells}, **(extra or {})), indent=1)


def code(text, out=''):
    return {
        'cell_type': 'code',
        'source': text.splitlines(True),
        'outputs': [{'data': {'image/png': out}}] if out else [],
    }


def md(text):
    return {'cell_type': 'markdown', 'source': text.splitlines(True)}


class Notebooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        pad = '# pad\n' * 400
        cls.r.commit(
            {
                'a/pyproject.toml': '[project]\nname="a"\n',
                'a/util.py': 'def helper():\n    pass\n' + pad,
                'a/explore.ipynb': nb(
                    [
                        md('# Title\n\ntext\n'),
                        code('%matplotlib inline\nimport util\nimport os\n', out='A' * 50000),
                        code('def local():\n    return util.helper()\n'),
                        md('more\n'),
                    ]
                ),
                'a/spark.ipynb': nb([code('import org.acme.Thing\nobject Job { }\n')], kernel='scala'),
                'a/big.ipynb': nb([code('y = 2\\n', out='B' * 2000000)]),
                'a/odd.ipynb': '{not json',
                'a/nokernel.ipynb': nb([code('x = 1\n'), md('hi\n')], kernel=''),
                'a/scratch.sc': 'import $ivy.`org.x::y:1`\nval x = 1\n',
                'a/jobs/daily.hql': 'select 1;\n' * 10,
                'a/jobs/report.sql': 'select 2;\n' * 10,
                'a/build.sbt': 'name := "a"\n',
            }
        )
        assert cls.r.run('build')[0] == 0
        cls.m = cls.r.map()
        cls.files = {f['path']: f for a in cls.m['areas'] for f in cls.r.area(a['id'])['files']}

    def test_code_cells_are_code_in_the_kernels_language_and_markdown_cells_are_documents(self):
        f = self.files['a/explore.ipynb']
        self.assertEqual(f['lines'], 9)  # the cells, not the saved output (a line of 50,000 characters)
        self.assertEqual(f['kernel'], 'Python')
        py = self.m['totals']['languages']['Python']
        self.assertEqual(py['kind'], 'code')
        self.assertIn('Markdown', self.m['totals']['languages'])
        self.assertEqual(self.m['totals']['languages']['Markdown']['kind'], 'doc')
        t = self.m['totals']
        self.assertEqual(t['doc_lines'], 4 + 1)  # the markdown cells of explore and of nokernel
        self.assertEqual(
            t['code_lines'], 5 + 2 + 1 + 402 + 2 + 10 + 10 + 1 + 1 + 1
        )  # cells; util.py, .sc, .hql, .sql, .sbt, odd

    def test_the_code_cells_of_a_python_notebook_are_read_and_its_imports_followed(self):
        f = self.files['a/explore.ipynb']
        self.assertEqual(f['how'], 'parser')
        self.assertEqual([s['name'] for s in f['symbols']], ['local'])
        self.assertEqual({(i['to'], i['kind']) for i in f['imports']}, {('a/util.py', 'file'), ('os', 'external')})

    def test_a_scala_notebook_is_read_as_scala(self):
        f = self.files['a/spark.ipynb']
        self.assertEqual(f['kernel'], 'Scala')
        self.assertEqual([s['name'] for s in f['symbols']], ['Job'])

    def test_a_notebook_that_is_not_json_or_has_no_kernel_never_crashes(self):
        self.assertIn('error', self.files['a/odd.ipynb'])
        self.assertEqual(self.files['a/nokernel.ipynb']['lines'], 2)
        self.assertNotIn('skipped', self.files['a/big.ipynb'])  # two million characters of saved output: still read
        self.assertEqual(self.files['a/big.ipynb']['lines'], 1)
        self.assertNotIn('skipped', self.files['a/explore.ipynb'])  # a line of saved output is not "minified code"

    def test_worksheets_sbt_files_and_query_files_are_classed_as_what_they_are(self):
        self.assertEqual(self.files['a/scratch.sc']['lang'], 'Scala worksheet')
        self.assertEqual(self.files['a/build.sbt']['lang'], 'sbt')
        self.assertEqual(self.files['a/jobs/daily.hql']['lang'], 'HiveQL')
        self.assertEqual(self.files['a/jobs/report.sql']['lang'], 'SQL')
        for lang in ('Scala worksheet', 'sbt', 'HiveQL', 'SQL'):
            self.assertEqual(self.m['totals']['languages'][lang]['kind'], 'code')
        self.assertEqual(
            {(i['to'], i['kind']) for i in self.files['a/scratch.sc']['imports']}, {('$ivy.org.x::y:1', 'external')}
        )


if __name__ == '__main__':
    unittest.main()
