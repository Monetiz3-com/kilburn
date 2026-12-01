"""Whether a spec is stale is computed from git and the map, never stored: through the runner's tick, with
the real reader. A task A landing under task B's files is told to B's builder; a name B's landed spec cites that is gone
sends B's card, alone, back to the spec step; a path since removed is named with its commit."""

import json
import unittest

import test_plan as tp
import test_runner as tr

from helpers import repo_with_origin
from repo_helpers import git_

CODE = 'def post_entry(x):\n    return x\n\n\ndef void_entry(x):\n    return x\n'
CONTRACT = '# 1\n\nIt exports.\n\n## Design\n\n### Changes\n- src/billing/invoice.py::post_entry\n### Adds\n- none\n'
MANIFEST = {'id': '1', 'parent': '', 'kind': 'behaviour', 'paths': ['src/billing/'], 'accept': 'true'}


class StaleSpecs(unittest.TestCase):
    setUp = tr.RunnerTest.setUp
    ticks = tr.RunnerTest.ticks
    person_merges_specs = tr.RunnerTest.person_merges_specs

    def land(self, files, subject, task=None):
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', subject + ('\n\nTask: %s' % task if task else ''))
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')

    def world(self, card, files=None):
        """A project whose main holds the code and the landed spec of card 1 (its commit carries `Task: 1.s`)."""
        tmp, self.root = repo_with_origin()
        self.land({'src/billing/invoice.py': CODE}, 'the code')
        self.land(
            dict(
                {'docs/tasks/1/task.json': json.dumps(MANIFEST), 'docs/tasks/1/contract.md': CONTRACT}, **(files or {})
            ),
            'the spec of task 1',
            '1.s',
        )
        self.cfg.update(map='on')
        self.gh.add_issue(1, card)
        self.gh.land_spec(1)
        seen, w = {}, tr.World(self.gh)
        launch = w.launch

        def recording(c, role, text, cwd, log_dir):
            seen.setdefault(role, text)
            return launch(c, role, text, cwd, log_dir)

        w.launch = recording
        return seen, w

    def test_a_task_landing_under_this_tasks_files_is_told_to_its_builder_with_the_subject(self):
        seen, w = self.world(tr.CARD)
        self.land({'src/billing/invoice.py': CODE + '\n\nRATE = 2\n'}, 'Round invoice totals to cents', '2')
        self.land({'src/billing/rates.py': 'X = 1\n'}, 'Task 1 itself edits a file', '1')  # the task's own landing
        self.land({'docs/readme.txt': 'unrelated\n'}, 'A change to files the task does not name')
        self.ticks(w)
        text = seen['builder']
        self.assertIn("Changed on main since this task's spec was written", text)
        self.assertIn('Round invoice totals to cents', text)
        self.assertNotIn('Task 1 itself edits', text)  # the task's own pull requests are left out
        self.assertNotIn('A change to files the task does not name', text)
        self.assertNotIn('the spec of task 1', text.split('Changed on main since')[1].split('\n\n')[0])

    def test_after_a_recut_lands_only_what_changed_since_the_recut_is_told(self):
        seen, w = self.world(tr.CARD)
        self.land({'src/billing/invoice.py': CODE + '\n\nA = 1\n'}, 'Before the re-cut', '2')
        self.land({'docs/tasks/1/contract.md': CONTRACT + '\n'}, 'The re-cut of task 1', '1.r')
        self.land({'src/billing/invoice.py': CODE + '\n\nA = 2\n'}, 'After the re-cut', '3')
        self.ticks(w)
        text = seen['builder'].split('Changed on main since')[1].split('\n\n')[0]
        self.assertIn('After the re-cut', text)
        self.assertNotIn('Before the re-cut', text)  # the re-cut was written against it

    def test_a_name_the_landed_spec_cites_that_is_gone_sends_that_card_back_to_the_spec_step(self):
        card = tr.CARD + '\nWave task: wave-1/A\n'
        files = {'docs/plan/wave-1.json': tp.GOOD, 'docs/program/PRD.md': tp.PRD}
        seen, w = self.world(card, files)
        self.ticks(w, 2)  # the builder starts: the card is built under what main holds
        self.assertIn('builder', w.ran)
        self.assertNotIn('recut', w.ran)
        self.land({'src/billing/invoice.py': 'def void_entry(x):\n    return x\n'}, 'Drop post_entry')  # the name goes
        said = ' '.join(self.ticks(w, 2))
        self.assertIn('recut', w.ran)  # sent back alone: the re-cut of that task's spec, not a new build
        self.assertIn('what its spec names is gone', said)
        self.assertIn('post_entry', said)
        # the nearest real name moves with the code: the same gone name is not a new change, so no second re-cut
        self.land({'src/billing/invoice.py': 'def post_entri(x):\n    return x\n'}, 'Rename void_entry to post_entri')
        again = ' '.join(self.ticks(w, 2))
        self.assertEqual(w.ran.count('recut'), 1, again)

    def test_a_report_that_cannot_tell_reopens_nothing(self):
        from unittest import mock

        from sfk import codemap

        seen, w = self.world(tr.CARD)
        self.land({'src/billing/invoice.py': 'def void_entry(x):\n    return x\n'}, 'Drop post_entry')
        cfg = dict(self.cfg, map='on')
        self.assertEqual(len(codemap.gone_names(self.root, cfg, '1')), 1)  # the map can tell: the name is gone
        with mock.patch.object(codemap, 'ask', lambda *a, **k: None):  # the map cannot answer
            self.assertEqual(codemap.gone_names(self.root, cfg, '1'), [])
        with mock.patch.object(codemap, 'landing', lambda *a, **k: ''):  # no spec landing found
            self.assertEqual(codemap.gone_names(self.root, cfg, '1'), [])

    def test_a_path_the_spec_names_that_a_later_commit_removed_is_named_with_the_commit(self):
        from sfk import codemap

        seen, w = self.world(tr.CARD)
        self.land({'src/billing/gone.py': 'x = 1\n'}, 'a file the spec will name', None)
        git_(self.root, 'rm', '-q', 'src/billing/gone.py')
        git_(self.root, 'commit', '-q', '-m', 'Delete gone.py')
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')
        spec = git_(self.root, 'log', '--format=%H', '--grep=the spec of task 1', 'origin/main').split()[0]
        # the spec's commit did not hold gone.py: nothing is said of a path that was never there
        self.assertEqual(codemap.removed(self.root, 'origin/main', spec, ['src/billing/gone.py']), {})
        first = git_(self.root, 'log', '--format=%H', '--grep=a file the spec will name', 'origin/main').split()[0]
        said = codemap.removed(self.root, 'origin/main', first, ['src/billing/gone.py'])
        self.assertEqual(list(said), ['src/billing/gone.py'])  # keyed by the path
        self.assertIn('src/billing/gone.py: removed by ', said['src/billing/gone.py'])
        self.assertIn('(Delete gone.py)', said['src/billing/gone.py'])


if __name__ == '__main__':
    unittest.main()
