"""The cut-over items (AD33, AD34, AD36, AD38), each through the checklist's own entry (`cutover.run`) and the page.
Nothing here runs in a real account: the project is a local origin and the hosting an in-memory fake."""

import json
import unittest
from pathlib import Path
from unittest import mock

import test_cutover
from adoption import cutover

from sfk.common import FactoryError


class AD33MainIsProtectedAsTheFactoryNeedsIt(test_cutover.Cutover):
    def to_step_seven(self):
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['factory/grader']}}
        done = 0
        for _ in range(8):
            done = self.go()
        return done

    def test_the_cut_over_does_not_end_while_main_lacks_the_protection_and_it_names_what_is_missing(self):
        self.assertEqual(self.to_step_seven(), 6)  # step 7 is the lander: the settings change is still to merge
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        self.assertEqual(self.go(), 7)
        self.assertEqual(self.go(), 7)  # the last step: main is not protected the way the factory needs it
        self.assertIn('main is protected the way the factory needs it', self.lines[-1])
        self.assertIn('not true yet', self.lines[-1])

    def test_with_the_protection_in_place_the_last_step_is_recorded_and_the_cut_over_ends(self):
        self.to_step_seven()
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        self.go()
        self.gh.protection = lambda branch: self.full_protection()
        self.assertEqual(self.go(), 8)


class AD34EarlierStepsAreCheckedAgain(test_cutover.Cutover):
    def five_steps(self):
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        for _ in range(5):
            self.go()
        self.assertEqual(len(cutover.load(self.gh, self.cfg, self.root)['done']), 5)

    def old_work_returns(self):
        pr = self.gh.open_pr(1)
        pr['labels'] = [{'name': 'ready-to-merge'}]  # step 1 stopped being true

    def test_a_later_step_is_not_recorded_while_an_earlier_one_has_stopped_being_true(self):
        self.five_steps()
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['factory/grader']}}
        self.old_work_returns()
        self.assertEqual(self.go(), 5)  # step 6 would be true, but step 1 is not any more
        self.assertIn('step 1 is not true any more', self.lines[-1])
        self.assertEqual(len(self.mark()['done']), 5)

    def test_the_page_says_it_first_until_it_is_true_again(self):
        from sfk import page

        self.five_steps()
        self.old_work_returns()
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertIn('Cut-over step 1 is not true any more', data['first'][0])
        self.assertEqual(data['first'][0].count('Cut-over step'), 1)
        self.gh.prs.clear()
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if 'Cut-over step' in x], [])


class AD36TheWayBack(test_cutover.Cutover):
    def test_back_undoes_the_checklist_and_the_page_says_so_until_it_is_started_again(self):
        from sfk import page

        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        for _ in range(3):
            self.go()
        self.assertEqual(len(self.mark()['done']), 3)
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        self.assertEqual(self.mark()['done'], [])
        self.assertTrue(any('undone' in x for x in self.lines), self.lines)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('The cut-over was undone' in x for x in data['first']), data['first'])
        self.assertEqual(self.go(), 1)  # starts again from step 1
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertFalse(any('The cut-over was undone' in x for x in data['first']))

    def test_while_main_still_says_the_factory_lands_the_page_says_so(self):
        from sfk import page

        self.on_main(lander='factory')
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('the factory still lands: undo the cut-over again' in x for x in data['first']))
        self.assertFalse(any('the old process lands again' in x for x in data['first']))

    def test_the_command_line_has_the_flag(self):
        import subprocess
        import sys

        script = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        out = subprocess.run([sys.executable, str(script), 'cutover', '--help'], capture_output=True, text=True).stdout
        self.assertIn('--back', out)


class AD36AnUnreadableRecordHoldsAndSaysWhy(test_cutover.Lander):
    def test_an_approved_change_is_held_not_handed_to_the_old_queue_and_the_page_says_why(self):
        from adoption import cutover as co

        from sfk import page

        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        p.gh.comment(7, co.MARK + 'not json at all -->\nbroken')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertEqual([x for x in p.gh.log if x[0] == 'label'], [])  # nothing goes to a queue that may be frozen
        self.assertNotIn('T1', p.landed())
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('cut-over record' in x and 'cannot be read' in x for x in data['first']), data['first'])


class AD38TheOwnerReadsTheStepsInWords(test_cutover.Cutover):
    def test_the_page_says_what_is_done_what_is_next_who_does_it_and_what_is_held(self):
        from sfk import page

        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        self.go()
        self.go()
        self.cfg['accounts']['merger'] = 'bot-merge'  # the machine's account makes the mark; the page reads it there
        pr = self.gh.open_pr(5, head='b' * 40)  # an approved change the machine holds until the cut-over ends
        self.gh.post_status(
            pr['head']['sha'],
            'factory/merge',
            'pending',
            'ready; lands after the cut-over',
            creator='bot-merge',
        )
        self.gh.open_pr(6, author='old-agent')  # step 3 is not true: the old agents still have a change open
        self.go()
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The cut-over is at step 3 of')]
        self.assertIn('Done: the old queue is frozen', line)
        self.assertIn("the old queue's last run has finished", line)
        self.assertIn('Next: the old agents have stopped', line)
        self.assertIn('the owner: switch the old agents off', line)
        self.assertIn('Held until it ends: #105.', line)


class AD40WhatIsLeftOfTheOldProcess(test_cutover.Lander):
    def finished_project(self):
        from adoption import cutover as co

        p = self.project(
            lander='factory',
            old_queue_label='ready-to-merge',
            old_queue_workflow='Old queue',
            old_agent_accounts=['old-agent'],
        )
        co.save(p.gh, p.cfg(), p.root, {'done': [{'step': i + 1} for i in range(len(co.STEPS))]})
        from adoption import adopt

        adopt_path = adopt.AS_IS
        p.main_commit(
            'the old queue workflow is still there and adoption was recorded',
            {
                '.github/workflows/old.yml': "name: 'Old queue'\non: push\n",  # quoted, as YAML often is
                adopt_path: {'open_pull_requests': [{'number': 105, 'ours': False}]},
            },
        )
        theirs = p.gh.open_pr(5, author='old-agent')
        theirs['head']['ref'] = 'feature/old-work'
        p.gh.open_pr(9, author='teammate')  # opened long after the cut-over: not the old process's
        p.gh.open_pr(7, author='old-agent')  # an old agent's, opened after adoption was recorded: still left over
        return p

    def test_the_page_lists_what_is_left_each_with_what_to_do_and_no_card_is_opened_for_what_no_build_may_change(self):
        from sfk import page

        p = self.finished_project()
        self.machine(p)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The old process is not gone')]
        for part in ('pull request #105 by old-agent', 'close it', 'the workflow Old queue', 'you can remove it'):
            self.assertIn(part, line)
        self.assertNotIn('#109', line)  # a teammate's later pull request is nobody's leftover
        self.assertIn('does harm while the old queue is frozen', line)
        self.assertNotIn('.github', line)  # no path a build is refused is named as something to change
        self.assertEqual([i for i in p.gh.issues_all('factory') if 'retire-old-process' in i['body']], [])

    def test_the_cut_over_opens_the_settings_change_and_no_card_asks_for_what_a_build_may_not_do(self):
        import json

        from fake import FakeGitHub

        p = self.finished_project()
        self.machine(p)
        self.assertEqual(
            p.gh.issues_all('factory'), []
        )  # a card would ask for .github, a label and closed pull requests
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main']['.factory/config.json'] = json.dumps({'repo': 'acme/widgets', 'old_queue_label': 'x'})
        co = __import__('adoption.cutover', fromlist=['x'])
        co.run(p.gh, p.cfg(), p.root, out=lambda *_: None, builder=builder)
        (opened,) = builder.created_prs
        saved = json.loads(builder.pushed[opened['head']]['.factory/config.json'])
        self.assertEqual((saved['old_queue_label'], saved['old_agent_accounts']), ('', []))

    def test_nothing_is_listed_while_the_cut_over_is_still_under_way(self):
        from adoption import cutover as co

        p = self.finished_project()
        co.save(p.gh, p.cfg(), p.root, {'done': [{'step': 1}]})
        self.assertEqual(co.leftovers(p.gh, p.cfg(), p.root), [])


class AD34AFoundSecretIsAlwaysBeforeTheCutOverLine(AD34EarlierStepsAreCheckedAgain):
    def test_a_found_secret_comes_first_and_the_cut_over_line_after_it(self):
        from sfk import page

        self.five_steps()
        self.old_work_returns()
        with mock.patch.object(page.adopt, 'observed_findings', lambda *a, **k: ['A secret was found in #3']):
            _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        kinds = [i for i, x in enumerate(data['first']) if 'secret' in x.lower() or 'Cut-over step' in x]
        self.assertTrue('secret' in data['first'][kinds[0]].lower() and 'Cut-over step' in data['first'][kinds[1]])


class AD14TheFactorysOwnChangeNeverBlocksTheCutOver(test_cutover.Lander):
    def test_the_old_agents_have_stopped_though_the_factory_holds_one_approved_change_of_its_own(self):
        from adoption import cutover as co

        p = self.project(
            lander='old',
            old_queue_label='ready-to-merge',
            old_queue_workflow='queue',
            old_agent_accounts=['bot-build'],  # an account the factory also builds with
        )
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=('ready-to-merge',))
        pr['labels'] = [{'name': 'ready-to-merge'}]  # the old queue's label is on it too
        p.gh.workflow_runs = lambda sha: [{'name': 'queue', 'status': 'completed'}]
        for _ in range(4):
            co.run(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(len(co.load(p.gh, p.cfg(), p.root)['done']), 4)  # past step 3, with its own change open

    def test_a_change_of_the_old_agent_that_is_not_the_factorys_still_blocks(self):
        from adoption import cutover as co

        p = self.project(
            lander='old', old_queue_label='x', old_queue_workflow='queue', old_agent_accounts=['old-agent']
        )
        theirs = p.gh.open_pr(5, author='old-agent')
        theirs['head']['ref'] = 'feature/old-work'
        p.gh.workflow_runs = lambda sha: [{'name': 'queue', 'status': 'completed'}]
        for _ in range(4):
            co.run(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(len(co.load(p.gh, p.cfg(), p.root)['done']), 2)

    def test_a_change_of_the_old_agent_blocks_whatever_the_case_or_the_at_sign_of_the_name_given(self):
        from adoption import cutover as co

        for given in (['@Old-Agent'], [' old-agent '], ['OLD-AGENT', 'old-agent']):
            with self.subTest(given=given):
                p = self.project(
                    lander='old', old_queue_label='x', old_queue_workflow='queue', old_agent_accounts=given
                )
                theirs = p.gh.open_pr(5, author='old-agent')
                theirs['head']['ref'] = 'feature/old-work'
                p.gh.workflow_runs = lambda sha: [{'name': 'queue', 'status': 'completed'}]
                for _ in range(4):
                    co.run(p.gh, p.cfg(), p.root, out=lambda *_: None)
                self.assertEqual(len(co.load(p.gh, p.cfg(), p.root)['done']), 2)  # stopped at step 3, as it must

    def test_the_names_are_one_set_whatever_their_spelling(self):
        from adoption import cutover as co

        self.assertEqual(co.old_agents({'old_agent_accounts': ['@A-B', ' a-b', 'A-b[bot]', '']}), {'a-b', 'a-b[bot]'})


class AD33ProtectComesAfterTheLander(test_cutover.Cutover):
    def protect(self):
        from onboarding import setup

        return setup.protect(self.cfg, apply=False, out=lambda *_: None, gh=self.gh, root=self.root)

    def test_protect_waits_for_the_lander_and_runs_once_main_says_factory(self):
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        with self.assertRaises(FactoryError) as e:
            self.protect()
        self.assertIn('lander is old', str(e.exception))
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        self.protect()  # the settings change is merged before main needs the factory's checks: no deadlock


class AuditorNoOldProcessAtAllCanFinish(AD33MainIsProtectedAsTheFactoryNeedsIt):
    def test_a_project_with_no_old_queue_workflow_or_agents_reaches_the_end(self):
        for k in ('old_queue_label', 'old_queue_workflow', 'old_agent_accounts', 'old_checks'):
            self.settings[k] = '' if k != 'old_agent_accounts' else []
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: self.full_protection()
        self.go()
        self.assertEqual(self.go(), 0)  # nothing named, and nobody has said there is none
        for kind in ('label', 'workflow', 'agents'):  # the owner says so, typed at a terminal
            with mock.patch('sys.stdin.isatty', return_value=True):
                cutover.say_none(self.gh, self.cfg, self.root, kind, ask=lambda q, k=kind: 'there is no old ' + k)
        for _ in range(7):
            self.go()
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        self.go()
        self.go()
        self.assertEqual(len(self.mark()['done']), len(cutover.STEPS), self.lines)
        self.assertTrue(any('nothing to freeze' in x for x in self.lines))


class AD38FromTheMomentAdoptionIsRecorded(test_cutover.Cutover):
    def test_the_page_shows_the_first_step_and_who_does_it_before_any_step_is_done(self):
        from adoption import adopt

        from sfk import page

        self.commit(self.root, adopt.AS_IS, json.dumps({'open_pull_requests': []}), 1_800_000_050)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The cut-over is at step 1 of')]
        self.assertIn('Done: nothing yet', line)
        self.assertIn('Next: the old queue is frozen', line)
        self.assertIn('the owner: take the old queue label off', line)

    def test_the_page_names_the_timed_workflow_that_holds_step_one(self):
        from adoption import adopt

        from sfk import page

        self.commit(self.root, adopt.AS_IS, json.dumps({'open_pull_requests': []}), 1_800_000_050)
        timed = "on: {schedule: [{cron: '0 3 * * *'}]}\njobs:\n  m:\n    steps:\n      - run: gh pr merge 1\n"
        self.commit(self.root, '.github/workflows/nightly.yml', timed, 1_800_000_060)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The cut-over is at step 1 of')]
        self.assertIn('Not yet: main still has workflows on a timer that nothing shows harmless (nightly.yml)', line)

    def test_before_adoption_is_recorded_there_is_nothing_to_say(self):
        from sfk import page

        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if x.startswith('The cut-over is at step')], [])


CASES = (
    AD33MainIsProtectedAsTheFactoryNeedsIt,
    AD34EarlierStepsAreCheckedAgain,
    AD34AFoundSecretIsAlwaysBeforeTheCutOverLine,
    AD36TheWayBack,
    AD36AnUnreadableRecordHoldsAndSaysWhy,
    AD38TheOwnerReadsTheStepsInWords,
    AD40WhatIsLeftOfTheOldProcess,
    AD14TheFactorysOwnChangeNeverBlocksTheCutOver,
    AD33ProtectComesAfterTheLander,
    AuditorNoOldProcessAtAllCanFinish,
    AD38FromTheMomentAdoptionIsRecorded,
)
for _case in CASES:
    _case.__slow__ = False  # a guard's proof is in the fast set, whatever the base class says


def load_tests(loader, tests, pattern):  # only this file's own tests
    suite = unittest.TestSuite()
    for case in CASES:
        suite.addTests(case(n) for n in vars(case) if n.startswith('test_'))
    return suite


if __name__ == '__main__':
    unittest.main()
