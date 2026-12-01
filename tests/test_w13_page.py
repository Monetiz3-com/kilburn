"""Page, release, machine and records, each through the real entry (set-up, a machine pass, the
page the pass wrote), each seen to fail when its guarded line is removed (the report names the line)."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender

from fake import CFG, FakeGitHub  # noqa: F401  (puts scripts/ on the path)
from sfk import mergejob


def fresh_github():
    """An empty in-memory GitHub with the page issue set-up publishes."""
    gh = FakeGitHub()
    gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
    return gh


def waiting_card(rules):
    """A project with one plain change waiting for the owner's approval (the runner's state comment says so), and the
    exact head the owner would approve."""
    from test_mergejob import Project

    from repo_helpers import manifest

    p = Project(
        dict({'owner_approval': 'every', 'owners': ['the-owner'], 'page_issue': 7}, **rules),
        files=manifest('1', ['src/**'], 'true'),
    )
    p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
    mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
    head = '1' * 40
    p.gh.add_issue(1, 'x', labels=('factory', 'stage/human'), title='Card 1')
    p.gh.land_spec(1, by=p.cfg()['accounts']['merger'])  # the machine lands the spec
    pr = p.gh.open_pr(1, head=head)
    p.gh.set_checks(head)
    p.gh.review(pr, 'bot-review', 'APPROVED')
    state = {'waiting': 'merge', 'waiting_pr': pr['number'], 'waiting_head': head}
    runner = copy.copy(p.gh)  # the runner's own account wrote the card's state
    runner.me = 'runner-person'
    runner.comment(1, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
    return p, {'head': {'sha': head}}


class S1TheOwnerCanPressWhatSetUpLeaves(unittest.TestCase):
    """Every owner item is pressable from the page as set-up leaves it, and no sentence points to a button that
    is off."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.site = Path(tempfile.mkdtemp()) / 'site'

    def pass_(self, p):
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return (self.site / 'index.html').read_text(), json.loads((self.site / 'page.json').read_text())

    def test_set_up_on_the_machine_path_writes_the_address_and_the_page_has_working_buttons(self):
        from onboarding import wizard
        from test_audit_setup_key import ANSWERS, keypair

        p, _ = waiting_card({'approval_source': 'records', 'approval_store': str(self.site.parent / 'records')})
        key = keypair(self.site.parent, 'owner')[1]
        mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []).start()
        mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)).start()
        answers = dict(
            ANSWERS,
            approval_public_key=str(key),
            approve_url='https://approve.example.org/press',
            approval_sync='true {store}',
        )
        wizard.run(p.root, out=lambda *_: None, answers=answers, env={}, gh=(fresh_github(), fresh_github()))
        written = json.loads((p.root / '.factory/config.json').read_text())
        self.assertEqual(written['approve_url'], 'https://approve.example.org/press')
        (self.site.parent / 'hidden').mkdir()
        written.update(
            hidden_checks_dir=str(self.site.parent / 'hidden'),
            page_dir=str(self.site),
            owner_approval='every',
            approval_store=str(self.site.parent / 'records'),
            approval_applied=str(self.site.parent / 'applied'),
        )
        p.main_commit('what set-up wrote', {'.factory/config.json': written})
        html, data = self.pass_(p)
        self.assertIn('<form method="post" action="https://approve.example.org/press">', html)
        self.assertNotIn('buttons are off', html)
        self.assertTrue(data['waiting'])

    def test_set_up_on_the_machine_path_refuses_an_answer_that_is_not_an_https_address(self):
        from onboarding import wizard
        from test_audit_setup_key import ANSWERS, keypair

        from sfk.common import FactoryError

        p, _ = waiting_card({})
        key = keypair(self.site.parent, 'owner')[1]
        mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []).start()
        for bad in ('', 'http://approve.example.org', 'approve.example.org'):
            with self.subTest(bad), self.assertRaises(FactoryError):
                wizard.run(
                    p.root,
                    out=lambda *_: None,
                    answers=dict(ANSWERS, approval_public_key=str(key), approve_url=bad),
                    env={},
                    gh=(p.gh, p.gh),
                )

    def test_in_practice_mode_the_page_says_exactly_how_to_decide_and_no_sentence_points_to_a_button(self):
        p, pr = waiting_card(
            {
                'approval_source': 'records',
                'approval_store': str(self.site.parent / 'records'),
                'mode': 'practice',
                'page_dir': str(self.site),
            }
        )
        html, data = self.pass_(p)
        item = data['waiting'][0]
        self.assertIn(
            'approve-local --item %s --version %s --value approve' % (item['item'], pr['head']['sha']), item['sentence']
        )
        self.assertNotIn('<form', html)
        for text in (html, p.gh.issues_[7]['body']):
            self.assertNotIn('Use the buttons', text)
            self.assertNotIn('buttons are off', text)

    def test_the_machine_path_without_an_address_says_which_setting_is_missing(self):
        p, _ = waiting_card(
            {
                'approval_source': 'records',
                'approval_store': str(self.site.parent / 'records'),
                'checks_on': 'machine',
                'page_dir': str(self.site),
            }
        )
        _, data = self.pass_(p)
        self.assertIn('the page has no address for them', data['waiting'][0]['sentence'])


if __name__ == '__main__':
    unittest.main()


class S2OneNamePerKindOfDecision(unittest.TestCase):
    """Everything the owner approves is offered and read under the one naming function; the risky spec is the
    kind that was offered under one name and read under another."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())

    def test_the_owner_approves_a_risky_spec_with_the_item_the_page_offers_and_the_machine_lands_it(self):
        from test_mergejob import Project

        from repo_helpers import manifest
        from sfk import approvals, flow, page

        store = self.tmp / 'records'
        p = Project(
            {
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(store),
                'approval_applied': str(self.tmp / 'applied'),
                'page_issue': 7,
            }
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        spec = manifest('5', ['src/**'], 'sh tests/acceptance/5/test_a.sh', risk=['risk/partner'])
        contract = (
            '# 5\n\n## Who can use it\nPartners.\n\n## What could go wrong\nA wrong payout.\n\n'
            '## How it is undone\nRefund.\n'
        )
        spec['docs/tasks/5/contract.md'] = contract
        pr = p.pr('5.s', dict(spec, **{'tests/acceptance/5/test_a.sh': 'test -f src/t5\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.add_issue(5, 'x', labels=('factory', 'stage/human', 'risk/partner'), title='Card 5')
        head = pr['head']['sha']
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        state = {'waiting': 'merge', 'waiting_pr': pr['number'], 'waiting_head': head}
        runner.comment(5, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (offered,) = [i for i in data['waiting'] if i['version'] == head]
        self.assertEqual(offered['item'], approvals.item('card', flow.spec_task(5)))  # the one naming function
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(head, ctx, 'success', 'runner gate')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(p.gh.merges, [])  # without the owner's press the spec waits
        approvals.Store(store).put(
            {
                'item': offered['item'],
                'version': offered['version'],
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        res = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(len(p.gh.merges), 1, list(res))
        self.assertIn('5.s', p.landed())

    def test_a_lessons_change_is_offered_as_lessons_n_and_the_owners_press_on_it_lands_it(self):
        import test_mergejob as tm

        from repo_helpers import write  # noqa: F401
        from sfk import approvals, page

        store = self.tmp / 'records'
        p = tm.Project(
            {
                'risk_policy': tm.DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(store),
                'approval_applied': str(self.tmp / 'applied'),
                'page_issue': 7,
            },
            files=dict(tm.FEATURE, **{'README.md': tm.README_TEXT}, **tm.PlanAndLessonsPRs.lessons(None, [])),
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        good = (
            '- Next time I see a missing header, I will check the CSV first, because a wrong export misleads. '
            '(seen: #1; fired: 0; real: 0)\n'
        )
        pr = p.pr('2.l', tm.PlanAndLessonsPRs.lessons(None, [good]))
        head = pr['head']['sha']
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: plan_checker\nok')
        p.gh.add_issue(2, 'x', labels=('factory', 'lessons', 'stage/human'), title='Lessons')
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        state = {'waiting': 'merge', 'waiting_pr': pr['number'], 'waiting_head': head}
        runner.comment(2, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        name = approvals.item('lessons', pr['number'])
        (offered,) = [i for i in data['waiting'] if i['item'] == name]
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(head, ctx, 'success', 'runner gate')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(p.gh.merges, [])
        approvals.Store(store).put(
            {
                'item': name,
                'version': offered['version'],
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(len(p.gh.merges), 1)


class S3AFailedProductionReleaseIsLoud(unittest.TestCase):
    """A failed production release is a first item on the page, an item the owner can decide, and the first line
    of the daily summary, until the owner chooses."""

    def setUp(self):
        from test_release import script

        from sfk import approvals

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / 'records'
        from test_mergejob import FEATURE, Project

        self.p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
                'staging_cmd': script('true'),
                'verify_cmd': script(
                    'test "$FACTORY_RELEASE_ENV" != production'
                ),  # fine in staging, wrong in production
                'production_cmd': script('true'),
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()
        self.approvals = approvals

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def data(self):
        from sfk import page

        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})[1]

    def release_that_failed(self):
        from sfk import release

        self.machine()  # staged
        (offered,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        self.approvals.Store(self.store).put(
            {
                'item': offered['item'],
                'version': offered['version'],
                'value': 'promote',
                'who': 'the-owner',
                'at': '2030-01-01T09:00:00Z',
                'via': 'page',
            }
        )
        self.machine()  # promoted: the production check fails, and nothing can roll it back by itself

    def test_the_failed_release_is_a_first_item_a_waiting_item_and_the_summarys_first_line(self):
        from reporting import summary

        self.release_that_failed()
        data = self.data()
        self.assertIn('production release', data['first'][0])
        choices = [i for i in data['waiting'] if i['item'].startswith('release/') and i['values'] == ['retry', 'hold']]
        self.assertEqual(len(choices), 1)
        text, _ = summary.build(data, {}, self.p.cfg(), '2030-01-02')
        self.assertEqual(text.splitlines()[1].split(':')[0], 'Look first')
        self.assertIn('production release', text.splitlines()[1])

    def test_when_the_owner_chooses_it_stops_being_first(self):
        self.release_that_failed()
        (choice,) = [i for i in self.data()['waiting'] if i['values'] == ['retry', 'hold']]
        self.approvals.Store(self.store).put(
            {
                'item': choice['item'],
                'version': choice['version'],
                'value': 'hold',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        self.machine()
        after = self.data()
        self.assertEqual([i for i in after['waiting'] if i['values'] == ['retry', 'hold']], [])
        self.assertEqual([x for x in after['first'] if 'production release' in x], [])


class S4ReleasesCountTowardTheOwnersLimit(unittest.TestCase):
    """Plans, releases, lessons and choices count toward the owner's limit, and the notice that the queue has
    stopped is in the top block of the page."""

    def test_a_card_and_a_release_fill_a_limit_of_two_and_the_notice_is_the_first_block(self):
        from test_release import script

        from sfk import page, queue

        p, _ = waiting_card(
            {
                'owner_items_max': 2,
                'test_cmd': 'true',
                'approval_source': 'records',
                'approval_store': str(Path(tempfile.mkdtemp()) / 'records'),
                'staging_cmd': script('true'),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            }
        )
        mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        self.addCleanup(mock.patch.stopall)
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # stages main: the release is offered
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        kinds = sorted(i['values'][0] for i in data['waiting'])
        self.assertEqual(kinds, ['approve', 'promote'])  # one card, one release: two items
        self.assertIn('2 items are waiting for you', data['first'][-1])
        self.assertLess(body.index('2 items are waiting for you'), body.index('## Waiting for the owner'))
        self.assertIn('2 items wait for the owner', '\n'.join(queue.run(p.root, p.cfg(), p.gh, out=lambda *_: None)))


class S5AnAppliedRecordIsNeverShownAsRefused(unittest.TestCase):
    """A record the machine has acted on stays in the store as history; the page never lists it as refused."""

    def test_after_the_owners_press_landed_the_change_the_page_lists_no_refused_record(self):
        from test_mergejob import FEATURE, Project

        from sfk import approvals, page

        tmp = Path(tempfile.mkdtemp())
        store = tmp / 'records'
        p = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(store),
                'approval_applied': str(tmp / 'applied'),
                'page_issue': 7,
            },
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        approvals.Store(store).put(
            {
                'item': 'card/T1',
                'version': pr['head']['sha'],
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        stranger = {
            'item': 'card/T1',
            'version': pr['head']['sha'],
            'value': 'approve',
            'who': 'a-stranger',
            'at': '2030-01-01T10:00:00Z',
            'via': 'page',
        }
        approvals.Store(store).put(stranger)
        _, before = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        said = [n for n in before['notes'] if 'was not used' in n]  # the wording the page really uses for a refusal
        self.assertTrue(said, before['notes'])  # so the assertion below can fail
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertIn('T1', p.landed())
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([n for n in data['notes'] if 'was not used' in n], [])


class S6TheOwnersRecordsLiveOutsideTheProject(unittest.TestCase):
    """The store's default place is outside the repository, and nothing the kit writes for itself counts as a
    change to the project."""

    def test_set_up_puts_the_records_beside_the_project_and_not_in_it(self):
        from onboarding import wizard
        from test_audit_setup_key import ANSWERS, keypair

        from helpers import repo_with_origin

        tmp, root = repo_with_origin()
        key = keypair(tmp, 'owner')[1]
        mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []).start()
        mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)).start()
        self.addCleanup(mock.patch.stopall)
        answers = dict(
            ANSWERS,
            approval_public_key=str(key),
            approve_url='https://approve.example.org/press',
            approval_sync='true {store}',
        )
        wizard.run(root, out=lambda *_: None, answers=answers, env={}, gh=(fresh_github(), fresh_github()))
        written = json.loads((root / '.factory/config.json').read_text())
        for name in ('approval_store', 'approval_applied'):
            place = (root / written[name]).resolve()
            self.assertFalse(str(place).startswith(str(root.resolve())), '%s is inside the project: %s' % (name, place))

    def test_the_records_and_marks_the_kit_wrote_into_the_working_copy_are_not_a_change(self):
        from helpers import repo_with_origin
        from sfk import plan

        _, root = repo_with_origin()
        for rel in ('.factory/approvals/x.json', '.factory/applied/y', '.factory/page.json', '.factory/runs/a/log'):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text('x')
        (root / 'docs').mkdir()
        (root / 'docs/mine.md').write_text("a change of the owner's")
        self.assertEqual(plan.changed_files(root), ['docs/mine.md'])

    def test_a_relative_applied_folder_is_read_from_the_project_whatever_folder_the_machine_started_in(self):
        from sfk import approvals

        cfg = {'approval_store': '../recs/approvals', 'approval_applied': '../recs/applied'}
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'project').mkdir()
        _, ledger = approvals.open_store(cfg, tmp / 'project')
        self.assertEqual(Path(os.path.normpath(ledger.dir)), tmp / 'recs' / 'applied')


class S7FailurePagesSayWhyAndWhatToDo(unittest.TestCase):
    """A page line says what happened, what it means and what to do, in words: times are relative, an item is
    named by its title, no hash or item name appears."""

    def test_a_stale_press_is_a_line_that_names_the_card_by_its_title_and_says_what_to_do(self):

        from sfk import approvals, page

        p, _ = waiting_card({'approval_source': 'records', 'approval_store': str(Path(tempfile.mkdtemp()) / 'records')})
        self.addCleanup(mock.patch.stopall)
        store, _ = approvals.open_store(p.cfg(), p.root)
        store.put(
            {
                'item': 'card/1',
                'version': '2' * 40,  # the owner pressed on a version that is not the one now waiting
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (line,) = [n for n in data['notes'] if 'press' in n and 'Card 1' in n]
        self.assertIn('your approve on "Card 1" was not used', line)
        self.assertIn('press again', line)
        roadblocks = body.split('## Roadblocks')[1].split('##')[0]  # the command line above names the item, as it must
        for text in (roadblocks, json.dumps(data['notes'])):
            self.assertNotRegex(text, r'card/\d')
            self.assertNotRegex(text, r'\b[0-9a-f]{12}\b.*is not the current version')

    def test_a_time_is_told_as_how_long_ago_and_never_as_a_stamp(self):
        from sfk import words

        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T11:30:00Z'}):
            self.assertTrue(words.ago('2030-01-01T09:00:00Z').startswith('2 hours ago, at '))
            self.assertTrue(words.ago('2030-01-01T11:29:30Z').startswith('just now'))
            self.assertTrue(words.ago('2029-12-30T11:30:00Z').startswith('2 days ago'))
            self.assertEqual(words.ago('garbage'), 'at a time that is not known')

    def test_a_long_reason_on_the_html_page_is_not_cut_in_the_middle(self):

        reason = (
            'the building AI is signed out and cannot work, so nothing is built; '
            + 'sign in again on the computer. ' * 6
        )
        html = pagerender.render_html({'cards': [], 'notes': [reason], 'main': 'a' * 40, 'waiting': []}, {}, ())
        self.assertIn(reason.strip().replace('&', '&amp;')[:200], html)
        self.assertNotIn('…', html)


class S8ApprovingPlainCardsTogether(unittest.TestCase):
    """One press approves every plain cleared card the sentence lists, each for its exact version; a risky one
    stays one by one."""

    def setUp(self):
        sys_path = str(Path(__file__).resolve().parent.parent / 'cloud')
        import sys

        sys.path.insert(0, sys_path)
        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        from test_mergejob import Project

        from repo_helpers import manifest

        files = {}
        for n in ('1', '2', '3'):
            files.update(manifest(n, ['src/%s/**' % n], 'true'))
        self.store = self.tmp / 'records'
        self.p = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
                'approve_url': 'https://approve.example.org/press',
                'page_issue': 7,
                'test_cmd': 'true',
            },
            files=files,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.runner = copy.copy(self.p.gh)
        self.runner.me = 'runner-person'
        self.heads = {}
        for n, labels in (('1', ()), ('2', ()), ('3', ('risk/security',))):
            pr = self.p.pr(n, {'src/%s/a.txt' % n: 'x\n'})
            self.p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
            self.p.gh.add_issue(int(n), 'x', labels=('factory', 'stage/human') + labels, title='Card %s' % n)
            self.p.gh.land_spec(int(n), by=self.p.cfg()['accounts']['merger'])  # the machine lands the spec
            self.heads[n] = pr['head']['sha']
            state = {'waiting': 'merge', 'waiting_pr': pr['number'], 'waiting_head': pr['head']['sha']}
            self.runner.comment(int(n), 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))

    def data(self):
        from sfk import page

        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})[1]

    def press(self, item, data):
        import approve_handler

        return approve_handler.handle(
            {'identity': 'the-owner', 'item': item['item'], 'version': item['version'], 'value': 'approve'},
            approve_handler.DirStore(self.store),
            data,
            allowed=['the-owner'],
            now='2030-01-01T10:00:00Z',
        )

    def gates(self):
        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')

    def test_one_press_approves_the_two_plain_cards_exactly_and_the_risky_one_stays_apart(self):
        data = self.data()
        (batch,) = [i for i in data['waiting'] if i['item'].startswith('batch/')]
        self.assertEqual(sorted(m['item'] for m in batch['members']), ['card/1', 'card/2'])  # not the risky card 3
        self.assertEqual({m['version'] for m in batch['members']}, {self.heads['1'], self.heads['2']})
        ok, said = self.press(batch, data)
        self.assertTrue(ok, said)
        self.gates()
        for _ in range(3):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        landed = self.p.landed()
        # one press wrote one record per card, each for its exact version; the risky card has none and does not land
        recs = [json.loads(f.read_text()) for f in self.store.iterdir()]
        self.assertEqual(
            sorted((r['item'], r['version']) for r in recs), [('card/1', self.heads['1']), ('card/2', self.heads['2'])]
        )
        self.assertIn('1', landed)
        self.assertNotIn('3', landed)

    def test_a_press_after_one_of_the_cards_changed_records_nothing(self):
        data = self.data()
        (batch,) = [i for i in data['waiting'] if i['item'].startswith('batch/')]
        moved = json.loads(json.dumps(data))
        for row in moved['waiting']:
            if row['item'] == 'card/2':
                row['version'] = 'f' * 40  # the card's head moved after the owner opened the page
        ok, _ = self.press(batch, moved)
        self.assertFalse(ok)
        self.assertFalse(self.store.exists() and list(self.store.iterdir()))

    def test_without_buttons_there_is_no_batch_and_each_card_says_how_to_press(self):
        from sfk import page

        cfg = dict(self.p.cfg(), approve_url='')
        data = page.compute(self.p.root, cfg, self.p.gh, {'failing': [], 'ok': True})[1]
        self.assertEqual([i for i in data['waiting'] if i['item'].startswith('batch/')], [])


class S9ALessonReachesTheOwnerAsAnItem(unittest.TestCase):
    """Two cards that missed the same way group by the reason, not by the test's name, and the proposal opens
    itself as a lessons card and pull request, an item on the page; nothing opens twice."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        self.p = Project({'page_issue': 7, 'propose_lessons': True}, files=dict(FEATURE, **{'README.md': 'x\n'}))
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for n, test in ((4, 'test_export_csv'), (5, 'test_import_rows')):
            pr = self.p.pr(str(n), {'src/%d.txt' % n: 'x\n'})
            self.p.gh.comment(
                pr['number'],
                'Factory grader failed on %s: the acceptance test %s passed before the change, so it proves nothing\n'
                % (pr['head']['sha'][:12], test),
            )

    def test_two_misses_with_different_test_names_are_one_reason(self):
        from lessons import propose as learn

        norms = {e['norm'] for e in learn.evidence(self.p.gh, self.p.cfg())}
        self.assertEqual(len(norms), 1, norms)

    def test_the_runners_pass_opens_one_lessons_card_and_pull_request_and_not_a_second(self):
        from sfk import runner

        cfg = dict(self.p.cfg(), propose_lessons=True)
        runner.after_pass(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        cards = [i for i in self.p.gh.issues_all('lessons')]
        self.assertEqual(len(cards), 1)
        refs = [(pr.get('head') or {}).get('ref') for pr in self.p.gh.open_prs()]
        self.assertTrue(any(r and r.endswith('.l') for r in refs), refs)
        runner.after_pass(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        self.assertEqual(len(self.p.gh.issues_all('lessons')), 1)
        from sfk import page

        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertIn(cards[0]['number'], [c['n'] for c in data['cards']])  # the card is on the page, for the owner

    def test_a_proposal_the_owner_already_closed_is_not_opened_again(self):
        from sfk import runner

        cfg = dict(self.p.cfg(), propose_lessons=True)
        runner.after_pass(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        for pr in self.p.gh.prs:
            if (pr.get('head') or {}).get('ref', '').endswith('.l'):
                pr['state'] = 'closed'  # the owner held it and it was closed
        for i in self.p.gh.issues_all('lessons'):
            self.p.gh.issues_[i['number']]['state'] = 'closed'
        runner.after_pass(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        self.assertEqual(len(self.p.gh.issues_all('lessons')), 1)

    def test_with_the_setting_off_nothing_is_opened(self):
        from sfk import runner

        runner.after_pass(self.p.gh, dict(self.p.cfg(), propose_lessons=False), self.p.root, out=lambda *_: None)
        self.assertEqual(self.p.gh.issues_all('lessons'), [])


class S10AWeekAway(unittest.TestCase):
    """Each waiting item shows how long it has waited; the summary counts everything that waits (releases too),
    says what changed, and is not the same message every day."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_a_waiting_item_shows_how_long_it_has_waited_on_the_page_and_in_the_issue(self):
        from sfk import page

        p, _ = waiting_card({'approve_url': 'https://approve.example.org/press'})
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-25T09:00:00Z'}):  # the card began waiting on 22 Nov
            body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
            html = pagerender.render_html(data, p.cfg(), ())
        self.assertIn('waiting 3 days', html)
        self.assertIn('waiting 3 days', body.split('## Waiting for the owner')[1].split('**Done:**')[0])

    def test_the_summary_counts_a_failed_release_names_its_age_and_is_not_repeated_daily(self):
        from reporting import summary

        case = S3AFailedProductionReleaseIsLoud(
            'test_the_failed_release_is_a_first_item_a_waiting_item_and_the_summarys_first_line'
        )
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.release_that_failed()
        data = case.data()
        cfg = case.p.cfg()
        first, kept = summary.build(data, {}, cfg, '2030-01-02')
        self.assertIn('Waiting for you: 1.', first)  # the release counts, though it is not a card
        again, why = summary.build(data, kept, cfg, '2030-01-03')
        self.assertIsNone(again)
        self.assertIn('nothing changed since the last summary on 2030-01-02', why)
        reminder, _ = summary.build(data, kept, cfg, '2030-01-05')
        self.assertIsNotNone(reminder)  # three days of silence end with one reminder, not a message a day

    def test_a_new_item_is_said_to_be_new_since_the_last_summary(self):
        from reporting import summary

        data = {
            'cards': [],
            'landed': [],
            'asks': [],
            'first': [],
            'waiting': [
                {'item': 'release/abc/0', 'version': 'a' * 40, 'title': 'Release abc to production', 'since': ''},
                {'item': 'halt/team', 'version': 'b' * 40, 'title': 'The team is halted', 'since': ''},
            ],
        }
        kept = {'day': '2030-01-01', 'landed': [], 'stuck': [], 'waiting': ['release/abc/0@' + 'a' * 40], 'first': []}
        text, _ = summary.build(data, kept, {}, '2030-01-02')
        self.assertIn('Since the last summary: 1 new waiting, 0 decided or gone.', text)


class S11ATitleWithMarkupIsHarmlessOnTheIssuePage(unittest.TestCase):
    """A card title with markup is cleaned on the issue page as on the HTML page."""

    TITLE = 'Fix <img src=x onerror=alert(1)> [click](https://evil.example.org) ![p](https://evil.example.org/p.png)'

    def test_the_issue_page_body_has_no_tag_no_link_and_no_image_from_a_title(self):
        import re

        from sfk import page

        p, _ = waiting_card({})
        p.gh.issues_[1]['title'] = self.TITLE
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertNotRegex(body, r'(?<!\\)<img')  # an escaped one is shown as text
        self.assertNotRegex(body, r'(?<!\\)\[[^\]]*\]\(https?://')  # no markdown link or image that is not escaped
        self.assertIn('\\<img', body)  # the tag is shown as text, escaped
        html = pagerender.render_html(data, p.cfg(), ())
        self.assertNotIn('<img', html)
        self.assertIn('&lt;img', html)
        self.assertNotRegex(html, re.compile(r'<a '))

    def test_the_plain_text_summary_is_not_given_backslashes(self):
        from sfk import leaks

        self.assertEqual(leaks.safe('Fix (urgent) [x]', 60, (), markup=False), 'Fix (urgent) [x]')


class S12NoStagingAndNoOfferForAFailingMain(unittest.TestCase):
    """A version whose main status is failing is not staged and not offered for production."""

    def setUp(self):
        from test_mergejob import FEATURE, Project
        from test_release import script

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'staged'
        self.p = Project(
            {
                'test_cmd': 'false',  # main fails its own tests
                'page_issue': 7,
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
                'staging_cmd': script('echo staged >> "%s"' % self.log),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_a_failing_main_is_not_staged_and_no_release_is_offered(self):
        from sfk import page, release

        for _ in range(2):  # red on the first run, red again on the second
            self.machine()
        self.assertFalse(self.log.exists(), 'staging ran on a main that fails its own tests')
        self.assertEqual(release.release_items(self.p.gh, self.p.cfg(), self.p.root), [])
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertEqual([i for i in data['waiting'] if i['values'] == ['promote']], [])

    def test_a_fixed_main_is_staged_and_offered_again(self):
        import json

        from sfk import release

        for _ in range(2):
            self.machine()
        cfg = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit('main is fixed', {'.factory/config.json': dict(cfg, test_cmd='true')})
        self.machine()
        self.assertTrue(self.log.exists())
        offered = [i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']]
        self.assertEqual(len(offered), 1)

    def test_a_version_staged_while_green_is_withdrawn_once_main_is_failing_on_it(self):
        import json

        from sfk import release

        cfg = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit('main is green', {'.factory/config.json': dict(cfg, test_cmd='true')})
        self.machine()
        (offered,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        self.p.gh.post_status(offered['version'], 'factory/main', 'failure', 'main fails its own tests')
        self.assertEqual(
            [i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']], []
        )

    def test_a_promote_record_for_a_version_whose_main_failed_is_refused(self):
        from sfk import release

        self.p.gh.post_status('a' * 40, 'factory/main', 'failure', 'main fails')
        rec = {'item': 'release/%s/0' % ('a' * 12), 'version': 'a' * 40, 'value': 'promote', 'who': 'the-owner'}
        with mock.patch.object(release, 'status_of', lambda gh, sha, ctx, cfg=None: {'state': 'success'}):
            with mock.patch.object(release, 'main_failing', lambda gh, cfg, sha: True):
                with self.assertRaises(release.Refused) as caught:
                    release.promote(self.p.gh, self.p.cfg(), self.p.root, rec)
        self.assertIn("fails main's own tests", str(caught.exception))


class S13AQueueRefusalIsAPageLine(unittest.TestCase):
    """A plan that cannot be used stops the queue (a task at fault holds only itself and what waits for it), and
    the page says so in plain words."""

    def test_a_wave_file_with_a_cycle_that_reached_main_is_a_first_item_with_its_file_and_what_to_do(self):
        from test_mergejob import FEATURE, Project

        from sfk import page

        self.addCleanup(mock.patch.stopall)
        task = lambda i, dep: {  # noqa: E731
            'id': i,
            'title': i,
            'goal': 'g',
            'acceptance': ['a'],
            'paths': ['src/%s/**' % i],
            'risk': [],
            'depends': [dep],
        }
        wave = json.dumps({'tasks': [task('a', 'b'), task('b', 'a')]})
        p = Project({'page_issue': 7}, files=dict(FEATURE, **{'docs/plan/wave-1.json': wave}))
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (note,) = [x for x in data['first'] if 'is held' in x]  # The two tasks of the cycle, not every card
        self.assertIn('dependency cycle', note)
        self.assertIn('wave-1/a', note)
        self.assertIn('with 1 more', note)
        self.assertIn('The other tasks open as usual', note)
        self.assertLess(body.index('is held'), body.index('## Waiting for the owner'))

    def test_a_good_plan_adds_no_line(self):
        from test_mergejob import FEATURE, Project

        from sfk import page

        self.addCleanup(mock.patch.stopall)
        p = Project({'page_issue': 7}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if 'cannot be used' in x or 'is held' in x], [])


class S14TheReasonACardWentBack(unittest.TestCase):
    """The page says why a card went back, from the recorded reason, and does not call a refused or a plan-change
    re-cut 'narrowed'."""

    def card_with(self, state, recut):
        from test_mergejob import Project

        from repo_helpers import manifest

        self.addCleanup(mock.patch.stopall)
        p = Project({'page_issue': 7}, files=manifest('1', ['src/**'], 'true'))
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.gh.add_issue(1, 'x', labels=('factory', 'stage/spec'), title='Card 1')
        p.gh.land_spec(1)
        pr = p.pr('1.r', {'src/r.txt': 'x\n'})
        if recut == 'merged':
            pr.update(state='closed', merged_at='2030-01-01T00:00:00Z')
        elif recut == 'refused':
            pr.update(state='closed')
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        runner.comment(1, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
        from sfk import page

        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        return next(c for c in data['cards'] if c['n'] == 1)['recut']

    def test_a_card_sent_back_by_a_plan_change_is_not_called_narrowed(self):
        said = self.card_with({'reopen': True, 'recut_used': True}, 'merged')
        self.assertIn('cut again because a requirement it serves changed', said)
        self.assertNotIn('narrowed', said)

    def test_a_card_the_owner_asked_to_simplify_is_narrowed(self):
        self.assertIn('narrowed', self.card_with({'simpler_cut': True, 'recut_used': True}, 'merged'))

    def test_a_refused_cut_says_it_was_refused_and_an_open_one_says_it_waits(self):
        self.assertIn('refused', self.card_with({'recut_used': True}, 'refused'))
        self.assertNotIn('narrowed', self.card_with({'recut_used': True}, 'refused'))
        self.assertIn('waiting for its check', self.card_with({'recut_used': True}, 'open'))


class S15AStoppedCardSaysWhyAndWhatToDo(unittest.TestCase):
    """A hand-opened or re-sorted card that stops shows its reason and the one thing to do, on every pass."""

    def setUp(self):
        import test_unplanned

        self.u = test_unplanned.Unplanned('test_a_card_nobody_planned_is_sorted_once_and_the_kind_is_kept')
        self.u.setUp()
        self.addCleanup(self.u.doCleanups)

    def row(self):
        from sfk import page

        return next(c for c in page.cards(self.u.root, self.u.cfg, self.u.gh, {}) if c['n'] == 1)

    def test_a_card_the_sorter_could_not_sort_says_why_it_stopped_after_later_passes_too(self):
        self.u.gh.add_issue(1, __import__('test_unplanned').CARD)
        w = self.u.world(sorter=lambda text: True)
        self.u.tick(w, 5)
        said = self.row()['blocker']
        self.assertIn('named no kind', said)  # the reason, not "a person has to look at it"
        self.assertIn('Open the card', said)  # and the one thing to do
        self.u.tick(w, 3)
        self.assertEqual(self.row()['blocker'], said)  # still, on a later pass

    def test_a_small_change_sorted_again_as_a_change_keeps_its_reason_on_the_page(self):
        self.u.gh.add_issue(1, __import__('test_unplanned').CARD)
        self.u.manifest(kind='fix', risk=('risk/security',))
        w = self.u.world(sorter=self.u.sorter('small'))
        self.u.tick(w, 8)
        said = self.row()['blocker']
        self.assertNotEqual(said, 'a person has to look at it')
        self.assertIn('sorted again as a change', said)


class S16AHeldTaskOffersItsChoices(unittest.TestCase):
    """ "held too long" is an item with its two choices; pressing one is applied by the machine."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / 'records'
        task = lambda i, dep: {  # noqa: E731
            'id': i,
            'title': i,
            'goal': 'g',
            'acceptance': ['a'],
            'paths': ['src/%s/**' % i],
            'risk': [],
            'depends': dep,
        }
        wave = json.dumps({'tasks': [task('a', []), task('b', ['a'])]})
        self.p = Project(
            {
                'page_issue': 7,
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
            },
            files=dict(FEATURE, **{'docs/plan/w1.json': wave}),
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.p.gh.add_issue(
            1,
            '## Goal\ng\n\n## Acceptance\n- a\n\nWave task: w1/a\n',
            labels=('factory',),
            title='Card 1',
            author='bot-merge',
        )
        self.p.gh.issues_[1].update(state='closed', closed_at='2026-11-20T12:00:00Z')  # closed by hand, long ago
        mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-25T13:00:00Z', 'FACTORY_SCAN_NO_LOCAL': '1'}).start()

    def offered(self):
        from sfk import page

        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        return [i for i in data['waiting'] if i['item'].startswith('hold/')]

    def press(self, item, value):
        from sfk import approvals

        approvals.Store(self.store).put(
            {
                'item': item['item'],
                'version': item['version'],
                'value': value,
                'who': 'the-owner',
                'at': '2026-11-25T13:00:00Z',
                'via': 'page',
            }
        )

    def test_the_held_task_is_an_item_with_reopen_and_drop(self):
        (item,) = self.offered()
        self.assertEqual(item['item'], 'hold/1')
        self.assertEqual(item['values'], ['reopen', 'drop'])
        self.assertIn('Reopen it', item['sentence'])

    def test_reopen_opens_the_card_again(self):
        (item,) = self.offered()
        self.press(item, 'reopen')
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertEqual(self.p.gh.issues_[1].get('state'), 'open')
        self.assertEqual(self.offered(), [])

    def test_drop_labels_the_card_dropped_and_the_item_goes(self):
        (item,) = self.offered()
        self.press(item, 'drop')
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertIn('dropped', [lb['name'] for lb in self.p.gh.issues_[1]['labels']])
        self.assertEqual(self.offered(), [])


class S17APlanIsOneItemWithItsReasonAndHonestLabels(unittest.TestCase):
    """A plan whose check fails says why; a plan the owner is asked about is one item; its buttons say what a
    press does."""

    def setUp(self):
        import test_plan_items

        self.addCleanup(mock.patch.stopall)
        self.c = test_plan_items.PlanItems(
            'test_a_clean_plan_is_offered_as_plan_n_with_its_head_and_a_record_for_that_offer_lands_it'
        )
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)

    def test_a_plan_with_questions_open_is_one_item_and_its_accept_button_says_it_lands_the_plan(self):

        self.c.open_plan('CHANGES_REQUESTED')
        items = self.c.offered()
        plan_items = [i for i in items.values() if i['item'].startswith('plan/')]
        self.assertEqual(len(plan_items), 1)
        self.assertEqual([i for i in items if i.startswith('card/')], [])  # no second item for the same plan
        self.assertEqual(plan_items[0]['values'], ['hold', 'accept'])
        self.assertEqual(pagerender.BUTTONS['accept'], 'Accept and land it as it stands')
        self.assertIn('lands it', plan_items[0]['sentence'])

    def test_a_plan_whose_check_fails_says_what_failed_and_what_to_do(self):
        self.c.gh.perms['runner-person'] = 'admin'  # the runner's own account may write the card
        self.c.gh.add_issue(1, __import__('test_plan_items').CARD, labels=('factory', 'plan'), title='Plan: PRD')
        pr = self.c.p.pr('1.p', dict(self.c.tm.PlanAndLessonsPRs.PLAN, **{'docs/plan/wave-1.json': '{"tasks": "bad"}'}))
        for ctx in ('factory/scan', 'factory/test'):
            self.c.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        self.c.p.run()  # the machine's grade of the plan: it fails
        from sfk import page

        _, data = page.compute(self.c.p.root, self.c.p.cfg(), self.c.machine, {'failing': [], 'ok': True})
        row = next(c for c in data['cards'] if c['n'] == 1)
        self.assertIn('The check of the plan failed', row['blocker'])
        self.assertIn('Change the plan files', row['blocker'])

    def test_a_plan_whose_scan_failed_while_its_grade_passed_says_a_secret_was_found(self):
        self.c.gh.perms['runner-person'] = 'admin'
        self.c.gh.add_issue(1, __import__('test_plan_items').CARD, labels=('factory', 'plan'), title='Plan: PRD')
        pr = self.c.p.pr('1.p', self.c.tm.PlanAndLessonsPRs.PLAN)
        self.c.gh.post_status(pr['head']['sha'], 'factory/scan', 'failure', 'secret:gh...(40 chars)')
        self.c.gh.post_status(pr['head']['sha'], 'factory/test', 'success', 'runner gate')
        self.c.p.run()
        from sfk import page

        _, data = page.compute(self.c.p.root, self.c.p.cfg(), self.c.machine, {'failing': [], 'ok': True})
        row = next(c for c in data['cards'] if c['n'] == 1)
        self.assertIn('a secret or a private word was found', row['blocker'])
        self.assertNotIn('the grade failed', row['blocker'])

    def test_a_parked_plan_is_one_item_not_two_with_the_same_title(self):
        from sfk import runner as runner_mod

        self.c.open_plan('CHANGES_REQUESTED')
        state = {'parked': 'spec', 'parked_from': 'spec', 'parked_why': 'plan', 'plan_rounds': 6}
        self.c.gh.comment(1, runner_mod.state_body(state))
        items = self.c.offered()
        titled = [i for i in items.values() if i['title'] == 'Plan: PRD']
        self.assertEqual(len(titled), 1, [i['item'] for i in titled])
        self.assertTrue(next(iter(titled))['item'].startswith('plan/'))


class S19WhatIsRunningIsReadBack(unittest.TestCase):
    """With `running_cmd` set, staging and production count as released only when it prints the version just
    released; after a rollback the old version is checked again and an unhealthy one asks the owner at once."""

    def setUp(self):
        from test_mergejob import FEATURE, Project
        from test_release import script

        from sfk import release

        self.addCleanup(mock.patch.stopall)
        self.waited = []  # a read-back that shows an old version asks again for minutes: the test keeps its own clock
        mock.patch.object(release, 'pause', self.waited.append).start()
        self.tmp = Path(tempfile.mkdtemp())
        self.running = self.tmp / 'running'  # what the running system says it is
        self.prod = self.tmp / 'prod'  # and what production says it is
        self.bad = self.tmp / 'bad'  # versions whose own check fails
        self.bad.write_text('')
        self.store = self.tmp / 'records'
        self.deploys = lambda target: script('echo "$FACTORY_RELEASE_SHA" > "%s"' % target)
        self.rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'owners': ['the-owner'],
            'approval_source': 'records',
            'approval_store': str(self.store),
            'approval_applied': str(self.tmp / 'applied'),
            'staging_cmd': self.deploys(self.running),
            'verify_cmd': script('! grep -q "$FACTORY_RELEASE_SHA" "%s"' % self.bad),
            'production_cmd': self.deploys(self.prod),
            'running_cmd': script(
                'if [ "$FACTORY_RELEASE_ENV" = staging ]; then cat "%s"; else cat "%s"; fi' % (self.running, self.prod)
            ),
        }
        self.p = Project(self.rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def newest(self):
        from sfk import release

        return release.main_versions(self.p.root, self.p.cfg())[0]

    def set_rules(self, **changes):
        self.rules.update(changes)
        self.p.main_commit('rules', {'.factory/config.json': dict(__import__('repo_helpers').RULES, **self.rules)})

    def promote(self):
        from sfk import approvals, release

        self.machine()  # staged
        (offered,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        approvals.Store(self.store).put(
            {
                'item': offered['item'],
                'version': offered['version'],
                'value': 'promote',
                'who': 'the-owner',
                'at': '2030-01-01T09:00:00Z',
                'via': 'page',
            }
        )
        self.machine()
        return offered['version']

    def test_a_staging_that_deploys_nothing_new_is_not_verified(self):
        from test_release import script

        from sfk import release

        self.set_rules(staging_cmd=script('true'))  # the deploy "worked", the old version is still running
        self.running.write_text('0' * 40 + '\n')
        self.machine()
        status = release.status_of(self.p.gh, self.newest(), release.STAGING, self.p.cfg())
        self.assertEqual(status['state'], 'failure')
        self.assertIn('staging is running 000000000000', status['description'])

    def test_a_staging_that_deploys_the_version_is_verified(self):
        from sfk import release

        self.machine()
        self.assertEqual(release.status_of(self.p.gh, self.newest(), release.STAGING, self.p.cfg())['state'], 'success')

    def test_a_production_that_deploys_nothing_is_not_released_and_asks_the_owner(self):
        from test_release import script

        from sfk import release

        self.machine()
        self.set_rules(production_cmd=script('true'))  # production_cmd claims success and deploys nothing
        self.prod.write_text('0' * 40 + '\n')  # and the old version is what still runs
        sha = self.promote()
        self.assertTrue(sha)
        status = release.status_of(self.p.gh, self.newest(), release.PRODUCTION, self.p.cfg())
        self.assertEqual(status['state'], 'failure')
        self.assertIn('production is running', status['description'])

    def test_a_rollback_onto_an_unhealthy_version_asks_the_owner_at_once(self):
        from test_release import script

        from sfk import release

        first = self.promote()  # a healthy first release
        self.assertEqual(release.status_of(self.p.gh, first, release.PRODUCTION, self.p.cfg())['state'], 'success')
        self.set_rules(
            rollback_cmd=script('true'),
            rollback_minutes=30,
            production_version_cmd=script('echo "$FACTORY_RELEASE_SHA"'),
        )  # the rollback does nothing to what runs
        self.p.main_commit('second change', {'src/two.txt': 'x\n'})
        self.machine()  # staged
        second = self.newest()
        self.bad.write_text(second + '\n')  # the second version fails its own check once it is in production
        from sfk import approvals

        (offered,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        approvals.Store(self.store).put(
            {
                'item': offered['item'],
                'version': offered['version'],
                'value': 'promote',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        self.machine()
        status = release.status_of(self.p.gh, second, release.PRODUCTION, self.p.cfg())
        self.assertTrue(status['description'].startswith('needs a choice'), status)
        self.assertIn('rolled back to', status['description'])

    def test_a_rollback_that_restores_a_version_whose_check_now_fails_asks_the_owner_too(self):
        from test_release import script

        from sfk import approvals, release

        first = self.promote()
        prev = self.tmp / 'prev'
        prev.write_text(self.prod.read_text())  # what a rollback puts back
        self.set_rules(
            rollback_cmd=script('cp "%s" "%s"' % (prev, self.prod)),
            rollback_minutes=30,
            production_version_cmd=script('echo "$FACTORY_RELEASE_SHA"'),
        )
        self.p.main_commit('second change', {'src/two.txt': 'x\n'})
        self.machine()
        second = self.newest()
        self.bad.write_text(
            '%s\n%s\n' % (second, first)
        )  # the second fails in production, and the first no longer passes
        (offered,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        approvals.Store(self.store).put(
            {
                'item': offered['item'],
                'version': offered['version'],
                'value': 'promote',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        self.machine()
        status = release.status_of(self.p.gh, second, release.PRODUCTION, self.p.cfg())
        self.assertTrue(status['description'].startswith('needs a choice'), status)
        self.assertIn('its check fails', status['description'])


class S20ASilentMachineIsShownWithNoCards(unittest.TestCase):
    """Once the machine has run, its silence beyond two wake periods is shown even when no card exists; one
    that wakes on time is not silent; a project where nothing ever ran shows nothing."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.addCleanup(mock.patch.stopall)
        self.p = Project({'page_issue': 7, 'checks_on': 'machine', 'machine_wake_minutes': 60}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()

    def note_at(self, now):
        from sfk import page

        with mock.patch.dict(os.environ, {'FACTORY_NOW': now}):
            _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        return [n for n in data['notes'] if 'nothing has been checked' in n]

    def test_a_machine_that_ran_and_then_went_quiet_is_shown_though_no_card_exists(self):
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T08:00:00Z'}):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertEqual(self.p.gh.issues_all('factory'), [])  # no card was ever opened
        self.assertEqual(self.note_at('2030-01-01T09:30:00Z'), [])  # it wakes every hour: not silent yet
        shown = self.note_at('2030-01-01T11:00:00Z')  # three hours: beyond two wake periods
        self.assertEqual(len(shown), 1)
        self.assertIn('the machine has not run', shown[0])

    def test_a_project_where_nothing_ever_ran_shows_nothing(self):
        self.assertEqual(self.note_at('2030-01-01T11:00:00Z'), [])
