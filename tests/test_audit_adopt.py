"""The as-is file marks each check's evidence class and orders the first wave, and
set-up picks another label when the factory's label is already in use."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_setup_finish import CLOUD, run

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import FakeGitHub
from helpers import repo_with_origin


class A16SetUpPicksAnotherLabel(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def test_open_issues_already_carrying_the_label_make_set_up_pick_another_and_say_so(self):
        gh = FakeGitHub()
        gh.add_issue(41, "a person's own issue", labels=('factory',), title='Their issue')
        gh.issues_[41]['user'] = {'login': 'some-person'}  # a person's: one the factory opened is no clash
        code, gh, builder, lines = run(self.root, CLOUD, gh=gh)
        self.assertEqual(code, 0, '\n'.join(lines))
        written = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(written['label'], 'factory-adopted')
        pushed = (
            json.loads(builder.pushed['factory/setup']['.factory/config.json'])
            if 'factory/setup' in builder.pushed
            else None
        )
        if pushed is not None:
            self.assertEqual(pushed['label'], 'factory-adopted')
        self.assertTrue(
            any('already carry the label "factory"' in line and 'factory-adopted' in line for line in lines)
        )
        self.assertIn('factory-adopted', gh.labels_made)  # the label the cards will carry exists, the other is not made

    def test_with_the_label_free_it_is_kept(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertNotIn('label', json.loads((self.root / '.factory' / 'config.json').read_text()))


class A16AsIsFile(unittest.TestCase):
    """The as-is file adopt writes: each check's evidence class, and the first wave in order."""

    def setUp(self):
        import test_adopt

        self.case = test_adopt.Facts('test_the_same_facts_give_the_same_file')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def written(self, **cfg):
        self.case.cfg.update(cfg)
        adopt.run(self.case.root, self.case.cfg, self.case.gh, out=lambda *_: None)
        return json.loads((self.case.root / adopt.AS_IS).read_text())

    def test_each_check_is_marked_runs_something_scripted_pinned_open_or_none(self):
        f = self.written(test_cmd='python3 -m unittest', must_keep_cmd='')
        by = {c['check']: c['class'] for c in f['checks']}
        self.assertEqual(by['gate'], 'runs something')
        self.assertEqual(by['must_keep'], 'none')

    def test_the_class_is_judged_from_the_command(self):
        for cmd, want in (
            ('', 'none'),
            ('test -f docs/x.md', 'scripted'),
            ('grep -q done README.md', 'scripted'),
            ('python3 -m unittest tests.test_x || true', 'pinned-open'),
            ('pytest tests/test_x.py -k "not xfail"', 'pinned-open'),
            ('python3 -m unittest tests.test_x', 'runs something'),
            ('test -f a && python3 run.py', 'runs something'),
            ('pytest -k nothing_matches', 'runs something'),  # starts the tests; what it selects is not known here
            ('make test || echo done', 'pinned-open'),
            ('make test; true', 'pinned-open'),
            ('make test || printf ok', 'pinned-open'),
            ('printf PASS', 'asserts nothing'),
            ('exit 1', 'asserts nothing'),
            ('ls', 'asserts nothing'),
            ('cat README', 'asserts nothing'),
            ('ls && cat README.md', 'asserts nothing'),
            ('echo ok', 'asserts nothing'),
            ('sh -c "exit 0"', 'scripted'),
            ('sh -c true', 'scripted'),
            ('bash -c "pytest || true"', 'pinned-open'),
            ('sh -c "pytest"', 'runs something'),
            ('python -c pass', 'asserts nothing'),
            ('python3 -c "import sys; sys.exit(0)"', 'asserts nothing'),
            ('make -n test', 'asserts nothing'),
            ('make --dry-run', 'asserts nothing'),
            ('make -j4 test', 'runs something'),
            ('npm test --if-present', 'asserts nothing'),
            ('pytest || (exit 0)', 'pinned-open'),
            ('pytest || { true; }', 'pinned-open'),
            ('pytest | true', 'pinned-open'),
            ('pytest --collect-only', 'asserts nothing'),
            ('pytest --co', 'asserts nothing'),
            ('jest --passWithNoTests', 'asserts nothing'),
            ('true || pytest', 'pinned-open'),
            ('touch x', 'asserts nothing'),
            ('sleep 1', 'asserts nothing'),
            ('git status', 'asserts nothing'),
            ('cat README | pytest', 'runs something'),  # a pipe runs more than its first word
        ):
            self.assertEqual(adopt.evidence_class(cmd), want, cmd)

    def test_the_page_names_a_check_that_asserts_nothing_and_an_old_stored_real_still_loads(self):
        from unittest import mock

        from reporting import pagesays

        from sfk import tasks

        def gate_notes():
            return [m for m in pagesays.adopt_matters(self.case.root, 'x') if m.startswith('gate')]

        self.case.cfg.update(test_cmd='printf PASS', must_keep_cmd='')
        found = self.written()
        self.assertEqual(found['checks'][0]['class'], 'asserts nothing')
        with mock.patch.object(tasks, 'show', return_value=json.dumps(found)):
            self.assertEqual(gate_notes(), ['gate prints or lists and tests nothing'])
            found['checks'][0]['class'] = 'real'  # a report stored before the rename
        with mock.patch.object(tasks, 'show', return_value=json.dumps(found)):
            self.assertEqual(gate_notes(), ['gate is an older record: its label is not checked'])  # marked, no proof

    def test_doctor_marks_an_older_record_whose_label_claims_a_real_run(self):
        from unittest import mock

        from onboarding import setup

        from sfk import tasks

        self.case.cfg.update(test_cmd='python3 -m unittest', must_keep_cmd='')
        found = self.written()
        found['checks'][0]['class'] = 'real'  # stored before the labels changed: no trace of a run beside it
        said = []
        with mock.patch.object(tasks, 'show', return_value=json.dumps(found)):
            setup.doctor(self.case.cfg, said.append, root=self.case.root)
        self.assertIn('note    gate is an older record: its label is not checked', said)

    def test_doctor_says_when_the_as_is_file_or_a_record_in_it_cannot_be_read(self):
        from unittest import mock

        from onboarding import setup

        from sfk import tasks

        self.case.cfg.update(test_cmd='python3 -m unittest', must_keep_cmd='')
        for text, said in (
            ('["a list"]', 'the as-is file could not be read'),
            ('{not json', 'the as-is file could not be read'),
            (json.dumps({'checks': {'gate': 1}}), '1 record in the as-is file could not be read'),
            (json.dumps({'checks': ['gate']}), '1 record in the as-is file could not be read'),
            (json.dumps({'disagreements': ['x']}), '1 record in the as-is file could not be read'),
            (json.dumps({'gate': 'unstable'}), '1 record in the as-is file could not be read'),
            (json.dumps({'gate': {'runs': [1]}}), '1 record in the as-is file could not be read'),
            (json.dumps({'checks': [{'class': 'real'}]}), 'a check with no name is an older record'),
        ):
            lines = []
            with self.subTest(text=text), mock.patch.object(tasks, 'show', return_value=text):
                setup.doctor(self.case.cfg, lines.append, root=self.case.root)
            self.assertTrue([x for x in lines if said in x], (text, lines[:3]))

    def test_the_first_wave_lists_the_factorys_own_pull_requests_smallest_first(self):
        for n, size in ((1, 300), (2, 5), (3, 40)):
            pr = self.case.gh.open_pr(n)
            pr.update(additions=size, deletions=0)
            self.case.gh.comments_.setdefault(pr['number'], [])
        theirs = self.case.gh.open_pr(4, author='some-person')
        theirs['head']['ref'] = 'feature/their-work'
        self.case.gh.comments_.setdefault(theirs['number'], [])
        f = self.written()
        self.assertEqual(f['first_wave'], [102, 103, 101])  # theirs is not in the wave

    def test_a_landed_tasks_own_acceptance_command_is_marked_too(self):
        from repo_helpers import commit_all, git_, manifest, write

        root = self.case.root
        write(root, manifest('A1', ['src/**'], 'test -f src/t7.py'))
        write(root, manifest('A2', ['src/**'], 'python3 -m unittest tests.test_a2 || true'))
        write(root, manifest('A3', ['src/**'], 'python3 -m unittest tests.test_a3'))
        commit_all(root, 'three manifests')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        f = self.written()
        got = {c['check']: c['class'] for c in f['checks'] if c['check'].startswith('task ')}
        self.assertEqual(
            got, {'task 7': 'scripted', 'task A1': 'scripted', 'task A2': 'pinned-open', 'task A3': 'runs something'}
        )  # 7: planned by land


if __name__ == '__main__':
    unittest.main()
