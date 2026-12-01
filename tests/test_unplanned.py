"""T15: one way in for work that was not planned, through the runner's step on the in-memory GitHub with scripted
agents. A card nobody planned is sorted once; each of the five kinds walks its own steps and keeps its own bound; an
urgent or small change may touch only the files its card names; a red main is fixed first; a wave has one maintenance
card; a `Reverts:` landing takes a task out of the landed set."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_runner

from fake import CFG, FakeGitHub
from helpers import ID, repo_with_origin, sh
from sfk import agents, flow, runner, selfreport, tasks

CARD = '## Goal\nFix the export.\n\n## Acceptance\n- export writes a CSV\n\nPaths it may change: `src/export.py`\n'


class Unplanned(unittest.TestCase):
    ticks = test_runner.RunnerTest.ticks
    person_merges_specs = test_runner.RunnerTest.person_merges_specs

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['sort_cards'] = True
        self.root = Path(tempfile.mkdtemp())
        self.manifests = {}
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: self.manifests.get(tid)),
        ):
            p.start()
            self.addCleanup(p.stop)

    def world(self, **behave):
        w = test_runner.World(self.gh)
        w.behave.update(behave)
        return w

    def machine_card(self, n=1, body=None, labels=('factory',)):
        """The card the machine itself opened for a failure (its account wrote it, the text names the failure): the
        only kind of card that takes the urgent path."""
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger='bot-merge')
        self.gh.add_issue(
            n, (body or CARD) + '\n%smachine-%d\n' % (selfreport.MARKER, n), labels=labels, author='bot-merge'
        )
        self.gh.say(
            n, 'bot-merge', 'Factory: opened by the machine.\n\n' + selfreport.MADE % ('machine-%d' % n)
        )  # its own mark

    def sorter(self, kind, n=1, who='bot-review'):
        def act(text):
            self.gh.say(n, who, 'Factory sort: %s\nbecause' % kind)
            return True

        return act

    def tick(self, w, k=1):
        out = []
        for _ in range(k):
            out += runner.tick(self.gh, self.cfg, self.root, launch=w.launch, gate=test_runner.no_gate)
            self.person_merges_specs()
        return out

    def state(self, n=1):
        return flow.read_state(self.gh.comments(n), self.cfg['accounts']['runner'])[1]

    def manifest(self, kind='behaviour', paths=('src/export.py',), risk=()):
        self.manifests['1'] = {'id': '1', 'kind': kind, 'paths': list(paths), 'accept': 'true', 'risk': list(risk)}

    # --- sorting

    def test_a_card_nobody_planned_is_sorted_once_and_the_kind_is_kept(self):
        self.gh.add_issue(1, CARD)
        w = self.world(sorter=self.sorter('defect'))
        self.tick(w, 2)
        self.assertEqual(w.ran[0], 'sorter')
        self.assertEqual(self.state()['kind'], 'defect')
        self.gh.say(1, 'bot-review', 'Factory sort: urgent\nagain')  # a later verdict changes nothing
        self.tick(w, 6)
        self.assertEqual(w.ran.count('sorter'), 1)
        self.assertEqual(self.state()['kind'], 'defect')

    def test_a_card_the_queue_opened_or_one_with_a_kind_is_not_sorted(self):
        self.gh.add_issue(1, CARD + '\nWave task: wave-1/a\n')
        self.gh.add_issue(2, CARD, labels=('factory', 'kind/defect'))
        w = self.world()
        self.tick(w)
        self.assertNotIn('sorter', w.ran)

    def test_by_default_no_card_is_sorted(self):
        self.cfg['sort_cards'] = False
        self.gh.add_issue(1, CARD)
        w = self.world()
        self.tick(w)
        self.assertNotIn('sorter', w.ran)

    def test_a_sorter_that_names_no_kind_ends_at_a_person_and_does_not_run_again(self):
        self.gh.add_issue(1, CARD)
        w = self.world(sorter=lambda text: True)
        self.tick(w, 5)
        self.assertEqual(w.ran.count('sorter'), 1)
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.assertIn('named no kind', self.gh.comments(1)[-1]['body'])

    def test_only_a_reviewer_account_can_sort(self):
        self.gh.add_issue(1, CARD)
        w = self.world(sorter=self.sorter('defect', who='someone-else'))
        self.tick(w, 3)
        self.assertNotIn('kind', self.state())

    # --- the kinds

    def test_a_change_goes_to_the_plan_and_no_builder_runs(self):
        self.gh.add_issue(1, CARD)
        w = self.world(sorter=self.sorter('change'))
        self.tick(w, 5)
        self.assertEqual(w.ran, ['sorter'])
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.assertIn('change to the plan', self.gh.comments(1)[-1]['body'])

    def test_a_defect_walks_spec_build_and_review_and_needs_a_task_of_kind_fix(self):
        self.gh.add_issue(1, CARD)
        self.manifest(kind='behaviour')
        prompts = []
        w = self.world(sorter=self.sorter('defect'))
        write = w.spec_writer
        w.behave['spec_writer'] = lambda text: prompts.append(text) or write(text)
        self.tick(w, 4)
        self.assertEqual(w.ran[:2], ['sorter', 'spec_writer'])
        self.assertGreaterEqual(len(prompts), 2)  # sent back to its writer: not a fix
        self.assertIn('needs a task of kind "fix"', prompts[-1])
        self.manifest(kind='fix')
        self.tick(w, 12)
        self.assertIn('builder', w.ran)

    def test_an_urgent_card_with_a_task_beyond_its_named_files_is_not_built_and_a_person_is_asked(self):
        self.machine_card()
        self.manifest(kind='fix', paths=('src/export.py', 'src/other/**'))
        w = self.world()
        self.tick(w, 6)
        self.assertEqual(w.ran.count('spec_writer'), 1)  # one attempt, then a person
        self.assertNotIn('builder', w.ran)
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('may change only the files it names; its task also lists src/other/**', said)

    def test_an_urgent_card_within_its_files_builds_and_has_one_attempt_then_a_person(self):
        self.machine_card()
        self.manifest(kind='fix')
        w = self.world()
        w.behave['builder'] = test_runner.RunnerTest.failing(self, w, spec=False)
        self.tick(w, 14)
        self.assertEqual(w.ran.count('builder'), 1)
        self.assertNotIn('recut', w.ran)  # no re-cut and no other model family: a person is asked straight away
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.assertEqual(self.state()['parked'], 'build')

    def test_a_small_change_that_names_too_many_files_or_a_risky_path_is_sorted_again_as_a_change(self):
        self.gh.add_issue(1, CARD)
        self.manifest(kind='fix', paths=('src/export.py',))
        self.gh.issues_[1]['body'] = CARD.replace('`src/export.py`', '`src/a.py`, `src/b.py`, `src/c.py`, `src/d.py`')
        self.manifest(kind='fix', paths=('src/a.py', 'src/b.py', 'src/c.py', 'src/d.py'))
        w = self.world(sorter=self.sorter('small'))
        self.tick(w, 8)
        self.assertEqual(self.state()['kind'], 'change')
        self.assertIn('sorted again as a change', ' '.join(c['body'] for c in self.gh.comments(1)))
        self.assertNotIn('builder', w.ran)

    def test_a_small_change_with_a_risky_label_is_sorted_again_as_a_change(self):
        self.gh.add_issue(1, CARD)
        self.manifest(kind='fix', risk=('risk/security',))
        w = self.world(sorter=self.sorter('small'))
        self.tick(w, 8)
        self.assertEqual(self.state()['kind'], 'change')

    def test_a_small_change_within_bounds_builds(self):
        self.gh.add_issue(1, CARD)
        self.manifest(kind='fix')
        w = self.world(sorter=self.sorter('small'))
        self.tick(w, 12)
        self.assertIn('builder', w.ran)
        self.assertEqual(self.state()['kind'], 'small')

    # --- what waits for what

    def two_cards(self, kind, body2=None):
        self.gh.add_issue(1, CARD, labels=('factory', 'kind/' + kind))
        self.gh.add_issue(2, body2 or CARD, labels=('factory', 'kind/' + kind))

    def test_a_wave_has_one_maintenance_card_the_other_waits_and_says_for_which(self):
        self.two_cards('maintenance')
        self.manifests.update(
            {t: {'id': t, 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true', 'risk': []} for t in '12'}
        )
        seen = []

        def spec(n):
            def act(text):
                seen.append(n)
                return test_runner.World._push(w, n, spec=True)

            return act

        w = self.world()
        w.n = lambda: seen[-1]
        w.behave['spec_writer'] = lambda text: spec(1 if 'Issue #1:' in text else 2)(text)
        lines = self.tick(w, 3)
        self.assertEqual(seen, [1])  # card 2 did not start
        self.assertTrue(any('#2' in x and 'waits on #1 (the one maintenance card' in x for x in lines), lines)
        self.assertEqual(self.state(1).get('wave'), '')

    def test_a_red_main_is_fixed_before_any_other_urgent_work_and_before_maintenance(self):
        tmp, root = repo_with_origin()
        self.root = root
        main = sh('git', '-C', str(root), 'rev-parse', 'HEAD')
        self.gh.post_status(main, 'factory/main', 'failure', 'main fails its own tests')
        self.machine_card(1, CARD + '\nFixes: main\n', labels=('factory', 'kind/urgent'))
        self.machine_card(2, labels=('factory', 'kind/urgent'))
        self.gh.add_issue(3, CARD, labels=('factory', 'kind/maintenance'))
        ran = []

        def spec(text):
            ran.append(int(text.split('Issue #')[1].split(':')[0]))
            return True

        w = self.world(spec_writer=spec)
        lines = runner.tick(self.gh, self.cfg, root, launch=w.launch, gate=test_runner.no_gate)
        self.assertEqual(ran, [1])  # only the fix for main runs
        self.assertTrue(any('#2' in x and 'waits on #1' in x and 'red main' in x for x in lines), lines)
        self.assertTrue(any('#3' in x and 'waits on #1' in x for x in lines), lines)

    # --- reverts

    def test_a_reverts_line_takes_a_task_out_of_the_landed_set_and_it_can_land_again(self):
        _, root = repo_with_origin()

        def land(msg):
            sh('git', '-C', str(root), 'commit', '-q', '--allow-empty', '-m', msg)

        env = mock.patch.dict(os.environ, ID)
        env.start()
        self.addCleanup(env.stop)
        land('add export\n\nTask: 7')
        self.assertIn('7', tasks.landed(root, 'HEAD'))
        land('take export back\n\nReverts: 7')
        self.assertNotIn('7', tasks.landed(root, 'HEAD'))
        land('add export again\n\nTask: 7')
        self.assertIn('7', tasks.landed(root, 'HEAD'))


if __name__ == '__main__':
    unittest.main()
