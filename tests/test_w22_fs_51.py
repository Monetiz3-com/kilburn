"""The proof that the tests notice a fault breaks one file at a time and says how many it noticed, a thin suite fails
it in words the owner can act on, it runs on the default branch as saved (an untracked helper makes nothing pass) and
warns about unsaved work, and the time question is computed from the measured clean run."""

import subprocess
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from projectasks import projectqs, proofnotice

from fake import CFG
from helpers import repo_with_origin
from sfk import gates

NAMES = 'abcdef'
SRC = {'src/%s.py' % n: 'def f():\n    return "%s"\n' % n for n in NAMES}
TEST = (
    'import sys\nimport unittest\nfrom pathlib import Path\n\n'
    'sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))\n%s\n\n'
    'class T(unittest.TestCase):\n    def test_f(self):\n%s\n'
)
CMD = 'python3 -m unittest discover -s tests'


def suite_of(names):
    return {
        'tests/test_all.py': TEST
        % (
            '\n'.join('import %s' % n for n in names),
            '\n'.join('        self.assertEqual(%s.f(), "%s")' % (n, n) for n in names),
        )
    }


def sh(root, *args):
    subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True)


class Proof(unittest.TestCase):
    def project(self, files):
        self.tmp, self.root = repo_with_origin()
        sh(self.root, 'rm', '-q', 'app.py')
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        sh(self.root, 'add', '-A')
        sh(self.root, 'commit', '-q', '-m', 'the project')
        sh(self.root, 'push', '-q', 'origin', 'main')
        return dict(CFG, test_cmd=CMD, test_timeout_minutes=2, main='main', project='existing')

    def prove(self, cfg, **kw):
        said = []
        return gates.prove_gate(self.root, cfg, said.append, **kw), said

    def test_a_suite_that_covers_every_file_is_proved_and_says_so(self):
        cfg = self.project(dict(SRC, **suite_of(NAMES)))
        problems, said = self.prove(cfg)
        self.assertEqual(problems, [])
        self.assertIn('The tests noticed a fault in 6 of 6 files.', said)

    def test_a_thin_suite_fails_the_proof_with_a_sentence_the_owner_can_act_on(self):
        cfg = self.project(dict(SRC, **suite_of('a')))  # the tests use one of six files
        problems, said = self.prove(cfg)
        self.assertIn('The tests noticed a fault in 1 of 6 files.', said)
        self.assertEqual(len(problems), 1)
        self.assertIn('only 1 of the 6 files I broke on purpose', problems[0])
        self.assertIn('Add a test that uses them', problems[0])
        self.assertIn('gates_unproven_ok', problems[0])
        self.assertNotIn('cannot', problems[0])
        self.assertEqual(self.prove(dict(cfg, gates_unproven_ok=[gates.gateprofile.gates_of(cfg)[0]['name']]))[0], [])

    def test_removal_proof_without_the_thin_check_the_thin_suite_passes(self):
        cfg = self.project(dict(SRC, **suite_of('a')))
        self.assertEqual(self.prove(dict(cfg, proof_notice_percent=1))[0], [])  # the share it must notice, lowered

    def test_a_sample_is_stated_and_the_same_every_time(self):
        cfg = self.project(dict(SRC, **suite_of(NAMES)))
        cfg = dict(cfg, proof_sample_files=3)
        _, said = self.prove(cfg)
        self.assertIn(
            'The tests noticed a fault in 3 of 3 files (a sample of 3 of the 6 source files in the first part of your '
            'project where they noticed one).',
            said,
        )
        files = [Path('x/%s.py' % n) for n in NAMES]
        self.assertEqual(proofnotice.sample(files, cfg), proofnotice.sample(reversed(files), cfg))
        self.assertEqual(len(proofnotice.sample(files, cfg)), 3)

    def test_a_run_that_timed_out_or_whose_tool_did_not_start_is_never_noticed(self):
        files = dict(SRC, **suite_of(NAMES))
        # the whole area's break fails the tests (so the gate is shown to catch faults); a fault in `a` alone
        # fails them, and for any other file alone the tool "does not start" (127)
        files['t.sh'] = (
            'if grep -q "planted fault" src/a.py; then exit 1; fi\n'
            'if grep -rq "planted fault" src; then exit 127; fi\nexit 0\n'
        )
        cfg = dict(self.project(files), test_cmd='sh t.sh')
        problems, said = self.prove(cfg)
        self.assertIn('The tests noticed a fault in 1 of 6 files. 5 could not be run', ' '.join(said))
        self.assertEqual(len(problems), 1)  # one noticed in six is thin, and the five that did not run are not noticed
        self.assertIn('only 1 of the 6 files', problems[0])

    def test_when_every_run_could_not_finish_the_sentence_names_the_time_not_a_thin_suite(self):
        files = dict(SRC, **suite_of(NAMES))
        files['t.sh'] = (  # the whole area's break fails the tests; each file alone then runs out of time (124)
            'if [ "$(grep -rl "planted fault" src | wc -l)" -gt 1 ]; then exit 1; fi\n'
            'if grep -rq "planted fault" src; then exit 124; fi\nexit 0\n'
        )
        cfg = dict(self.project(files), test_cmd='sh t.sh')
        problems, said = self.prove(cfg)
        self.assertEqual(len(problems), 1)  # the proof still fails
        self.assertIn('could not finish in the time allowed', problems[0])
        self.assertIn('raise the time allowed'.capitalize(), problems[0])
        self.assertNotIn('would be let through', problems[0])
        self.assertIn('6 could not be run', ' '.join(said))

    def test_the_sentence_names_the_gates_own_time_setting_when_the_gate_has_one(self):
        one = proofnotice.thin(0, 3, 'api', False, 3)
        many = proofnotice.thin(0, 3, 'api', True, 3)
        self.assertIn('`test_timeout_minutes`', one)
        self.assertIn('`timeout_minutes` of the api gate in `gates`', many)
        self.assertNotIn('`test_timeout_minutes`', many)

    def test_an_untracked_helper_file_does_not_make_the_proof_pass_and_unsaved_work_is_warned_about(self):
        files = dict(SRC, **suite_of(NAMES))
        files['tests/test_all.py'] = files['tests/test_all.py'].replace('import a\n', 'import a\nimport helper\n', 1)
        cfg = self.project(files)
        (self.root / 'src' / 'helper.py').write_text('x = 1\n')  # the owner's folder has it; main does not
        problems, said = self.prove(cfg)
        self.assertEqual(len(problems), 1)
        self.assertIn('fail on your project as it is', problems[0])  # as the grade on main would find them
        self.assertTrue(any('unsaved or untracked file' in s for s in said), said)
        with mock.patch.object(proofnotice, 'clean', lambda *a: None):  # removal proof: the copy as the folder is
            self.assertEqual(self.prove(cfg)[0], [])

    def test_the_time_question_is_computed_from_the_measured_clean_run(self):
        cfg = self.project(dict(SRC, **suite_of(NAMES)))
        took = []
        self.prove(cfg, took=took)
        self.assertEqual(len(took), 1)
        self.assertGreater(took[0], 0)
        allow, said = proofnotice.time_question(7 * 60 + 5, 30)
        self.assertEqual(allow, 16)
        self.assertIn('Your tests took 8 minutes on this computer', said)
        self.assertIn('Allow up to 16 minutes', said)
        self.assertEqual(proofnotice.time_question(10, 30)[0], 5)
        self.assertIn('took 1 minute ', proofnotice.time_question(10, 30)[1])


class Asked:
    """A stand-in for set-up's Asker: it answers with `reply` and runs the question's own check as the real one does."""

    def __init__(self, reply):
        self.reply, self.extra, self.said, self.late = reply, set(), [], []

    def __call__(self, key, prompt, default='', check=None):
        self.said.append((key, prompt, default))
        why = check(self.reply) if check else None
        if why:
            raise ValueError(why)
        return self.reply

    def out(self, text):
        self.said.append(('out', text, ''))

    def later(self, *what):
        self.late += what


class TheQuestionsAboutTheTests(unittest.TestCase):
    def test_a_jobs_steps_are_not_services_and_the_block_ends_at_its_own_indentation(self):
        workflow = (
            'jobs:\n  test:\n    runs-on: ubuntu-latest\n    services:\n      postgres:\n        image: postgres:16\n'
            '        env:\n          POSTGRES_PASSWORD: x\n        options:\n          health: y\n'
            '      redis:\n        image: redis\n    steps:\n      - uses: actions/checkout@v4\n'
            '  other:\n    steps:\n      build:\n        run: x\n'
        )
        self.assertEqual(projectqs.block_services(workflow), ['postgres', 'redis'])
        compose = 'services:\n  web:\n    image: x\n  db:\n    image: y\nvolumes:\n  data:\n'
        self.assertEqual(projectqs.block_services(compose), ['web', 'db'])

    def test_every_question_says_where_its_answer_goes(self):
        self.assertIn('nothing else reads it', projectqs.WHO)
        self.assertIn('I do not start them', projectqs.SERVICES)
        self.assertIn('only decides whether the closing steps remind you', projectqs.DATABASE)
        self.assertIn('Set-up goes on', projectqs.NO_DOCKER)

    def test_the_time_limit_takes_ascii_digits_in_a_stated_range_and_says_so_for_anything_else(self):
        cfg = {'test_timeout_minutes': 30}
        for good in ('1', '25', '1440'):
            self.assertEqual(projectqs.timeout(Asked(good), [600], cfg), int(good))
        for bad in ('\u00b2', '\u0663', '0', '1441', '99999999', '-5', '2.5', '', ' 3'):
            with self.subTest(bad=bad), self.assertRaises(ValueError) as e:
                projectqs.timeout(Asked(bad), [600], cfg)
            self.assertIn('whole number of minutes from 1 to 1440', str(e.exception))
        a = Asked('30')
        projectqs.timeout(a, [20 * 3600], cfg)  # a twenty hour run: the offered default stays inside the bound
        self.assertLessEqual(int(a.said[0][2]), 1440)


if __name__ == '__main__':
    unittest.main()
