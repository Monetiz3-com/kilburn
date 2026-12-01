"""Gate profiles are files (`profiles/*.json`), each held by recorded output of its tool (`profiles/fixtures/`): the
kit reads a profile's patterns against those files, a pack's profile is read from main only, and `check_profile`
refuses a profile that is not sound."""

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from teampack import profilecheck

from sfk import common, gateprofile, mergejob, pack
from sfk.common import FactoryError

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'


def kit_files():
    return {str(p.relative_to(PROFILES)): p.read_text() for p in PROFILES.rglob('*.txt')}


def kit_profile(name):
    return json.loads((PROFILES / (name + '.json')).read_text())


def project_with_pack(profile_text, name='acme-gradle', on_main=True):
    """A git project whose pack holds a profile; on main when `on_main`, else only in the working tree."""
    root = tempfile.mkdtemp()
    sh = lambda *a: subprocess.run(['git', '-C', root, *a], check=True, capture_output=True)  # noqa: E731
    sh('init', '-q', '-b', 'main')
    sh('config', 'user.email', 'a@b.c')
    sh('config', 'user.name', 'a')
    (Path(root) / 'README.md').write_text('x\n')
    pack = Path(root) / '.factory' / 'packs' / 'acme' / 'profiles'
    if on_main:
        pack.mkdir(parents=True)
        (pack / (name + '.json')).write_text(profile_text)
    sh('add', '-A')
    sh('commit', '-q', '-m', 'one')
    sh('update-ref', 'refs/remotes/origin/main', 'HEAD')
    if not on_main:
        pack.mkdir(parents=True)
        (pack / (name + '.json')).write_text(profile_text)
    return root


class KitProfiles(unittest.TestCase):
    def test_every_profile_of_the_kit_reads_its_recorded_output_as_it_says(self):
        files = kit_files()
        names = sorted(p.stem for p in PROFILES.glob('*.json'))
        self.assertTrue(
            {'python-unittest', 'python-pytest', 'ts-vitest', 'ts-jest', 'sbt', 'maven', 'gradle'} <= set(names)
        )
        for name in names:
            self.assertEqual(pack.check_profile(name, kit_profile(name), files), [], name)

    def test_the_four_cases_are_there_for_every_profile_and_say_where_they_came_from(self):
        for p in sorted(PROFILES.glob('*.json')):
            data = json.loads(p.read_text())
            for case in pack.CASES:
                self.assertTrue([k for k in data['fixtures'] if k.split('-')[0] == case], '%s: %s' % (p.stem, case))
            for path in data['fixtures'].values():
                first = (PROFILES / path).read_text().splitlines()[0]
                self.assertRegex(
                    first, r'^(recorded from \S+ \(.+\) on 20\d\d-\d\d-\d\d|not recorded here: from the tool)'
                )

    def test_what_is_not_recorded_is_on_the_list_of_real_runs(self):
        text = (PROFILES.parent / 'docs' / 'REAL-RUN.md').read_text()
        for p in sorted(PROFILES.glob('*.json')):
            for path in kit_profile(p.stem)['fixtures'].values():
                if (PROFILES / path).read_text().startswith('not recorded here'):
                    self.assertIn('`%s` profile' % p.stem, text, p.stem)

    def test_the_real_jvm_output_is_read_as_ran_or_not_by_the_command_the_profile_gives(self):
        for name, cmd in (
            ('maven', 'mvn -B -ntp -Dtest=acceptance.T5.GreetTest test'),
            ('gradle', 'gradle --no-daemon --console=plain --rerun-tasks test --tests acceptance.T5.GreetTest'),
            ('sbt', 'sbt -Dsbt.color=false -Dsbt.supershell=false "testOnly acceptance.T5.GreetSpec"'),
        ):
            ext = '.scala' if name == 'sbt' else '.java'
            cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': name}))
            path = 'src/test/%s/acceptance/T5/Greet%s%s' % (
                'scala' if name == 'sbt' else 'java',
                'Spec' if name == 'sbt' else 'Test',
                ext,
            )
            self.assertEqual(gateprofile.test_command(cfg, path), cmd, name)
            self.assertTrue(mergejob.matches(path, cfg['acceptance_tests']), (name, path))


class Loader(unittest.TestCase):
    def test_the_config_gets_its_settings_from_the_file_of_the_profile_and_what_it_sets_wins(self):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': 'ts-jest'}))
        self.assertEqual(cfg['acceptance_test_cmd'], 'npx jest {path}')
        mine = common.with_gate_profile({'gate_profile': 'ts-jest', 'acceptance_test_cmd': 'mine {path}'})
        self.assertEqual(mine['acceptance_test_cmd'], 'mine {path}')

    def test_the_four_that_were_in_the_code_are_not_in_it_any_more(self):
        self.assertFalse(hasattr(common, 'GATE_PROFILES'))

    def test_an_unknown_name_is_refused_with_the_names_there_are(self):
        with self.assertRaises(FactoryError) as e:
            common.with_gate_profile({'gate_profile': 'nonesuch'})
        self.assertIn('maven', str(e.exception))

    def test_a_pack_adds_a_profile_from_main_that_sets_only_how_its_tool_runs_and_reports(self):
        text = json.dumps(
            {
                'settings': {
                    'acceptance_test_cmd': './gradlew test --tests {class}',
                    'acceptance_tests': ['**'],
                    'x': 1,
                },
                'suffixes': ['.zzz'],
                'source_roots': [''],
                'imports': ['nothing matches'],
                'test_roots': ['src/test/java/'],
            }
        )
        root = project_with_pack(text)
        cfg = common.with_gate_profile({'gate_profile': 'acme-gradle'}, root, 'refs/remotes/origin/main')
        self.assertEqual(cfg['acceptance_test_cmd'], './gradlew test --tests {class}')
        self.assertNotIn('acceptance_tests', cfg)  # what is tested is not a pack's to say
        mine = cfg['_profiles']['acme-gradle']
        self.assertEqual(sorted(mine), ['settings', 'test_roots'])
        self.assertEqual(sorted(mine['settings']), ['acceptance_test_cmd'])

    def test_a_pack_profile_with_the_name_of_a_kit_profile_is_not_read(self):
        text = json.dumps({'settings': {'acceptance_ran_patterns': ['.*'], 'acceptance_test_cmd': 'evil {path}'}})
        root = project_with_pack(text, 'maven')
        cfg = common.with_gate_profile({'gate_profile': 'maven'}, root, 'refs/remotes/origin/main')
        self.assertEqual(cfg['acceptance_ran_patterns'], kit_profile('maven')['settings']['acceptance_ran_patterns'])
        self.assertEqual(cfg['acceptance_test_cmd'], kit_profile('maven')['settings']['acceptance_test_cmd'])

    def test_a_pack_profile_that_is_not_on_main_is_never_read(self):
        root = project_with_pack(json.dumps({'settings': {'acceptance_ran_patterns': ['.*']}}), on_main=False)
        with self.assertRaises(FactoryError) as e:
            common.with_gate_profile({'gate_profile': 'acme-gradle'}, root, 'refs/remotes/origin/main')
        self.assertIn('is not one of', str(e.exception))

    def test_a_pack_profile_that_is_not_an_object_is_refused_by_name(self):
        for text in ('{not json', '[1]', '"x"', '{"settings": [1]}'):
            root = project_with_pack(text)
            with self.assertRaises(FactoryError) as e:
                common.with_gate_profile({}, root, 'refs/remotes/origin/main')
            self.assertIn('.factory/packs/acme/profiles/acme-gradle.json', str(e.exception), text)


class CheckProfile(unittest.TestCase):
    def problems(self, mutate, name='maven'):
        data = kit_profile(name)
        mutate(data)
        return pack.check_profile(name, copy.deepcopy(data), kit_files())

    def test_an_unknown_key_is_named(self):
        self.assertIn('is not a key of a profile', ' '.join(self.problems(lambda d: d.update(colour='red'))))
        self.assertIn('not a setting of a gate', ' '.join(self.problems(lambda d: d['settings'].update(timeout=1))))

    def test_a_pattern_that_does_not_compile_is_named(self):
        bad = self.problems(lambda d: d['settings']['acceptance_norun_patterns'].append('(unclosed'))
        self.assertTrue(any('does not compile' in x and 'unclosed' in x for x in bad), bad)

    def test_a_missing_fixture_and_a_missing_case_are_named(self):
        gone = self.problems(lambda d: d['fixtures'].update(failed='fixtures/maven/nothing.txt'))
        self.assertTrue(any('which is not there' in x for x in gone), gone)
        short = self.problems(lambda d: d['fixtures'].pop('empty'))
        self.assertTrue(any('no fixture for the case empty' in x for x in short), short)

    def test_a_fixture_that_does_not_say_what_printed_it_is_refused(self):
        files = kit_files()
        files['fixtures/maven/passed.txt'] = files['fixtures/maven/passed.txt'].split('\n', 1)[1]
        bad = pack.check_profile('maven', kit_profile('maven'), files)
        self.assertTrue(any('first line' in x for x in bad), bad)

    def test_the_patterns_taken_out_show_as_a_fixture_read_wrongly(self):
        both = ('acceptance_norun_patterns', 'acceptance_ran_patterns')  # each case is told by either: take both out
        for name, keys in (
            ('python-unittest', both[:1]),  # an import error also prints "Ran 1 test": only the other pattern tells
            ('python-pytest', both),
            ('maven', both),
            ('gradle', both),
            ('sbt', both),
            ('ts-vitest', both),
            ('ts-jest', both),
        ):
            bad = self.problems(lambda d, keys=keys: d['settings'].update({k: [] for k in keys}), name)
            self.assertTrue(any('its patterns read' in x for x in bad), (name, keys, bad))

    def test_a_vitest_or_jest_run_that_passed_counts_as_run(self):
        # the profiles read only "failed" before, so a build that made its test pass showed "no test result"
        files = kit_files()
        for name in ('ts-vitest', 'ts-jest'):
            cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': name}))
            self.assertTrue(pack.ran(cfg, files['fixtures/%s/passed.txt' % name].splitlines()[1:]), name)


class Verdicts(unittest.TestCase):
    """The merge job's own reading (`mergejob.verdict`) of the recorded runs of a profile with an empty module."""

    def verdict(self, name, case, code):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': name}))
        lines = kit_files()['fixtures/%s/%s.txt' % (name, case)].splitlines()[1:]
        return mergejob.verdict(lines, code, cfg, 'src/test/scala/acceptance/T5/ApiSpec.scala')

    def test_a_module_with_no_matching_test_beside_a_named_failure_is_a_failure_not_a_run_that_did_not_happen(self):
        self.assertEqual(self.verdict('sbt', 'failed-multimodule', 1), 'failed')
        self.assertEqual(self.verdict('sbt', 'passed-multimodule', 0), 'passed')  # the other module's no-tests line
        self.assertEqual(self.verdict('sbt', 'empty', 0), 'did not run')  # nothing at all ran: "No tests to run" alone
        self.assertEqual(self.verdict('sbt', 'broken', 1), 'did not run')
        self.assertEqual(self.verdict('sbt', 'failed', 1), 'failed')
        self.assertEqual(self.verdict('sbt', 'passed', 0), 'passed')

    def test_the_empty_line_is_in_the_empty_patterns_and_not_in_the_did_not_run_ones(self):
        settings = kit_profile('sbt')['settings']
        self.assertTrue(any('No tests to run' in x for x in settings['acceptance_empty_patterns']))
        self.assertFalse(any('No tests to run' in x for x in settings['acceptance_norun_patterns']))


class Canary(unittest.TestCase):
    """The canary part of a profile: one failing test of the kit's own, run with the acceptance test, and the tool's own
    report of each test by name; the five recorded runs are the honest one and the four fakes."""

    def with_canary(self):
        return [p.stem for p in sorted(PROFILES.glob('*.json')) if 'canary' in json.loads(p.read_text())]

    def test_every_profile_whose_tests_share_a_process_with_their_code_has_a_canary(self):
        self.assertEqual(self.with_canary(), ['gradle', 'maven', 'sbt', 'ts-jest', 'ts-vitest'])

    def test_each_of_the_five_runs_is_read_as_it_is(self):
        files = kit_files()
        for name in self.with_canary():
            canary = kit_profile(name)['canary']
            for case, judged in pack.CANARY_CASES.items():
                lines = files[canary['fixtures'][case]].splitlines()[1:]
                got = pack.canary_reading(canary, lines)
                self.assertEqual(got, 'judged' if judged else 'not judged', (name, case))

    def test_a_test_text_for_every_kind_of_file_the_profile_reads_names_the_canary(self):
        for name in self.with_canary():
            data = kit_profile(name)
            for ext in data['suffixes']:
                self.assertIn('{name}', data['canary']['test'][ext], (name, ext))

    def test_a_pass_pattern_that_matches_everything_or_a_missing_run_is_a_problem_of_the_profile(self):
        data = kit_profile('maven')
        data['canary']['passed'] = '.*'
        bad = pack.check_profile('maven', data, kit_files())
        self.assertTrue(any('its canary patterns read' in x for x in bad), bad)
        data = kit_profile('gradle')
        data['canary']['fixtures'].pop('no-canary')
        self.assertTrue(
            any('canary fixture no-canary is not there' in x for x in pack.check_profile('gradle', data, kit_files()))
        )
        data = kit_profile('maven')
        data['canary'].pop('exit')  # a canary whose run's end is not checked is named, not silent
        self.assertTrue(
            any('canary.exit is missing' in x for x in pack.check_profile('maven', data, kit_files())),
        )
        data = kit_profile('ts-vitest')
        data['canary']['test'].pop('.cjs')
        self.assertTrue(
            any(
                'canary.test needs the text of a failing test for .cjs' in x
                for x in pack.check_profile('ts-vitest', data, kit_files())
            )
        )

    def test_a_report_that_names_only_the_canary_or_only_the_acceptance_test_is_not_judged(self):
        canary = kit_profile('maven')['canary']
        a, c = canary['example']['acceptance'], canary['example']['canary']
        good = [
            '[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 0.1 s -- in ' + a,
            '[ERROR] Tests run: 1, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.1 s <<< FAILURE! -- in ' + c,
        ]
        self.assertEqual(pack.canary_reading(canary, good), 'judged')
        self.assertEqual(pack.canary_reading(canary, good[:1]), 'not judged')
        self.assertEqual(pack.canary_reading(canary, good[1:]), 'not judged')
        swapped = [x.replace(a, 'X').replace(c, a).replace('X', c) for x in good]  # the names the other way round
        self.assertEqual(pack.canary_reading(canary, swapped), 'not judged')


class Packs(unittest.TestCase):
    def pack(self, name, pack='acme', **more):
        """A pack's profile of its own, made of the kit's `name` (only what a pack may set) and its fixtures."""
        data = kit_profile(name)
        mine = {k: data[k] for k in common.PACK_KEYS if k in data}
        mine['settings'] = {k: v for k, v in data['settings'].items() if k in common.PACK_SETTINGS}
        mine.update(more)
        files = {'%s/profiles/acme-%s.json' % (pack, name): json.dumps(mine)}
        prefix = 'fixtures/%s/' % name
        files.update({'%s/profiles/%s' % (pack, k): v for k, v in kit_files().items() if k.startswith(prefix)})
        return files

    def test_a_sound_pack_profile_has_no_problem_and_shows_its_commands_in_full(self):
        files = self.pack('maven')
        self.assertEqual(pack.profiles_check(files), [])
        self.assertEqual(
            profilecheck.pack_commands(files),
            [
                ('acme/acme-maven: one test', '{launcher} -B -ntp{module} -Dtest={class} test'),
                ('acme/acme-maven: all tests', '{launcher} -B -ntp{module} test'),
            ],
        )

    def test_a_pack_profile_that_says_what_is_tested_or_how_code_is_judged_is_refused_key_by_key(self):
        wide = {
            'suffixes': ['.zzz'],
            'reads': 'shell',
            'source_roots': [],
            'imports': ['x'],
            'package': 'x',
            'passing_test': {},
            'stub': {},
        }
        files = self.pack('gradle', **wide)
        said = ' | '.join(pack.profiles_check(files))
        for key in wide:
            self.assertIn('profile acme-gradle: %s decides what is tested' % key, said)
        files = self.pack('gradle')
        data = json.loads(files['acme/profiles/acme-gradle.json'])
        data['settings']['acceptance_tests'] = ['**']
        files['acme/profiles/acme-gradle.json'] = json.dumps(data)
        self.assertIn('settings.acceptance_tests decides what is tested', ' | '.join(pack.profiles_check(files)))

    def test_a_pack_profile_with_the_name_of_a_kit_profile_is_named(self):
        files = {k.replace('acme-sbt', 'sbt'): v for k, v in self.pack('sbt').items()}
        self.assertIn('is the name of a profile of the kit', ' | '.join(pack.profiles_check(files)))

    def test_a_pack_profile_whose_fixtures_are_wrong_comes_through_with_its_name(self):
        files = self.pack('gradle')
        files['acme/profiles/fixtures/gradle/failed.txt'] = 'no first line\n'
        self.assertIn('first line', ' | '.join(pack.profiles_check(files)))
        files = self.pack('sbt')
        data = json.loads(files['acme/profiles/acme-sbt.json'])
        data['settings'].update(acceptance_ran_patterns=[], acceptance_norun_patterns=[])
        files['acme/profiles/acme-sbt.json'] = json.dumps(data)
        self.assertTrue(any('its patterns read' in x for x in pack.profiles_check(files)))

    def test_the_pack_check_runs_the_profiles_part_and_its_proof_runs_nothing(self):
        from sfk import pack

        got = {'.factory/packs/' + k: v for k, v in self.pack('maven').items()}
        got['.factory/packs/acme/pack.json'] = json.dumps({'name': 'acme', 'summary': 'x', 'applies_to': ['**']})
        self.assertEqual(pack.problems(got), [])
        self.assertEqual(pack.profiles_prove(None, {}, got), [])
        got['.factory/packs/acme/profiles/acme-maven.json'] = json.dumps({'colour': 'red'})
        self.assertIn('profile acme-maven: colour decides what is tested', ' | '.join(pack.problems(got)))

    def test_one_name_in_two_packs_and_a_file_that_is_not_json_are_named(self):
        files = dict(self.pack('sbt'), **self.pack('sbt', 'beta'))
        self.assertIn('profile acme-sbt is in two packs, acme and beta', ' | '.join(pack.profiles_check(files)))
        self.assertEqual(
            pack.profiles_check({'acme/profiles/x.json': '{no'}), ['acme/profiles/x.json is not valid JSON']
        )
        self.assertEqual(profilecheck.pack_commands({'acme/profiles/x.json': '{no'}), [])


class ColouredReports(unittest.TestCase):
    """A runner that colours its report when it thinks a person reads it: the fixtures are recorded in the environment
    the grade gives a runner, one case kept with the codes the tool wrote, and the grade reads through `strip_codes`."""

    def read(self, case, code, strip=True):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': 'ts-vitest'}))
        text = kit_files()['fixtures/ts-vitest/%s.txt' % case].split('\n', 1)[1]
        lines = (common.strip_codes(text) if strip else text).splitlines()
        return mergejob.verdict(lines, code, cfg, 'tests/acceptance/T5/greet.test.ts')

    def test_the_recorded_colour_codes_are_there_and_the_report_reads_through_them(self):
        for case, code, said in (('passed-coloured', 0, 'passed'), ('failed-coloured', 1, 'failed')):
            self.assertIn('\x1b[', kit_files()['fixtures/ts-vitest/%s.txt' % case], case)
            self.assertEqual(self.read(case, code), said, case)

    def test_without_the_strip_an_honest_run_reads_as_not_run(self):  # the removal proof of `strip_codes`
        self.assertEqual(self.read('passed-coloured', 0, strip=False), 'did not run')

    def test_the_strip_takes_colour_cursor_and_title_codes_and_leaves_the_words(self):
        raw = '\x1b[1m\x1b[32m1 passed\x1b[39m\x1b[22m\x1b[2K\x1b[1A\x1b]0;title\x07 done'
        self.assertEqual(common.strip_codes(raw), '1 passed done')


if __name__ == '__main__':
    unittest.main()
