"""G2: set-up finishes the job it starts: the settings reach main in one pull request, the labels and the page issue
exist, and what is left for the owner is printed as numbered steps."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import publish, wizard
from test_wizard import ANSWERS, KEY, URL

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import FakeGitHub
from helpers import repo_with_origin
from sfk.common import DEFAULTS, FactoryError, config_problems, merge

CLOUD = dict(
    ANSWERS,
    runner='the-runner',
    project='existing',
    checks_on='cloud',
    approval_public_key=KEY,
    approve_url=URL,
    approval_sync='true {store}',
    merger='acme-lander',
    org='y',
    summary_cmd='./send-summary',
    page_address='https://status.example.com/',
)


class Gh(FakeGitHub):
    """The in-memory GitHub with the calls set-up makes to put the settings on main."""

    def __init__(self, login='bot-build'):
        super().__init__()
        self.me = login


def run(root, answers, gh=None, builder=None, lines=None, env=None):
    gh, builder = gh or FakeGitHub(), builder or FakeGitHub()
    lines = [] if lines is None else lines
    code = wizard.run(
        root,
        out=lines.append,
        answers=answers,
        env={} if env is None else env,
        prove=lambda *a: [],
        gh=(gh, builder),
    )
    return code, gh, builder, lines


class Finish(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def test_the_card_template_carries_the_label_set_up_chose_when_it_had_to_switch(self):
        gh = FakeGitHub()
        gh.add_issue(5, "someone else's issue", labels=('factory',))  # open issues already carry the kit's label
        gh.issues_[5]['user'] = {'login': 'some-person'}  # a person's: one the factory opened is no clash
        code, gh, builder, lines = run(self.root, dict(CLOUD, publish='y'), gh=gh)
        template = builder.pushed[publish.BRANCH]['.github/ISSUE_TEMPLATE/factory-card.md']
        self.assertIn('labels: factory-adopted\n', template)
        self.assertEqual(json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])['label'], 'factory-adopted')

    def test_the_card_template_is_left_out_when_the_kits_own_label_is_free(self):
        code, gh, builder, lines = run(self.root, dict(CLOUD, publish='y'))
        self.assertNotIn('.github/ISSUE_TEMPLATE/factory-card.md', builder.pushed[publish.BRANCH])

    def test_a_complete_set_of_answers_ends_with_the_pull_request_open_labels_and_page_issue_made(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        self.assertEqual(code, 0, '\n'.join(lines))
        pr = builder.created_prs[0]
        self.assertEqual((pr['base'], pr['head']), ('main', publish.BRANCH))
        self.assertIn('.factory/config.json', builder.pushed[publish.BRANCH])
        config = json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])
        self.assertEqual(config['page_issue'], gh.page_number)
        self.assertEqual(config_problems(merge(DEFAULTS, config), self.root), [])
        made = set(gh.labels_made)
        self.assertTrue({'factory', 'stage/spec', 'stage/done', 'risk/security'} <= made, made)
        self.assertIn('Factory status page', gh.issues_[gh.page_number]['title'])
        local = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(local['page_issue'], gh.page_number)  # the file on this computer says the same

    def test_with_the_machine_landing_the_derived_settings_are_said_and_written(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        config = json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])
        self.assertEqual((config['merge_mode'], config['approval_source']), ('job', 'records'))
        self.assertEqual(config['accounts']['merger'], 'acme-lander')
        self.assertEqual(
            (config['summary_cmd'], config['page_address']), ('./send-summary', 'https://status.example.com/')
        )
        text = '\n'.join(lines)
        self.assertIn('The factory lands work itself, under an account no AI uses', text)
        self.assertIn('Your approval is a button you press on the page in real work', text)
        self.assertIn('one line you type yourself in practice mode', text)

    def test_a_missing_answer_is_asked_for_never_guessed(self):
        answers = {k: v for k, v in CLOUD.items() if k != 'merger'}
        answers['mode'], answers['understood'] = (
            'real',
            'yes',
        )  # a practice project's own login lands the work: only real work must be asked
        with self.assertRaises(FactoryError) as e:
            run(self.root, answers)
        self.assertIn('merger', str(e.exception))
        self.assertIn('real work needs its own landing account', str(e.exception))

    def test_the_machine_with_logins_kept_on_this_computer_is_refused_in_plain_words(self):
        with self.assertRaises(FactoryError) as e:
            run(self.root, dict(CLOUD, logins_in='machine'))
        self.assertIn('config on main', str(e.exception))

    def test_what_the_owner_must_do_outside_is_named_in_numbered_steps(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        steps = [x for x in lines if x[:3].strip().rstrip('.').isdigit()]
        self.assertGreaterEqual(len(steps), 3)
        text = '\n'.join(steps)
        self.assertIn('organisation', text)  # an admin of the organisation must act
        self.assertIn('acme-lander', text)  # the landing identity needs its token
        self.assertIn('FACTORY_BUILDER_TOKEN', text)  # tokens that are not set here
        self.assertIn('#%d' % 1, text)  # the pull request to read and merge
        for s in steps:
            self.assertEqual(s.count('. '), 1, s)  # one sentence each

    def test_a_service_secret_step_names_the_command_never_the_value(self):
        answers = dict(
            CLOUD,
            services='db|database|staging|DB_STAGING_URL|psql -c 1',
            secret_cmd='vault read -field=v {name}',
        )
        code, gh, builder, lines = run(self.root, answers)
        config = json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])
        self.assertEqual(config['secret_cmd'], 'vault read -field=v {name}')
        self.assertTrue(any('DB_STAGING_URL' in x and x.strip()[0].isdigit() for x in lines))

    def test_a_second_run_opens_no_second_pull_request_and_makes_no_second_page_issue(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        issues = len(gh.issues_)
        code, gh, builder, lines = run(self.root, CLOUD, gh=gh, builder=builder)
        self.assertEqual(len(builder.created_prs), 1)
        self.assertEqual(len(gh.issues_), issues)
        self.assertIn('is already open', '\n'.join(lines))  # main has no settings yet: it goes on to publish

    def test_a_merged_settings_pull_request_does_not_stop_a_later_one(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        builder.prs[0]['state'] = 'closed'  # merged: the branch is gone and the pull request is not open
        del builder.pushed[publish.BRANCH]
        code, gh, builder, lines = run(self.root, dict(CLOUD, parallel='4'), gh=gh, builder=builder)
        self.assertEqual(len(builder.created_prs), 2)
        self.assertEqual(json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])['parallel'], 4)

    def test_an_open_pull_request_gets_the_changed_files_from_a_later_run(self):
        code, gh, builder, lines = run(self.root, CLOUD)
        code, gh, builder, lines = run(self.root, dict(CLOUD, parallel='4'), gh=gh, builder=builder)
        self.assertEqual(len(builder.created_prs), 1)
        self.assertEqual(json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])['parallel'], 4)
        self.assertIn('updated', '\n'.join(lines))

    def test_the_page_issue_is_found_again_when_the_pull_request_step_failed(self):
        gh, builder = FakeGitHub(), FakeGitHub()
        builder.branch_sha = lambda name: None  # main cannot be found: the pull request step fails
        code, gh, builder, lines = run(self.root, CLOUD, gh=gh, builder=builder)
        self.assertEqual(code, 1)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())  # nothing is kept here
        issues = len(gh.issues_)
        run(self.root, CLOUD, gh=gh, builder=builder)  # a retry finds the page issue by its label: no second one
        self.assertEqual(len(gh.issues_), issues)

    def test_the_runner_login_is_written_and_set_up_refuses_to_finish_without_it(self):
        code, gh, builder, lines = run(self.root, dict(CLOUD, runner='the-runner'))
        self.assertEqual(code, 0, '\n'.join(lines))
        config = json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])
        self.assertEqual(config['accounts']['runner'], 'the-runner')
        with self.assertRaises(FactoryError) as e:
            run(self.root, dict(CLOUD, runner=''))
        self.assertIn('runner', str(e.exception))
        self.assertIn('acts as', str(e.exception))

    def test_the_default_for_the_runner_is_the_login_signed_in_on_this_computer(self):
        from unittest import mock

        from onboarding import wizard

        with mock.patch.object(wizard, 'signed_in_login', return_value='the-signed-in-login'):
            code, gh, builder, lines = run(self.root, {k: v for k, v in CLOUD.items() if k != 'runner'})
        config = json.loads(builder.pushed[publish.BRANCH]['.factory/config.json'])
        self.assertEqual(config['accounts']['runner'], 'the-signed-in-login')

    def test_a_card_waiting_for_a_person_never_has_a_blank_reason_after_set_up(self):
        import copy

        import test_runner

        from sfk import page

        t = test_runner.RunnerTest('parked_builder')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.parked_builder()  # the runner parks the card after its attempts: the real comment and state
        # set-up is answered with the login the runner acts as; the page then reads the card's state by that account
        run(self.root, dict(CLOUD, runner=t.gh.login()))
        written = json.loads((self.root / '.factory' / 'config.json').read_text())
        cfg = dict(t.cfg, accounts=dict(t.cfg['accounts'], runner=written['accounts']['runner']))
        viewer = copy.copy(t.gh)
        viewer.me = 'someone-who-only-runs-the-page'  # not the runner
        row = next(r for r in page.cards(t.root, cfg, viewer, set()) if r['n'] == 1)
        self.assertTrue(row['owner'], row)
        self.assertTrue(row['blocker'].strip(), row)
        self.assertNotEqual(row['stage'], '')

    def test_the_settings_branch_is_on_the_list_of_the_factorys_own_branches(self):
        from sfk import flow

        self.assertTrue(flow.is_factory_branch(publish.BRANCH))

    def test_an_answer_of_no_leaves_the_pull_request_unopened(self):
        code, gh, builder, lines = run(self.root, dict(CLOUD, publish='n'))
        self.assertEqual(builder.created_prs, [])
        self.assertEqual(gh.labels_made if hasattr(gh, 'labels_made') else [], [])


if __name__ == '__main__':
    unittest.main()
