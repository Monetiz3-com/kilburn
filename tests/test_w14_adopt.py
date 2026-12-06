"""Each through the real entry, each seen to fail when its guarded
line is removed (the report names the line). Nothing here is run in a real account."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from management import choicewords
from onboarding import setup

from fake import CFG, FakeGitHub  # noqa: F401  (puts scripts/ on the path)
from repo_helpers import failing_server, server
from sfk import mergejob
from sfk.common import FactoryError


def project(rules, files=None):
    from test_mergejob import FEATURE, Project

    p = Project(dict({'page_issue': 7}, **rules), files=files or FEATURE)
    p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
    mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
    return p


class AD9ProtectWaitsForTheCutOver(unittest.TestCase):
    """AD9 (and AD35): while the old process lands work, `protect` refuses and `doctor` does not suggest it; both read
    main's word, not the local settings."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_set_up_of_an_existing_project_writes_that_the_old_process_lands(self):
        from onboarding import wizard
        from test_audit_setup_key import ANSWERS

        from helpers import repo_with_origin

        _, root = repo_with_origin()
        github = FakeGitHub()
        github.add_issue(7, 'old', labels=('factory-page',), title='Page')  # the page issue set-up publishes
        mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []).start()
        mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)).start()
        wizard.run(
            root,
            out=lambda *_: None,
            answers=dict(ANSWERS, project='existing', checks_on='runner'),
            env={},
            gh=(github, github),
        )
        self.assertEqual(json.loads((root / '.factory/config.json').read_text())['lander'], 'old')

    def test_protect_refuses_when_main_says_the_old_process_lands_whatever_the_local_file_says(self):
        p = project({'lander': 'old'})
        local = dict(p.cfg(), lander='factory')  # the owner's working copy says otherwise
        with self.assertRaises(FactoryError) as caught:
            setup.protect(local, apply=True, out=lambda *_: None, gh=FakeGitHub(), root=p.root)
        self.assertIn('the old queue still lands changes', str(caught.exception))
        self.assertIn('step 8', str(caught.exception))  # where protection comes, as the set-up skill says too

    def test_protect_says_its_settings_in_plain_lines_and_json_only_when_asked(self):
        p = project({'lander': 'factory', 'owners': []})
        plain, raw = [], []
        setup.protect(p.cfg(), out=plain.append, gh=FakeGitHub(), root=p.root)
        setup.protect(p.cfg(), out=raw.append, gh=FakeGitHub(), root=p.root, as_json=True)
        text, js = '\n'.join(plain), '\n'.join(raw)
        self.assertNotIn('{', text)
        self.assertIn('approving review', text)
        self.assertIn('{', js)
        self.assertIn('required_pull_request_reviews', js)

    def test_the_set_up_skill_says_protect_waits_for_step_8_in_observe_mode(self):
        from pathlib import Path

        skill = (Path(__file__).resolve().parent.parent / 'skills' / 'flow' / 'setup.md').read_text()
        self.assertIn('step 8 of `factory cutover`', ' '.join(skill.split()))

    def test_protect_goes_on_once_main_says_the_factory_lands(self):
        p = project({'lander': 'factory', 'owners': []})
        lines = []
        setup.protect(dict(p.cfg(), lander='old'), apply=False, out=lines.append, gh=FakeGitHub(), root=p.root)
        self.assertTrue(any('looked only: nothing was changed' in x for x in lines), lines)

    def test_doctor_does_not_ask_for_protection_while_the_old_process_lands(self):
        p = project({'lander': 'old'})
        lines = []
        bad = setup.merge_checks(dict(p.cfg(), lander='factory'), lines.append, gh=p.gh, root=p.root)
        self.assertNotIn('protection', ' '.join(map(str, bad)))
        self.assertTrue(any('left as they are while the old process lands' in x for x in lines), lines)
        self.assertFalse(any('protect' in x and 'PROBLEM' in x for x in lines), lines)

    def test_doctor_asks_for_protection_when_the_factory_lands(self):
        p = project({'lander': 'factory'})
        lines = []
        setup.merge_checks(p.cfg(), lines.append, gh=p.gh, root=p.root)
        self.assertTrue(any('PROBLEM' in x and 'protect' in x for x in lines), lines)


if __name__ == '__main__':
    unittest.main()


class AD10AdoptStartsTheServicesAndSaysAFailingGateFirst(unittest.TestCase):
    """AD10: adopt starts the test services as the gate does; a gate that fails on main as it is, and services that
    do not start, are the first thing it says, in words."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    @staticmethod
    def first(lines):
        """The first thing adopt says about what it found: its lines that say what it is doing end in '...'."""
        return [x for x in lines if not x.endswith('...')][0]

    def adopt(self, **rules):
        from adoption import adopt

        p = project(rules)
        lines = []
        adopt.run(p.root, p.cfg(), p.gh, out=lines.append)
        return lines, json.loads((p.root / adopt.AS_IS).read_text())

    def test_a_gate_that_needs_the_servers_passes_because_adopt_started_them(self):
        import tempfile
        from pathlib import Path

        from test_release import script

        flag = Path(tempfile.mkdtemp()) / 'up'
        lines, facts = self.adopt(
            test_cmd='test -f "%s"' % flag,
            gate_servers=['db'],
            _servers={
                'db': server(
                    script('touch "%s"; exec sleep 300' % flag),
                    script('rm -f "%s"' % flag),
                    ready='test -f "%s"' % flag,
                )
            },
        )
        self.assertTrue(all(r['ok'] for r in facts['gate']['runs']), facts['gate'])
        self.assertFalse(flag.exists())  # and they were stopped after
        self.assertFalse(any('fail on main as it is' in x for x in lines), lines)

    def test_a_gate_with_or_and_a_pipe_runs_in_adopt_as_it_runs_in_set_up_and_the_merge_job(self):
        lines, facts = self.adopt(test_cmd='false || echo ok | grep -q ok')
        self.assertTrue(all(r['ok'] for r in facts['gate']['runs']), facts['gate'])
        self.assertFalse(any('fail on main as it is' in x for x in lines), lines)

    def test_a_gate_written_as_a_list_runs_in_adopt_too(self):
        from test_release import script

        lines, facts = self.adopt(test_cmd=[script('test "$1" = "a b"'), 'a b'])
        self.assertTrue(all(r['ok'] for r in facts['gate']['runs']), facts['gate'])

    def test_a_gate_that_fails_on_main_as_it_is_is_the_first_thing_adopt_says(self):
        from test_release import script

        lines, _ = self.adopt(test_cmd=script('echo "3 tests broke" >&2; exit 1'))
        self.assertIn("The project's own tests fail on main as it is", self.first(lines))
        self.assertIn('3 tests broke', self.first(lines))
        self.assertIn('Fix main first', self.first(lines))

    def test_a_gate_whose_program_is_not_installed_in_a_fresh_copy_names_grade_setup_cmd(self):
        # set-up proves the gate with the installed packages linked in; adopt grades a fresh copy of main
        from test_release import script

        lines, _ = self.adopt(test_cmd=script('echo "mytest: not found" >&2; exit 127'))
        self.assertIn('grade_setup_cmd', self.first(lines))
        self.assertIn('npm ci', self.first(lines))

    def test_adopt_says_what_it_is_doing_before_the_long_steps_and_not_all_at_the_end(self):
        # all of its lines used to arrive together after the tests had run twice
        from adoption import adopt

        p = project({'test_cmd': 'true'})
        lines, before_gate = [], []
        real = adopt.gate
        with mock.patch.object(adopt, 'gate', lambda *a: before_gate.append(list(lines)) or real(*a)):
            adopt.run(p.root, p.cfg(), p.gh, out=lines.append)
        self.assertTrue(any('running the project' in x for x in before_gate[0]), before_gate)
        self.assertTrue(any('planning documents' in x for x in before_gate[0]), before_gate)

    def test_servers_that_do_not_start_are_said_first_and_not_called_a_failing_gate(self):
        from test_release import script

        lines, facts = self.adopt(test_cmd='true', **failing_server(script('echo no database >&2; exit 3')))
        self.assertIn('The servers the tests need did not start', self.first(lines))
        self.assertIn('no database', self.first(lines))
        self.assertTrue(facts['gate']['servers_failed'])
        self.assertFalse(any('fail on main as it is' in x for x in lines))


class AD11TheFactorysOwnFilesLandDuringAdoption(unittest.TestCase):
    """AD11 and the third and fourth rulings: while the old process lands work the factory lands nothing of the
    project's (an approved change is "ready; lands after the cut-over"), but its own plan lands, even while observing;
    and the factory's own plan card is the factory's."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def adopting(self, **more):
        import test_mergejob as tm

        from repo_helpers import Project

        rules = {
            'risk_policy': tm.DEFAULTS['risk_policy'],
            'owner_approval': 'every',
            'owners': ['the-owner'],
            'project': 'existing',
            'adoption': 'observe',
            'lander': 'old',
            'page_issue': 7,
        }
        from repo_helpers import manifest

        p = Project(
            dict(rules, **more),
            files=dict(
                tm.FEATURE, **{'README.md': tm.README_TEXT}, **manifest('1', ['src/**'], 'test -f src/feature.txt')
            ),
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        return p, tm

    def opened(self, p, pr, n=1):
        """What the runner does when an agent opens a pull request for card #n: it records it on the card."""
        import copy

        from adoption import adopt

        if n not in p.gh.issues_:
            p.gh.add_issue(n, 'x', labels=('factory',), title='Card %d' % n)
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        runner.comment(
            n,
            'Factory: opened pull request #%d for this card.\n\n%s%d -->' % (pr['number'], adopt.OPENED, pr['number']),
        )
        return pr

    def test_the_factorys_own_plan_lands_while_observing_and_while_the_old_process_lands(self):
        p, tm = self.adopting()
        pr = self.opened(p, p.pr('1.p', tm.PlanAndLessonsPRs.PLAN))
        p.gh.review(pr, 'bot-review', 'APPROVED', tm.PlanAndLessonsPRs.CHECK)
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 1.p', p.run()[0][0])

    def test_an_approved_change_of_the_project_waits_for_the_cut_over_and_is_not_handed_to_the_old_queue(self):
        p, _ = self.adopting(adoption='', old_queue_label='ready-to-merge')
        pr = self.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        line = p.run()[0][0]
        self.assertIn('ready; lands after the cut-over', line)
        self.assertEqual(p.gh.merges, [])
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.issues_.get(pr['number'], {}).get('labels', [])])
        status = mergejob.my_status(p.gh, pr['head']['sha'], mergejob.MERGE, 'bot-merge')
        self.assertEqual(status['description'], 'ready; lands after the cut-over')

    def test_the_hand_over_to_the_old_queue_is_there_only_when_the_project_switches_it_on(self):
        p, _ = self.adopting(adoption='', old_queue_label='ready-to-merge', old_queue_handover=True)
        pr = self.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('handed to the old queue', p.run()[0][0])

    def test_a_plan_card_the_runner_opened_counts_on_an_existing_project_and_a_strangers_does_not(self):
        from adoption import adopt

        p, _ = self.adopting()
        p.gh.add_issue(11, 'x', labels=('factory', 'plan'), title='Plan: PRD', author='runner-person')
        p.gh.add_issue(12, 'x', labels=('factory', 'plan'), title='Plan: PRD', author='a-stranger')
        p.gh.add_issue(13, 'x', labels=('factory',), title='Something', author='runner-person')
        got = [i['number'] for i in adopt.cards(p.gh, p.cfg(), p.gh.issues_all('factory'))]
        self.assertEqual(got, [11])

    def test_the_page_says_how_many_approved_changes_land_after_the_cut_over(self):
        from sfk import page

        p, _ = self.adopting(adoption='', old_queue_label='ready-to-merge')
        pr = self.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        p.run()
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(
            any('1 approved change ready; lands after the cut-over' in n for n in data['first']), data['first']
        )


class AD12WorkTheOldQueueLandedIsLanded(unittest.TestCase):
    """AD12: a factory pull request that GitHub shows merged is landed, whoever merged it and whatever its merge
    message says."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def merged_by_the_old_queue(self, author='bot-build'):
        p = project({})
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for ctx in ('factory/scan', 'factory/test', 'factory/grader', 'factory/review'):
            mine = 'runner-person' if ctx in ('factory/scan', 'factory/test') else None  # the checks are the runner's
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok', creator=mine)
        p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no task line in this message')
        pr['user'] = {'login': author}
        return p, pr

    def test_the_history_alone_does_not_know_it_but_the_kit_counts_it_landed(self):
        from adoption import adopt

        from sfk import tasks

        p, _ = self.merged_by_the_old_queue()
        self.assertNotIn('T1', tasks.landed(p.root, 'origin/main'))
        self.assertIn('T1', adopt.landed(p.gh, p.cfg(), p.root, 'origin/main'))

    def test_the_page_lists_it_as_landed(self):
        from sfk import page

        p, _ = self.merged_by_the_old_queue()
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('T1', data['landed'])

    def test_a_merged_pull_request_of_a_person_is_not_the_factorys_landing(self):
        from adoption import adopt

        p, pr = self.merged_by_the_old_queue(author='a-person')
        self.assertNotIn('T1', adopt.landed(p.gh, p.cfg(), p.root, 'origin/main'))


class AD13TheProjectsOwnFailingChecksAreToldInWords(unittest.TestCase):
    """AD13: the first lines of each failing outside check go to the page in words, and to the agent with the retry (the
    retry's own test is test_runner's `a_retry_after_failed_checks_shows_the_check_summary_and_log_tail`)."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_failing_check_of_the_old_process_is_named_with_its_first_line_on_the_page(self):
        from repo_helpers import manifest
        from sfk import page

        p = project({}, files=manifest('1', ['src/**'], 'true'))
        pr = p.pr('1', {'src/a.txt': 'x\n'})
        head = pr['head']['sha']
        p.gh.add_issue(1, 'x', labels=('factory', 'stage/build'), title='Card 1')
        p.gh.land_spec(1)
        runner = __import__('copy').copy(p.gh)
        runner.me = 'runner-person'
        runner.comment(1, __import__('sfk.runner', fromlist=['x']).state_body({}))
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(head, ctx, 'success', 'runner gate')
        p.gh.runs.setdefault(head, []).append(
            {'name': 'format-check', 'status': 'completed', 'conclusion': 'failure', 'app': {'slug': 'github-actions'}}
        )
        p.gh.runs[head][-1]['output'] = {'title': 'prettier found 3 files not formatted', 'summary': 'src/a.txt'}
        p.gh.post_status(head, 'old-queue/ready', 'failure', 'the old queue wants the label first')
        _, data = page.compute(
            p.root, dict(p.cfg(), required_checks=['format-check']), p.gh, {'failing': [], 'ok': True}
        )
        row = next(c for c in data['cards'] if c['n'] == 1)
        self.assertIn('format-check: prettier found 3 files not formatted', row['blocker'])
        self.assertIn('the builder is told the same lines', row['blocker'])

    def test_the_retry_carries_each_failing_outside_check_with_its_lines(self):
        from evidencewords import retry

        from repo_helpers import manifest

        p = project({}, files=manifest('1', ['src/**'], 'true'))
        pr = p.pr('1', {'src/a.txt': 'x\n'})
        head = pr['head']['sha']
        p.gh.runs.setdefault(head, []).append(
            {'name': 'format-check', 'status': 'completed', 'conclusion': 'failure', 'app': {'slug': 'github-actions'}}
        )
        p.gh.runs[head][-1]['output'] = {'title': 'prettier found 3 files not formatted', 'summary': 'src/a.txt'}
        p.gh.post_status(head, 'old-queue/ready', 'failure', 'the old queue wants the label first')
        items = retry.retry_items(p.gh, {'number': pr['number'], 'head': head})
        by = {i['name']: i for i in items}
        self.assertIn('prettier found 3 files not formatted', by['format-check']['summary'])
        self.assertEqual(by['old-queue/ready']['description'], 'the old queue wants the label first')


class AD14TheCutOverPausesTheQueueAndAClosedPullRequestCanBeRetried(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_while_the_cut_over_is_under_way_the_queue_opens_nothing_and_the_page_says_so(self):
        from adoption import cutover

        from sfk import page, queue

        p = project({'old_queue_label': 'ready-to-merge'})
        cutover.save(p.gh, p.cfg(), p.root, {'done': [{'step': 1, 'at': '2030-01-01T09:00:00Z'}]})  # step 1 is done
        lines = queue.run(p.root, p.cfg(), p.gh, out=lambda *_: None)
        self.assertIn('the cut-over is at step 2', lines[0])
        self.assertIn('paused', lines[0])
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any("the factory's queue is paused" in n for n in data['first']), data['first'])

    def test_a_queue_with_no_cut_over_under_way_is_not_paused(self):
        from sfk import queue

        p = project({})
        self.assertNotIn('paused', ' '.join(queue.run(p.root, p.cfg(), p.gh, out=lambda *_: None)))


class AD14ClosedByHand(unittest.TestCase):
    """A pull request the factory opened and a person closed parks the card with a retry; a person's own is history."""

    def setUp(self):
        import test_runner

        self.r = test_runner.RunnerTest('test_a_failed_tick_is_logged_and_the_loop_goes_on_with_backoff')
        self.r.setUp()
        self.addCleanup(self.r.doCleanups)
        self.test_runner = test_runner

    def build_pr_closed(self, author=None):
        r, tr = self.r, self.test_runner
        r.gh.add_issue(1, tr.CARD)
        r.gh.land_spec(1)
        w = tr.World(r.gh)
        closed = []

        def build_then_a_person_closes_it(text):
            ok = w._push(1, spec=False)
            pr = [p for p in r.gh.prs if p['head']['ref'] == 'task/1'][-1]
            pr['state'] = 'closed'
            if author:
                pr['user'] = {'login': author}
            closed.append(pr)
            return ok

        w.behave['builder'] = build_then_a_person_closes_it
        r.ticks(w, 4)
        return w, closed[0]

    def test_the_factorys_pull_request_closed_by_hand_parks_the_card_with_retry_and_drop(self):
        from sfk import flow

        w, pr = self.build_pr_closed()
        self.r.ticks(w, 3)
        _, state = flow.read_state(self.r.gh.comments(1), self.r.gh.login())
        self.assertEqual(state['parked_why'], 'closed')
        self.assertEqual(flow.allowed_choices(state), ['drop', 'retry'])
        said = choicewords.choices_text(1, state, self.r.cfg)
        self.assertIn('A pull request of this card was closed', said)  # and says who, if GitHub does; never "by hand"
        self.assertNotIn('by hand', said)

    def test_retry_builds_again_on_a_new_pull_request_and_does_not_park_again_on_the_old_one(self):
        from sfk import flow, runner

        w, pr = self.build_pr_closed()
        self.r.ticks(w, 3)
        runner.release(self.r.gh, self.r.cfg, 1, choice='retry')
        w.behave['builder'] = lambda text: w._push(1, spec=False)  # and this time nobody closes it
        self.r.ticks(w, 4)
        _, state = flow.read_state(self.r.gh.comments(1), self.r.gh.login())
        self.assertNotEqual(state.get('parked_why'), 'closed')
        self.assertEqual(state.get('closed_ok'), pr['number'])

    def test_a_pull_request_a_person_opened_and_closed_is_history_and_parks_nothing(self):
        from sfk import flow

        w, pr = self.build_pr_closed(author='a-person')
        self.r.ticks(w, 3)
        _, state = flow.read_state(self.r.gh.comments(1), self.r.gh.login())
        self.assertNotEqual(state.get('parked_why'), 'closed')


class AD15EachMarkIsReadByTheAccountThatMakesIt(unittest.TestCase):
    """AD15: the page computed by the runner offers the release the machine staged."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_page_computed_by_the_runner_offers_a_release_the_machine_staged(self):
        import copy
        import tempfile
        from pathlib import Path

        from test_release import script

        from sfk import page

        tmp = Path(tempfile.mkdtemp())
        p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(tmp / 'records'),
                'staging_cmd': script('true'),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            }
        )
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # the machine's account stages main
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'  # the page is computed by the runner, which made none of these marks
        _, data = page.compute(p.root, p.cfg(), runner, {'failing': [], 'ok': True})
        self.assertEqual([i['values'] for i in data['waiting'] if i['item'].startswith('release/')], [['promote']])

    def test_a_status_by_a_stranger_is_still_not_believed(self):
        import copy

        from sfk import release

        p = project({})
        sha = p.main_commit('x')
        p.gh.me = 'a-stranger'
        p.gh.post_status(sha, release.STAGING, 'success', 'verified')
        p.gh.me = 'bot-merge'
        self.assertIsNone(release.status_of(copy.copy(p.gh), sha, release.STAGING, p.cfg()))


class AD16HealthCountsOnlyWhatTheFactoryCreated(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_the_old_processs_open_pull_requests_are_not_counted_against_the_factory(self):
        from reporting import health

        p = project({})
        ours = p.pr('T1', {'src/feature.txt': 'done\n'})
        theirs = p.gh.open_task_pr('feature/old-work', ours['head']['sha'], 'by the old process', author='a-person')
        for pr in (ours, theirs):
            pr['created_at'] = '2020-01-01T00:00:00Z'  # open for years
        everything = health.github_readings(p.gh, 'main', 1_900_000_000, ())[0]
        mine = health.github_readings(p.gh, 'main', 1_900_000_000, (), p.cfg())[0]
        self.assertEqual(sorted(everything['open_prs_over_2_days']), sorted([ours['number'], theirs['number']]))
        self.assertEqual(mine['open_prs_over_2_days'], [ours['number']])  # only the factory's own is its to answer for

    def test_the_old_processs_decision_issues_are_not_the_factorys_to_answer(self):
        from reporting import health

        p = project({})
        p.gh.add_issue(31, 'a design choice, no default line', labels=('decision',), author='a-person')
        p.gh.add_issue(32, 'a design choice, no default line', labels=('decision',), author=p.gh.me)
        everything = health.github_readings(p.gh, 'main', 1_900_000_000, ())[0]
        mine = health.github_readings(p.gh, 'main', 1_900_000_000, (), p.cfg())[0]
        self.assertEqual(sorted(everything['decisions_without_default']), [31, 32])
        self.assertEqual(mine['decisions_without_default'], [32])
        self.assertEqual(mine['decisions_past_deadline'], [32])

    def test_the_old_teams_branches_are_not_counted_once_the_project_is_adopted(self):
        import os
        from unittest import mock as m

        from reporting import health

        p = project({'project': 'existing'})
        from repo_helpers import git_

        def branch_by(name, who):  # a branch whose tip was written by `who`, long ago
            p.branch(name, {name.replace('/', '_') + '.txt': 'x\n'})
            git_(p.root, 'checkout', '-q', '-B', 'tmp', 'origin/' + name)
            with m.patch.dict(os.environ, {'GIT_COMMITTER_DATE': '2020-01-01T00:00:00Z'}):
                git_(
                    p.root, 'commit', '--amend', '--no-edit', '--author=%s <a@b.c>' % who, '--date=2020-01-01T00:00:00Z'
                )
            git_(p.root, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + name)
            git_(p.root, 'checkout', '-q', '-f', 'main')

        branch_by('wip/old-teams-work', 'An Old Dev')
        branch_by('wip/the-factorys-work', p.cfg()['accounts']['builder'])
        everything = health.local_readings(p.root, 'main', 1_900_000_000)['custody_refs_older_than_24h']
        mine = health.local_readings(p.root, 'main', 1_900_000_000, dict(p.cfg(), project='existing'))[
            'custody_refs_older_than_24h'
        ]
        self.assertEqual(sorted(everything), ['wip/old-teams-work', 'wip/the-factorys-work'])
        self.assertEqual(mine, ['wip/the-factorys-work'])

    def test_the_page_reads_health_with_that_rule(self):
        from sfk import page

        p = project({})
        ours = p.pr('T1', {'src/feature.txt': 'done\n'})
        theirs = p.gh.open_task_pr('feature/old-work', ours['head']['sha'], 'by the old process', author='a-person')
        for pr in (ours, theirs):
            pr['created_at'] = '2020-01-01T00:00:00Z'
        body, _ = page.compute(p.root, p.cfg(), p.gh)
        self.assertIn('open_prs_over_2_days: 1)', body)


class AD17AMissingSettingThatNothingUsesStopsNothing(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def staged(self, **rules):
        from test_release import script

        p = project(dict({'test_cmd': 'true', 'staging_cmd': script('true')}, **rules))
        calls = []
        real = __import__('sfk.services', fromlist=['x']).fetch
        mock.patch('sfk.services.fetch', lambda cfg, name: calls.append(name) or real(cfg, name)).start()
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return p, calls

    def test_with_no_service_needing_a_secret_the_secret_command_is_never_asked_for(self):
        from test_release import script

        p, calls = self.staged(
            verify_cmd=script('true'),
            services=[{'name': 'aws', 'for': 'hosting', 'environment': 'production', 'secret': 'AWS_PROD_KEY'}],
        )
        from sfk import release

        main = release.main_versions(p.root, p.cfg())[0]
        self.assertEqual(release.status_of(p.gh, main, release.STAGING, p.cfg())['state'], 'success')
        self.assertEqual(calls, [])  # staging asked for no secret: the only service is production's

    def test_a_missing_verify_command_is_said_on_the_page_and_pauses_no_landing(self):
        from sfk import page, release

        p, _ = self.staged()  # staging_cmd is set and verify_cmd is not
        main = release.main_versions(p.root, p.cfg())[0]
        self.assertTrue(release.status_of(p.gh, main, release.STAGING, p.cfg())['description'].endswith(' is not set'))
        self.assertEqual(release.paused(p.gh, p.cfg(), p.root), '')  # landings are not paused for a setting
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('verify_cmd is not set' in n for n in data['first']), data['first'])

    def test_a_staging_that_really_failed_still_pauses_landings(self):
        from test_release import script

        from sfk import release

        p, _ = self.staged(verify_cmd=script('exit 1'))
        self.assertIn('staging failed', release.paused(p.gh, p.cfg(), p.root))


class AD26ASecretIsNotForgottenWhenTheOldQueueLandsIt(unittest.TestCase):
    TOKEN = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'

    def setUp(self):
        import tempfile
        from pathlib import Path

        from test_mergejob import FEATURE, Project

        self.addCleanup(mock.patch.stopall)
        from test_audit_setup_key import keypair

        self.tmp = Path(tempfile.mkdtemp())
        self.key = keypair(self.tmp, 'owner')
        self.p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'adoption': 'observe',
                'checks_on': 'machine',
                'approval_public_key': str(self.key[1]),
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
                'approval_applied': str(self.tmp / 'applied'),
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def data(self):
        from sfk import page

        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})[1]

    def observed_then_landed_by_the_old_queue(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % self.TOKEN})
        for ctx in ('factory/scan', 'factory/test'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        self.machine()  # observing: the scan finds it
        self.assertTrue(any('secret' in n for n in self.data()['first']))
        for ctx in ('factory/scan', 'factory/test', 'factory/grader', 'factory/review'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok')
        self.p.gh.merge_pr(
            pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no factory line'
        )  # the old queue
        return pr

    def test_the_finding_stays_on_the_page_after_the_old_queue_landed_the_change(self):
        self.observed_then_landed_by_the_old_queue()
        self.machine()
        shown = [n for n in self.data()['first'] if 'secret' in n]
        self.assertEqual(len(shown), 1, self.data()['first'])
        self.assertIn('landed', shown[0])

    def test_the_owner_records_it_as_handled_and_it_goes(self):
        self.observed_then_landed_by_the_old_queue()
        self.machine()
        (item,) = [i for i in self.data()['waiting'] if i['item'].startswith('finding/')]
        self.assertEqual(item['values'], ['handled'])
        import base64
        import subprocess
        import sys
        from pathlib import Path

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
        import approve_handler

        def sign(message):
            out = subprocess.run(
                ['openssl', 'dgst', '-sha256', '-sign', str(self.key[0])],
                input=message,
                check=True,
                capture_output=True,
            ).stdout
            return base64.b64encode(out).decode()

        ok, why = approve_handler.handle(
            {'identity': 'the-owner', 'item': item['item'], 'version': item['version'], 'value': 'handled'},
            approve_handler.DirStore(self.tmp / 'records'),
            self.data(),
            allowed=['the-owner'],
            now='2030-01-01T10:00:00Z',
            sign=sign,
        )
        self.assertTrue(ok, why)
        self.machine()
        self.assertEqual([n for n in self.data()['first'] if 'secret' in n], [])
        self.assertEqual([i for i in self.data()['waiting'] if i['item'].startswith('finding/')], [])

    def test_what_the_old_queue_lands_is_scanned_even_when_the_factory_never_saw_the_change(self):
        self.machine()  # the first pass notes where main is
        self.p.main_commit('landed by the old queue', {'src/config.txt': 'token = %s\n' % self.TOKEN})
        self.machine()
        shown = [n for n in self.data()['first'] if 'secret' in n]
        self.assertEqual(len(shown), 1, self.data()['first'])
        self.assertIn('on main now', shown[0])

    def test_a_secret_added_and_removed_between_two_passes_is_still_told(self):
        self.machine()
        self.p.main_commit('a key by mistake', {'src/config.txt': 'token = %s\n' % self.TOKEN})
        self.p.main_commit('and taken out again', {'src/config.txt': 'token = none\n'})  # the net change is empty
        self.machine()
        shown = [n for n in self.data()['first'] if 'secret' in n]
        self.assertEqual(len(shown), 1, self.data()['first'])  # it is in main's history, so the owner must know
        self.assertNotIn('on main now', shown[0])  # main's files hold nothing: the page says where it is instead
        self.assertIn("stays in main's history", shown[0])
        self.assertIn('Replace that key at its service', shown[0])
        self.assertRegex(shown[0], r'in a commit that landed on main \([0-9a-f]{12}\)')

    def test_two_ordinary_commits_between_two_passes_tell_nothing(self):
        self.machine()
        self.p.main_commit('one', {'src/a.txt': 'a\n'})
        self.p.main_commit('two', {'src/a.txt': 'b\n'})
        self.machine()
        self.assertEqual([n for n in self.data()['first'] if 'secret' in n], [])


class AD27TheRulesOnMainAreRefusedAndThePageSaysSo(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_settings_change_that_breaks_the_rules_gives_a_page_that_says_the_factory_is_stopped_and_why(self):
        import json

        from sfk.common import FactoryError

        p = project({})
        local = p.cfg()  # what the machine started with
        cfg = json.loads((p.root / '.factory/config.json').read_text())
        p.main_commit(
            'a bad settings change', {'.factory/config.json': dict(cfg, risk_policy={'security': 'nonsense'})}
        )
        with self.assertRaises(FactoryError):
            mergejob.machine_once(p.gh, local, p.root, out=lambda *_: None)
        body = p.gh.issues_[7]['body']
        self.assertIn('The factory is stopped', body)
        self.assertIn('risk_policy must map labels', body)
        self.assertIn('Undo the settings change that broke them', body)

    def test_once_main_is_fixed_the_next_pass_writes_the_page_again(self):
        import json

        p = project({})
        local = p.cfg()  # what the machine started with
        cfg = json.loads((p.root / '.factory/config.json').read_text())
        p.main_commit(
            'a bad settings change', {'.factory/config.json': dict(cfg, risk_policy={'security': 'nonsense'})}
        )
        try:
            mergejob.machine_once(p.gh, local, p.root, out=lambda *_: None)
        except Exception:  # noqa: BLE001
            pass
        p.main_commit('fixed', {'.factory/config.json': cfg})
        mergejob.machine_once(p.gh, local, p.root, out=lambda *_: None)
        self.assertNotIn('The factory is stopped', p.gh.issues_[7]['body'])


class AD28APullRequestIsTheFactorysOnlyWhenTheRunnerRecordedOpeningIt(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_person_using_a_factory_account_on_a_factory_named_branch_is_not_the_factory(self):
        from adoption import adopt

        p = project({'project': 'existing', 'lander': 'old'})
        head = p.branch('task/7', {'src/a.txt': 'x\n'})
        theirs = p.gh.open_task_pr('task/7', head, 'Change.\n\nTask: 7\n')  # the builder account, used by a person
        self.assertEqual(theirs['user']['login'], 'bot-build')
        self.assertFalse(adopt.created_by_factory(theirs, p.cfg(), 'runner-person', p.gh))
        self.assertIn('opened by someone else', adopt.foreign_branch(p.gh, p.cfg(), 'task/7'))
        line = p.run()[0][0]
        self.assertIn('not created by the factory', line)
        written = {st['context'] for st in p.gh.statuses(theirs['head']['sha'])}
        self.assertFalse(
            written & {'factory/grader', 'factory/review', 'factory/merge'}, written
        )  # nothing of the machine's

    def test_the_runner_records_the_pull_request_an_agent_it_started_opened(self):
        import copy

        import test_runner
        from adoption import adopt

        from sfk import flow
        from sfk import runner as runner_mod

        r = test_runner.RunnerTest('test_a_failed_tick_is_logged_and_the_loop_goes_on_with_backoff')
        r.setUp()
        self.addCleanup(r.doCleanups)
        r.cfg['project'] = 'existing'
        r.cfg['trusted_cards'] = [1]  # a person with write access marked the card trusted
        r.gh.add_issue(1, test_runner.CARD)
        r.gh.land_spec(1)
        r.gh.comment(1, runner_mod.state_body({'ledger': 1}))  # the card has its record, with the spec behind it
        for spec in r.gh.prs_for_branch(flow.spec_branch(1)):  # the spec the runner had landed was recorded then
            r.gh.comment(
                1, 'Factory: opened pull request #%d.\n\n%s%d -->' % (spec['number'], adopt.OPENED, spec['number'])
            )
        w = test_runner.World(r.gh)
        r.ticks(w, 4)
        pr = [x for x in r.gh.prs if x['head']['ref'] == flow.branch(1)][-1]
        self.assertTrue(adopt.recorded_opening(r.gh, pr, r.cfg))
        self.assertTrue(adopt.created_by_factory(pr, r.cfg, 'runner-person', r.gh))
        stranger = copy.deepcopy(pr)
        stranger['number'] = 999  # a pull request on the same branch that the runner never recorded
        self.assertFalse(adopt.created_by_factory(stranger, r.cfg, 'runner-person', r.gh))


class AD29APersonsClosedPullRequestIsHistory(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_closed_pull_request_the_runner_never_recorded_does_not_park_the_card(self):
        import test_runner
        from adoption import adopt

        from sfk import flow
        from sfk import runner as runner_mod

        r = test_runner.RunnerTest('test_a_failed_tick_is_logged_and_the_loop_goes_on_with_backoff')
        r.setUp()
        self.addCleanup(r.doCleanups)
        r.cfg['project'] = 'existing'
        r.cfg['trusted_cards'] = [1]
        r.gh.add_issue(1, test_runner.CARD)
        r.gh.land_spec(1)
        r.gh.comment(1, runner_mod.state_body({'ledger': 1}))
        for spec in r.gh.prs_for_branch(flow.spec_branch(1)):
            r.gh.comment(1, 'Factory: opened #%d.\n\n%s%d -->' % (spec['number'], adopt.OPENED, spec['number']))
        theirs = r.gh.open_pr(
            1, head='9' * 40
        )  # a person's pull request on the card's branch, with the builder's account
        theirs['state'] = 'closed'  # which a person closed
        w = test_runner.World(r.gh)
        r.ticks(w, 4)
        _, state = flow.read_state(r.gh.comments(1), r.gh.login())
        self.assertNotEqual(state.get('parked_why'), 'closed')
        self.assertIn('builder', w.ran)  # the card went on as if it had never been there


class AD30ObservingIsSaidOnThePage(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_each_observed_change_has_one_line_saying_what_it_would_have_done(self):
        from sfk import page

        p = project({'adoption': 'observe', 'checks_on': 'machine'})
        good = p.pr('T1', {'src/feature.txt': 'done\n'})
        bad = p.pr(
            '2',
            {
                'src/feature.txt': 'done\n',
                'src/config.txt': 'token = %s\n' % ('ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'),
            },
        )
        for pr in (good, bad):
            for ctx in ('factory/scan', 'factory/test'):
                p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        lines = [n for n in data['notes'] if 'Observing only' in n]
        self.assertEqual(len(lines), 2, data['notes'])
        self.assertIn('change #1 would have passed', lines[0])  # the lines come in change order
        self.assertIn('change #2 would have failed because', lines[1])
        self.assertTrue(all('The old process still decides' in x for x in lines))

    def test_a_project_that_is_not_observing_has_no_such_line(self):
        from adoption import adopt

        p = project({})
        self.assertEqual(adopt.observations(p.gh, p.cfg()), [])


class AD31AMainWhoseServicesWereDownWasNotTested(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())

    def rules(self, **more):
        return dict(
            {
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
                'approval_applied': str(self.tmp / 'applied'),
            },
            **more,
        )

    def main_status(self, p):
        sha = (
            __import__('sfk.common', fromlist=['git'])
            .git(p.root, 'rev-parse', 'refs/remotes/origin/main')
            .stdout.strip()
        )
        return next((s for s in p.gh.statuses(sha) if s.get('context') == mergejob.MAIN), None)

    def test_services_that_do_not_start_make_main_not_tested_and_never_red(self):
        from test_release import script

        p = project(self.rules(test_cmd='true', **failing_server(script('echo down >&2; exit 3'))))
        for _ in range(3):
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        status = self.main_status(p)
        self.assertEqual(status['state'], 'pending')
        self.assertIn('not tested', status['description'])
        self.assertIn('did not start', status['description'])

    def test_a_red_main_always_offers_the_owner_one_press_to_test_it_again(self):
        from test_release import script

        flag = self.tmp / 'broken'
        flag.write_text('')
        p = project(self.rules(test_cmd=script('test ! -f "%s"' % flag)))
        for _ in range(3):  # failed once, failed again: red, and never tested a third time on its own
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        from sfk import approvals, page

        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (item,) = [i for i in data['waiting'] if i['item'].startswith('main/')]
        self.assertEqual(item['values'], ['retest'])
        flag.unlink()  # the owner fixed what was wrong outside the code (a service, a file)
        approvals.Store(self.tmp / 'records').put(
            {
                'item': item['item'],
                'version': item['version'],
                'value': 'retest',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # applies the press
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # and tests main again
        self.assertEqual(self.main_status(p)['state'], 'success')
