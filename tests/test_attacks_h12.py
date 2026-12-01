"""Done means working in staging, and the plan carries its own limits. A landed task is not counted done
until the version that holds it is verified in staging; the queue stops at a cap of landed-not-yet-shown-working tasks;
a wave's limits and measure are required by the plan check, enforced by the gate and shown by the report."""

import json
import os
import sys
import unittest
from unittest import mock

import test_release
from reporting import report_wave

from sfk import page, plan, queue, tasks


class Release(unittest.TestCase):
    _R = test_release.Release
    setUp, land, verified, main, stage, log_lines = _R.setUp, _R.land, _R.verified, _R.main, _R.stage, _R.log_lines

    def card(self, n):
        self.gh.add_issue(
            n, '## Goal\ng\n\n## Acceptance\n- a\n', labels=('factory', 'stage/done'), title='Card %d' % n
        )
        self.gh.issues_[n]['state'] = 'closed'

    def rows(self):
        self.main()
        landed = tasks.landed(self.root, 'refs/remotes/origin/main')
        return {r['n']: r for r in page.cards(self.root, self.cfg, self.gh, landed)}

    def test_a_landed_task_is_not_done_until_the_version_that_holds_it_is_verified_in_staging(self):
        self.card(1)
        sha = self.land('1')
        self.assertEqual(self.rows()[1]['stage'], 'landed')  # landed, not yet shown working
        self.assertIn('not yet shown working', self.rows()[1]['blocker'])
        self.assertEqual(self.stage(sha), 'verified')
        self.assertEqual(self.rows()[1]['stage'], 'done')

    def test_a_later_verified_version_shows_the_earlier_landing_working_and_a_failed_one_does_not(self):
        self.card(1)
        self.card(2)
        self.land('1')
        self.flag.unlink()  # staging fails from now on
        second = self.land('2')
        self.assertEqual(self.stage(second), 'failed')
        self.assertEqual({n: r['stage'] for n, r in self.rows().items()}, {1: 'landed', 2: 'landed'})
        self.flag.write_text('')
        third = self.land('3')
        self.assertEqual(self.stage(third), 'verified')  # it holds both earlier landings
        self.assertEqual({n: r['stage'] for n, r in self.rows().items()}, {1: 'done', 2: 'done'})

    def test_with_no_staging_command_a_landed_task_is_done_as_before(self):
        del self.cfg['staging_cmd']
        self.card(1)
        self.land('1')
        self.assertEqual(self.rows()[1]['stage'], 'done')

    def test_the_done_count_leaves_out_what_is_landed_and_not_shown_working(self):
        self.card(1)
        self.land('1')
        rows = list(self.rows().values())
        self.assertEqual(page.progress(self.root, self.cfg, rows)[:2], (0, 1))

    def test_the_queue_opens_nothing_while_more_tasks_than_the_cap_are_landed_and_not_shown_working(self):
        import json

        from test_page import commit

        self.cfg.update(landed_unshown_max=2, owner_items_max=50, parallel=9, accounts=dict(self.cfg['accounts']))
        commit(
            self.root,
            'docs/plan/wave-1.json',
            json.dumps(
                {
                    'tasks': [
                        {
                            'id': t,
                            'title': t,
                            'goal': 'g',
                            'acceptance': ['a'],
                            'paths': [
                                'src/%s/' % t,
                            ],
                            'risk': [],
                            'depends': [],
                        }
                        for t in ('a', 'b', 'c', 'd')
                    ]
                }
            ),
            1_700_000_100,
        )
        self.flag.unlink()
        for n in (1, 2, 3):
            self.card(n)
            self.land(str(n))
        os.environ['FACTORY_NOW'] = '2030-01-01T09:00:00Z'
        lines = queue.run(self.root, self.cfg, self.gh, out=lambda *_: None)
        self.assertTrue(
            any('landed and are not yet shown working' in x and 'opens nothing more' in x for x in lines), lines
        )
        self.assertEqual(len([i for i in self.gh.issues_.values() if 'Wave task:' in i['body']]), 0)


def a_wave(limits=None, measure=None):
    t = {'id': 'A', 'title': 'Do it', 'goal': 'g', 'acceptance': ['a'], 'paths': ['src/**'], 'risk': [], 'depends': []}
    return json.dumps(
        {'tasks': [t], **({'limits': limits} if limits else {}), **({'measure': measure} if measure else {})}
    )


# a [project] table after a string a loose reader would think went on, and a comment that looks like its end
HIDDEN = '[project]\nname = "x"\ndependencies = ["rich"]\n# """\n'


class WaveLimits(unittest.TestCase):
    """The gate refuses a change that breaks its wave's limits; the limits come from the wave file on main."""

    def project(self, limits):
        from test_mergejob import FEATURE, Project

        from repo_helpers import manifest

        files = dict(FEATURE, **{'docs/plan/wave-1.json': a_wave(limits)})
        files.update(
            manifest('5', ['src/**', 'requirements.txt', 'pyproject.toml'], 'true', kind='fix')
        )  # the task's rules, on main
        self.p = Project({'test_cmd': 'true'}, files=files)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p.gh.add_issue(5, 'x\n\nWave task: wave-1/A\n', labels=('factory',), title='Card 5')  # the queue's card

    def change(self, files):
        self.p.pr('5', files)
        return self.p.run()[0][0]

    def test_a_change_that_adds_a_package_beyond_the_wave_limit_is_refused(self):
        self.project({'new_files': 5, 'new_packages': 0})
        out = self.change({'src/a.py': 'x\n', 'requirements.txt': 'requests==2.0\n'})
        self.assertIn("out of its wave's limits", out)
        self.assertIn('adds 1 new outside packages (requests)', out)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_package_added_to_pyproject_dependencies_counts_too(self):
        self.project({'new_files': 5, 'new_packages': 0})
        toml = '[project]\nname = "x"\ndependencies = ["requests>=2", "rich"]\n'
        out = self.change({'src/a.py': 'x\n', 'pyproject.toml': toml})
        self.assertIn('adds 2 new outside packages (requests, rich)', out)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_pyproject_change_is_counted_the_same_with_no_toml_library(self):
        self.project({'new_files': 5, 'new_packages': 0})
        with mock.patch.dict(sys.modules, {'tomllib': None}):  # as on Python before 3.11
            out = self.change({'src/a.py': 'x\n', 'pyproject.toml': '[project]\ndependencies = ["rich>=1"]\n'})
        self.assertIn('adds 1 new outside packages (rich)', out)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_valid_pyproject_in_a_form_the_reader_does_not_know_is_refused_never_passed(self):
        forms = {
            'an inline table': '[project]\nname = "x"\noptional-dependencies = { dev = ["rich"] }\n',
            'a dotted key': 'project.dependencies = ["rich"]\n[tool.x]\na = 1\n',
            'the project as an inline table': 'project = { dependencies = ["rich"] }\n',
            'a header with an escape': '["pro\\u006aect"]\nname = "x"\ndependencies = ["rich"]\n',
            'a string with an escape': '[project]\ndependencies = ["ri\\u0063h"]\n',
            'a multi-line string as an entry': '[project]\ndependencies = [\n  """rich""",\n]\n',
            'an entry that is no string': '[project]\ndependencies = [rich]\n',
            'a list that is not closed': '[project]\ndependencies = ["rich"\n',
            'a dotted group key': '[project]\noptional-dependencies.dev = ["rich"]\n',
            'a string of four quotes ending': '[tool.x]\ny = """a""""\n' + HIDDEN,
            'a dependency list that is a string': '[project]\ndependencies = "rich"\n',
        }
        for name, text in forms.items():
            with self.subTest(name):
                self.project({'new_files': 5, 'new_packages': 0})
                out = self.change({'src/a.py': 'x\n', 'pyproject.toml': text})
                self.assertIn('the package limit cannot be checked', out)
                self.assertEqual(self.p.gh.merges, [])

    def test_a_form_the_reader_reads_exactly_is_counted_not_refused(self):
        forms = {
            'a quoted header': '["project"]\nname = "x"\ndependencies = ["rich"]\n',
            'a spaced header': '[ project ]\ndependencies = ["rich"]\n',
            'a string holding a quote, next to a plain one': '[project]\ndependencies = [\'"\', "rich"]\n',
            'a multi-line string in another key': '[project]\ndescription = """a\nb"""\ndependencies = ["rich"]\n',
            'a multi-line string whose content starts with a quote': '[tool.x]\ny = """"a"""\n' + HIDDEN,
            'two quotes of content at the start': '[tool.x]\ny = """"" a"""\n' + HIDDEN,
            'a marker with a quote': '[project]\ndependencies = ["rich; python_version<\'3.9\'"]\n',
        }
        for name, text in forms.items():
            with self.subTest(name):
                self.project({'new_files': 5, 'new_packages': 0})
                out = self.change({'src/a.py': 'x\n', 'pyproject.toml': text})
                self.assertIn('outside package', out)
                self.assertNotIn('cannot be checked', out)

    def test_a_plain_pyproject_with_other_tables_in_any_form_is_still_read(self):
        text = '[project]\nname = "x"\ndependencies = [\n  "rich>=1",  # a comment\n]\n["tool"."x"]\na = 1\n'
        self.project({'new_files': 5, 'new_packages': 0})
        out = self.change({'src/a.py': 'x\n', 'pyproject.toml': text})
        self.assertIn('adds 1 new outside packages (rich)', out)

    def test_a_dependency_file_that_cannot_be_parsed_is_refused_in_words(self):
        self.project({'new_files': 5, 'new_packages': 5})
        out = self.change({'src/a.py': 'x\n', 'pyproject.toml': '[project\ndependencies = ['})
        self.assertIn('pyproject.toml line 1 is not in a form this reader knows', out)
        self.assertIn('the package limit cannot be checked', out)
        self.assertEqual(self.p.gh.merges, [])

    def test_the_same_change_lands_when_the_wave_allows_the_package(self):
        self.project({'new_files': 5, 'new_packages': 1})
        self.assertIn('merged', self.change({'src/a.py': 'x\n', 'requirements.txt': 'requests==2.0\n'}))

    def test_a_package_already_there_is_not_new(self):
        self.project({'new_files': 5, 'new_packages': 0})
        self.p.main_commit('deps', {'requirements.txt': 'requests==1.0\n'})
        self.assertIn('merged', self.change({'src/a.py': 'x\n', 'requirements.txt': 'requests==2.0\n'}))

    def test_a_change_with_more_new_files_than_the_wave_allows_is_refused(self):
        self.project({'new_files': 1, 'new_packages': 3})
        out = self.change({'src/a.py': 'x\n', 'src/b.py': 'y\n'})
        self.assertIn('adds 2 new files, and its wave allows 1', out)

    def test_a_wave_without_limits_does_not_limit(self):
        self.project(None)
        self.assertIn('merged', self.change({'src/a.py': 'x\n', 'src/b.py': 'y\n', 'requirements.txt': 'z\n'}))


class PlanLimits(unittest.TestCase):
    """The plan check requires the limits and the measure of every wave after the first landing."""

    def setUp(self):
        import test_plan as tp

        from helpers import repo_with_origin
        from repo_helpers import commit_all, git_, write

        self.tmp, self.root = repo_with_origin()
        write(
            self.root,
            {
                'docs/plan/requirement.md': tp.REQUIREMENT,
                'docs/program/PRD.md': tp.PRD,
                'README.md': tp.README,
                'docs/plan/wave-1.json': tp.GOOD,
                'docs/plan/wave-2.json': tp.GOOD.replace('"wave": 1', '"wave": 2')
                .replace('"id": "A"', '"id": "C"')
                .replace('"id": "B"', '"id": "D"'),
            },
        )
        commit_all(self.root, 'plan')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.git_, self.commit_all = git_, commit_all

    def problems(self):
        return [p for p in plan.check(self.root, 'origin/main') if 'limits' in p or 'measure' in p]

    def land(self, task='1'):
        self.commit_all(self.root, 'a change\n\nTask: %s' % task)
        self.git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.git_(self.root, 'fetch', '-q', 'origin')

    def test_before_anything_has_landed_no_wave_needs_limits(self):
        self.assertEqual(self.problems(), [])

    def test_a_landed_plan_or_spec_is_not_a_landed_build(self):
        self.land('1.p')
        self.land('2.s')
        self.assertEqual(self.problems(), [])

    def test_once_something_has_landed_a_later_wave_without_limits_and_a_measure_is_refused_naming_the_file(self):
        self.land()
        got = self.problems()
        self.assertEqual(len(got), 2, got)
        self.assertTrue(all(g.startswith('docs/plan/wave-2.json:1:') for g in got))  # the first wave needs neither

    def test_a_later_wave_with_both_passes(self):
        import json as j

        self.land()
        path = self.root / 'docs/plan/wave-2.json'
        data = j.loads(path.read_text())
        data.update(
            limits={'new_files': 4, 'new_packages': 0},
            measure={'name': 'export seconds', 'command': 'echo 5', 'target': 'under 3'},
        )
        path.write_text(j.dumps(data))
        self.assertEqual(self.problems(), [])


class WaveMeasure(unittest.TestCase):
    """The wave report shows the measure before the wave's first landing and now."""

    def test_the_report_shows_the_measure_before_and_after(self):
        import copy

        from test_page import commit, land
        from test_report_wave import T0, Wave, task

        w = Wave('test_a_wave_with_a_live_task_is_open_and_says_which')
        w.setUp()
        self.addCleanup(w.doCleanups)
        commit(w.root, 'measure.txt', '10\n', T0 + 5)
        commit(
            w.root,
            'docs/plan/wave-1.json',
            json.dumps(
                {
                    'tasks': [task(i) for i in ('a', 'b', 'c')],
                    'measure': {'name': 'export seconds', 'command': 'cat measure.txt', 'target': 'under 8'},
                }
            ),
            T0 + 6,
        )
        w.card(1, 'a', created='2030-01-01T00:00:00Z')
        land(w.root, '1', when=1_893_456_000 + 5 * 3600)
        commit(w.root, 'measure.txt', '7\n', T0 + 20)
        got = w.report()['measure']
        self.assertEqual(
            (got['name'], got['before'], got['after'], got['target']), ('export seconds', 10.0, 7.0, 'under 8')
        )
        out = []
        report_wave.run(w.root, copy.deepcopy(w.cfg), w.gh, 1, out=out.append)
        self.assertTrue(any('before 10.0, after 7.0 (target under 8)' in x for x in out), out)


if __name__ == '__main__':
    unittest.main()
