"""W17 lines 43, 44, 45 and 47 of the cut-over: step 1 takes the factory's own label off, step 2 asks for the runs
on every open head, going back says the old checks must return, and a leftover pull request is not told to be merged
under the factory's protection. Nothing here runs in a real account."""

import unittest

import test_cutover
from adoption import cutover

from sfk import page


class Steps(test_cutover.Cutover):
    def test_step_one_takes_the_label_off_the_factorys_own_change_so_the_old_queue_cannot_land_it(self):
        self.on_main(
            lander='old', accounts=dict(self.cfg['accounts'])
        )  # who the factory's builder is, as on a real main
        self.gh.add_issue(101, 'the change as an issue', labels=('ready-to-merge',))
        pr = self.gh.open_pr(1)  # the factory's own change, handed over before the cut-over began
        pr['labels'] = [{'name': 'ready-to-merge'}]
        self.assertEqual(self.go(), 1)
        self.assertEqual([x['name'] for x in self.gh.open_prs()[0].get('labels') or []], [])

    def test_a_page_that_reads_the_freeze_writes_nothing_and_the_machine_pass_takes_the_label_off(self):
        self.on_main(lander='old', accounts=dict(self.cfg['accounts']))
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': 1}]})  # the cut-over is under way
        self.gh.add_issue(101, 'the change as an issue', labels=('ready-to-merge',))
        pr = self.gh.open_pr(1)
        pr['labels'] = [{'name': 'ready-to-merge'}]
        self.gh.post_status(pr['head']['sha'], 'factory/merge', 'success', 'handed to the old queue')  # kept it
        self.gh.post_status(pr['head']['sha'], 'factory/review', 'success', 'approved')
        page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual(
            [x['name'] for x in self.gh.open_prs()[0]['labels']], ['ready-to-merge']
        )  # a reader writes nothing
        from sfk import mergejob

        mergejob.machine_once(self.gh, self.cfg, self.root, out=lambda *_: None)
        self.assertEqual([x['name'] for x in self.gh.open_prs()[0].get('labels') or []], [])

    def test_step_two_waits_for_a_run_of_the_old_queue_on_an_open_pull_requests_head(self):
        self.gh.open_pr(1, head='b' * 40)
        self.gh.workflow_runs = lambda sha: [{'name': 'Old queue', 'status': 'in_progress'}] if sha == 'b' * 40 else []
        self.go()
        self.assertEqual(self.go(), 1)
        self.assertIn('a run of Old queue is still going', self.lines[-1])


class Leftovers(test_cutover.Cutover):
    def test_a_leftover_pull_request_is_not_told_to_be_merged_when_main_is_protected_for_the_factory(self):
        from adoption import adopt

        self.on_main(
            lander='factory', approval_source='records', approval_store='/var/factory/records', merge_mode='job'
        )
        self.commit(self.root, adopt.AS_IS, '{"open_pull_requests": [{"number": 105, "ours": false}]}', 1_800_000_050)
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        theirs = self.gh.open_pr(5, author='old-agent')
        theirs['head']['ref'] = 'feature/old'
        from sfk import mergejob

        cfg = mergejob.rules_config(self.root, 'origin/main', self.cfg)
        said = ' '.join(todo for _, todo in cutover.leftovers(self.gh, dict(cfg, merge_mode='job'), self.root))
        self.assertIn('close it', said)
        self.assertNotIn('merge it', said)


class GoingBack(test_cutover.Cutover):
    def test_the_page_says_the_old_checks_must_come_back_while_main_still_requires_the_factorys(self):
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['factory/scan', 'factory/test']}}
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertTrue(
            any("put the old checks back in main's protection first" in x for x in data['first']), data['first']
        )


CASES = (Steps, Leftovers, GoingBack)
for _case in CASES:
    _case.__slow__ = False


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for case in CASES:
        suite.addTests(case(n) for n in vars(case) if n.startswith('test_'))
    return suite


if __name__ == '__main__':
    unittest.main()
