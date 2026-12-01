"""G12: hidden checks are copied to the machine without a text that is in the repository, and once per wave the
machine plants a known fault and shows whether its gate catches it."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from hiddenproof import proof

from fake import CFG
from repo_helpers import RULES, Project, git_, manifest
from sfk import hidden, mergejob
from sfk.common import FactoryError, merge

SECRET = 'SECRET-HIDDEN-MARKER-7731'
CALC = 'def same(a, b):\n    return a == b\n'
TEST = (
    'import sys\nimport unittest\n\nsys.path.insert(0, "src")\nimport calc\n\n\n'
    'class T(unittest.TestCase):\n    def test_same(self):\n        self.assertTrue(calc.same(1, 1))\n'
    '        self.assertFalse(calc.same(1, 2))\n\n\nif __name__ == "__main__":\n    unittest.main()\n'
)


class Hidden(unittest.TestCase):
    def setUp(self):
        self.p = Project(
            files={
                'src/calc.py': CALC,
                'tests/test_calc.py': TEST,
                'docs/plan/w1.json': json.dumps({'tasks': []}),
                'docs/notes.md': 'The check that is public: assert nothing hidden.\n',
                **manifest('T1', ['src/**'], 'true'),
            }
        )
        self.p.main_commit('Done.\n\nTask: T1')  # something has landed: there is something to try a fault on
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.main = git_(self.p.root, 'rev-parse', 'origin/main')
        self.cfg = merge(copy.deepcopy(CFG), dict(RULES, test_cmd='python3 -m unittest discover -s tests'))
        self.cfg['_wrapper'] = []
        self.base = Path(tempfile.mkdtemp())
        self.src, self.dst = self.base / 'planning', self.base / 'machine'
        self.cfg.update(
            hidden_source_dir=str(self.src), hidden_checks_dir=str(self.dst), hidden_sync_cmd='cp -R {src}/. {dst}/'
        )
        self.dst.mkdir()

    def check(self, task, name, text, line='the sum is wrong'):
        folder = self.src / task
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)
        (folder / (name + '.line')).write_text(line + '\n')

    def prove(self):
        return proof.prove_waves(self.p.root, self.cfg, self.main, out=lambda *_: None)

    def test_a_data_file_in_the_plan_folder_is_not_a_wave(self):
        """The one definition of a wave file (queue.is_wave_file): docs/plan/budget.json is data, not a wave."""
        p = Project(files={'docs/plan/w1.json': '{}', 'docs/plan/wave-2.json': '{}', 'docs/plan/budget.json': '{}'})
        git_(p.root, 'fetch', '-q', 'origin')
        self.assertEqual(proof._waves(p.root, self.cfg), ['w1', 'wave-2'])

    def test_a_hidden_check_whose_text_is_also_in_the_repository_is_refused_and_nothing_is_copied(self):
        self.check('T1', 'a.sh', 'assert nothing hidden\n')  # the same words are in docs/notes.md
        self.check('T1', 'b.sh', 'echo fine %s\n' % SECRET)
        with self.assertRaises(FactoryError) as e:
            hidden.sync(self.p.root, self.cfg)
        self.assertIn('T1/a.sh', str(e.exception))
        self.assertIn('docs/notes.md', str(e.exception))
        self.assertNotIn(SECRET, str(e.exception))
        self.assertEqual(list(self.dst.iterdir()), [])  # not even the clean one: a refusal copies nothing

    def test_clean_checks_are_copied_by_the_configured_command_and_say_nothing_of_their_content(self):
        self.check('T1', 'b.sh', 'echo fine %s\n' % SECRET)
        said = []
        hidden.sync(self.p.root, self.cfg, out=said.append)
        self.assertEqual((self.dst / 'T1' / 'b.sh').read_text(), 'echo fine %s\n' % SECRET)
        self.assertNotIn(SECRET, ' '.join(said))

    def test_the_command_line_refuses_and_copies_through_the_same_function(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout

        import factory

        rules = {k: self.cfg[k] for k in ('hidden_source_dir', 'hidden_checks_dir', 'hidden_sync_cmd')}
        p = Project(files={'docs/notes.md': 'the public words\n'}, rules=rules)
        self.check('T1', 'a.sh', 'the public words\n')
        said = io.StringIO()
        with mock.patch.dict('os.environ', {'FACTORY_ROOT': str(p.root)}), redirect_stderr(said), redirect_stdout(said):
            self.assertEqual(factory.main(['hidden', 'sync']), 1)
            self.assertIn('T1/a.sh (in docs/notes.md)', said.getvalue())
            self.assertEqual(list(self.dst.iterdir()), [])
            self.check('T1', 'a.sh', 'words nobody has written down\n')
            self.assertEqual(factory.main(['hidden', 'sync']), 0)
        self.assertTrue((self.dst / 'T1' / 'a.sh').exists())

    def test_sync_needs_its_settings_and_a_folder_outside_the_repository(self):
        self.cfg['hidden_sync_cmd'] = ''
        with self.assertRaises(FactoryError):
            hidden.sync(self.p.root, self.cfg)
        self.cfg['hidden_sync_cmd'] = 'cp -R {src}/. {dst}/'
        self.src.mkdir()
        self.cfg['hidden_checks_dir'] = str(Path(self.p.root) / 'hidden')
        with self.assertRaises(FactoryError) as e:
            hidden.sync(self.p.root, self.cfg)
        self.assertIn('outside the repository', str(e.exception))

    def test_nothing_is_tried_or_said_before_a_task_has_landed(self):
        p = Project(files={'src/calc.py': CALC, 'docs/plan/w1.json': json.dumps({'tasks': []})})
        git_(p.root, 'fetch', '-q', 'origin')
        self.p, self.main = p, git_(p.root, 'rev-parse', 'origin/main')
        with mock.patch.object(mergejob, 'grade') as graded:
            self.prove()
        graded.assert_not_called()
        self.assertEqual(proof.notes(p.root), [])

    def test_a_landed_spec_is_not_product_work_and_starts_no_proof(self):
        p = Project(files={'src/calc.py': CALC, 'docs/plan/w1.json': json.dumps({'tasks': []})})
        p.main_commit('Spec.\n\nTask: T9.s')
        git_(p.root, 'fetch', '-q', 'origin')
        self.p, self.main = p, git_(p.root, 'rev-parse', 'origin/main')
        with mock.patch.object(mergejob, 'grade') as graded:
            self.prove()
        graded.assert_not_called()
        self.assertFalse((Path(p.root) / '.factory' / 'planted.json').exists())

    def test_a_working_gate_catches_the_planted_fault_and_reports_nothing(self):
        self.prove()
        self.assertEqual(proof.notes(self.p.root), [])
        self.assertTrue(json.loads((Path(self.p.root) / '.factory' / 'planted.json').read_text())['w1']['caught'])

    def test_a_gate_that_already_fails_on_the_scratch_copy_does_not_count_as_catching_the_fault(self):
        self.cfg['grade_setup_cmd'] = 'false'  # nothing can run in the scratch copy, fault or not
        self.prove()
        (note,) = proof.notes(self.p.root)
        self.assertIn('the proof did not run', note)
        self.assertIn('grade_setup_cmd failed', note)

    def test_a_gate_that_passes_the_planted_fault_is_reported_once_per_wave(self):
        self.cfg['test_cmd'] = 'true'
        with mock.patch.object(mergejob, 'grade', wraps=mergejob.grade) as graded:
            self.prove()
            self.prove()  # the same wave is not proven again
        self.assertEqual(graded.call_count, 2)  # the copy as it is, and the copy with the fault: once per wave
        (note,) = proof.notes(self.p.root)
        self.assertIn('the gate did not catch a planted fault', note)
        self.assertIn('w1', note)

    def test_a_hidden_check_catches_a_fault_the_open_checks_miss_and_none_of_it_reaches_github(self):
        self.cfg['test_cmd'] = 'true'  # the open checks see nothing
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.main = git_(self.p.root, 'rev-parse', 'origin/main')
        script = (
            '# %s\npython3 -c \'import sys; sys.path.insert(0, "src"); import calc; '
            "sys.exit(1 if calc.same(1, 2) else 0)'\n"
        )
        self.check('T1', 'a.sh', script % SECRET)
        hidden.sync(self.p.root, self.cfg)
        self.cfg['hidden_checks_dir'] = str(self.dst)
        self.prove()
        self.assertEqual(proof.notes(self.p.root), [])  # the hidden check failed on the fault: caught
        seen = json.dumps([proof.notes(self.p.root), self.p.gh.statuses_, self.p.gh.comments_])
        self.assertNotIn(SECRET, seen)

    def machine_pass(self, seen):
        with mock.patch.dict('os.environ', {mergejob.WRAPPER_ENV: '["env"]'}):
            mergejob.machine_once(self.p.gh, self.cfg, self.p.root, out=lambda *_: None)

    def test_hidden_checks_that_did_not_run_are_not_a_caught_fault(self):
        rules = {'test_cmd': 'true', 'hidden_checks_dir': str(self.base / 'nowhere'), 'page_issue': 7}
        self.p = Project(
            rules=rules,
            files={
                'src/calc.py': CALC,
                'docs/plan/w1.json': json.dumps({'tasks': []}),
                **manifest('T1', ['src/**'], 'true'),
            },
        )
        self.p.main_commit('Done.\n\nTask: T1')  # the settings are main's: the folder named there is not there
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.cfg = self.p.cfg()
        seen = []
        self.machine_pass(seen)
        (note,) = proof.notes(self.p.root)
        self.assertIn('the hidden checks did not run', note)
        self.assertIn('wave w1', note)
        self.assertIn('the hidden checks did not run', self.p.gh.issues_[7]['body'])

    NO_FILE = 'the planted-fault proof could not be made for wave w1: no file to plant'
    NOTHING = 'nothing in wave w1 can carry a fault'

    def record(self):
        return json.loads((Path(self.p.root) / '.factory' / 'planted.json').read_text())['w1']

    def no_file(self):
        self.prove()
        (note,) = proof.notes(self.p.root)
        self.assertEqual(note, self.NO_FILE)
        record = self.record()
        self.assertEqual((record['caught'], record['fault']), (False, ''))  # never counted as a caught fault
        self.assertTrue(record['retry'])  # not entered as done: the next pass tries again

    def test_a_wave_where_no_fault_fits_says_so_and_is_tried_again(self):
        self.cfg['test_cmd'] = 'true'
        self.p.main_commit('plain', {'src/calc.py': 'x = 1\n'})
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.main = git_(self.p.root, 'rev-parse', 'origin/main')
        with mock.patch.object(mergejob, 'grade') as graded:
            self.no_file()
            self.no_file()
        graded.assert_not_called()  # nothing to plant: the gate is not run on every pass for it

    def no_listing(self):
        real = proof.run

        def run(cmd, *a, **k):
            r = real(cmd, *a, **k)
            if cmd[-1] == 'ls-files':  # a change's command moved the tree: nothing is listed
                r.stdout = ''
            return r

        return mock.patch.object(proof, 'run', side_effect=run)

    def test_an_empty_list_of_files_is_no_proof_and_a_later_pass_with_files_proves_the_wave(self):
        with self.no_listing():
            self.no_file()
        self.prove()  # the next pass lists the files: the proof is made on it
        self.assertEqual(proof.notes(self.p.root), [])
        record = self.record()
        self.assertTrue(record['caught'])
        self.assertFalse(record.get('retry'))

    def test_a_wave_with_nothing_to_plant_on_the_first_pass_and_a_file_on_the_second_is_proven_on_the_second(self):
        self.cfg['test_cmd'] = 'python3 -m unittest discover -s tests'
        self.p.main_commit('plain', {'src/calc.py': 'x = 1\n'})
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.main = git_(self.p.root, 'rev-parse', 'origin/main')
        self.no_file()
        self.p.main_commit('code', {'src/calc.py': CALC})  # a file a fault fits arrives
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.main = git_(self.p.root, 'rev-parse', 'origin/main')
        self.prove()
        self.assertEqual(proof.notes(self.p.root), [])
        self.assertTrue(self.record()['caught'])

    def unusable(self, files):
        """A project whose only text a fault fits is in files the plant never uses (a test, docs, no suffix)."""
        p = Project(
            rules={'test_cmd': 'true', 'page_issue': 7},
            files=dict(files, **{'docs/plan/w1.json': json.dumps({'tasks': []}), **manifest('T1', ['src/**'], 'true')}),
        )
        p.main_commit('Done.\n\nTask: T1')
        if 'app.py' not in files:  # the project's own starter file: the code is taken out when the test says none
            git_(p.root, 'rm', '-q', 'app.py')
            git_(p.root, 'commit', '-q', '-m', 'no code')
            git_(p.root, 'push', '-q', 'origin', 'main')
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.p, self.cfg = p, p.cfg()
        git_(p.root, 'fetch', '-q', 'origin')
        self.main = git_(p.root, 'rev-parse', 'origin/main')

    def test_a_wave_with_no_code_at_all_says_nothing_can_carry_a_fault_once_and_is_recorded(self):
        self.unusable(
            {
                'src/test_calc.py': 'a == b\n',
                'tests/test_calc.py': 'a == b\n',
                'docs/n.md': 'a == b\n',
                'README': 'a == b\n',
            }
        )
        with mock.patch.object(mergejob, 'grade') as graded:
            self.prove()
            self.prove()
        graded.assert_not_called()
        (note,) = proof.notes(self.p.root)
        self.assertEqual(note, self.NOTHING)
        self.assertFalse(self.record()['retry'])  # recorded: it does not try for ever on a docs-only wave

    def test_the_note_is_on_the_page_in_the_ruled_words_and_no_pass_rests_on_it(self):
        self.unusable({'src/calc.py': 'x = 1\n', 'README': 'a == b\n'})
        self.machine_pass([])
        (note,) = proof.notes(self.p.root)
        self.assertEqual(note, self.NO_FILE)
        self.assertIn(self.NO_FILE, self.p.gh.issues_[7]['body'])

    def test_the_machine_proves_each_wave_once_and_puts_the_finding_on_the_page(self):
        self.cfg['test_cmd'] = 'true'
        seen = []
        with mock.patch.dict('os.environ', {mergejob.WRAPPER_ENV: '["env"]'}):
            with mock.patch('sfk.page.post', side_effect=lambda *a, **k: seen.append(k.get('notes'))):
                mergejob.machine_once(self.p.gh, self.cfg, self.p.root)
                mergejob.machine_once(self.p.gh, self.cfg, self.p.root)
        self.assertTrue(all(any('did not catch a planted fault' in n for n in notes) for notes in seen), seen)
        self.assertEqual(len(proof.notes(self.p.root)), 1)


if __name__ == '__main__':
    unittest.main()
