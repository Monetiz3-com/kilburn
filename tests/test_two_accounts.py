"""`accounts_pool: two`: one account builds, a second reviews and lands, and the keys' powers (tried before a start)
keep the roles apart. Through the settings check, doctor, the runner's start and the checks machine's start, with the
in-memory GitHub whose keys carry powers."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from onboarding import setup
from protection import keys as probekept
from protection import twoaccounts

from fake import CFG, FakeGitHub
from sfk import accounts, agents, common, mergejob, relay, runner
from sfk.common import SettingsRefused, config_problems

NAMES = ('FACTORY_BUILDER_TOKEN', 'FACTORY_REVIEWER_TOKEN', 'FACTORY_MERGE_TOKEN')
KEYS = dict(zip(NAMES, ('key-one', 'key-two', 'key-three')))
LANDING = ('ref', 'status', 'comment')  # the landing key may do all of it


def two(**acc):
    cfg = copy.deepcopy(CFG)
    cfg['accounts'] = dict(
        builder='ann-builds', reviewer='ben-reviews', reviewer2='', merger='ben-reviews', runner='ben-reviews'
    )
    cfg['accounts'].update(acc)
    cfg.update(accounts_pool='two', page_issue=1, mode='practice')
    return cfg


def problems(cfg):
    return [p for p in config_problems(cfg) if 'account' in p]


class TheSettingsCheck(unittest.TestCase):
    def test_two_accounts_are_accepted_only_with_the_setting(self):
        self.assertEqual(problems(two()), [])
        bare = dict(two(), accounts_pool='three')
        self.assertTrue(any('different GitHub accounts' in p and 'accounts_pool' in p for p in problems(bare)))
        self.assertTrue(any('runner' in p for p in problems(dict(bare, accounts=dict(bare['accounts'], merger='cy')))))

    def test_without_the_setting_three_different_accounts_are_still_needed(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts'].update(builder='a', reviewer='b', reviewer2='c', merger='b', runner='d')
        self.assertTrue(any('different GitHub accounts' in p for p in problems(cfg)))
        cfg['accounts'].update(merger='e')
        self.assertEqual(problems(cfg), [])

    def test_the_builder_equal_to_any_other_role_is_refused_in_this_mode_too(self):
        for role in ('reviewer', 'reviewer2', 'merger', 'runner'):
            cfg = two(**{role: 'ann-builds'})
            self.assertTrue(problems(cfg), role)

    def test_a_second_reviewer_must_be_another_account_than_the_reviewer_and_the_runner(self):
        self.assertTrue(problems(two(reviewer2='ben-reviews')))
        self.assertTrue(problems(two(reviewer2='cy-reviews', runner='cy-reviews')))
        self.assertEqual(problems(two(reviewer2='cy-reviews')), [])


class KeysWorld(unittest.TestCase):
    """The reviewing key and the landing key, as tried by GitHub: each key is a view of one in-memory GitHub."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, 'the page', labels=())
        self.root = Path(tempfile.mkdtemp())
        self.cfg = two()
        self.keys = dict(KEYS)
        self.views = {'FACTORY_REVIEWER_TOKEN': (), 'FACTORY_MERGE_TOKEN': LANDING, 'FACTORY_BUILDER_TOKEN': LANDING}
        self.opened, self.errors = [], {}
        env = mock.patch.dict(os.environ, self.keys)
        env.start()
        self.addCleanup(env.stop)

        def github(repo, var):
            self.opened.append(os.environ.get(var))
            return self.gh.with_powers(*self.views[var], errors=self.errors)

        patch = mock.patch.object(accounts, 'GitHub', github)
        patch.start()
        self.addCleanup(patch.stop)

    def gone(self):
        """Nothing a probe made is left: no probe branch, no comment on the page."""
        self.assertEqual([b for b in self.gh.pushed if 'probe' in b], [])
        self.assertEqual(self.gh.comments_[1], [])


class Keys(KeysWorld):
    def test_a_proper_set_of_keys_passes_and_is_remembered(self):
        self.assertEqual(accounts.start(self.cfg, self.root), '')
        self.gone()
        first = len(self.opened)
        self.assertGreater(first, 0)
        self.assertEqual(accounts.start(self.cfg, self.root), '')
        self.assertEqual(len(self.opened), first)  # not tried again
        kept = (self.root / probekept.KEPT).read_text()
        self.assertEqual(set(json.loads(kept)), {'reviewer', 'merger'})
        for secret in KEYS.values():
            self.assertNotIn(secret, kept)  # the fingerprint reveals nothing of the key

    def test_a_reviewing_key_that_can_do_more_is_refused_for_each_power_and_what_it_made_is_undone(self):
        for power, what in (('ref', 'make a branch'), ('status', 'post a status'), ('comment', 'write on the page')):
            self.views['FACTORY_REVIEWER_TOKEN'] = (power,)
            why = accounts.start(self.cfg, self.root)
            self.assertIn('the reviewing key can do more than review: make a new one', why)
            self.assertIn(what, why)
            self.gone()
        self.assertFalse((self.root / probekept.KEPT).exists())

    def test_a_key_that_can_do_everything_stops_at_the_first_probe_and_leaves_no_status(self):
        self.views['FACTORY_REVIEWER_TOKEN'] = LANDING
        why = accounts.start(self.cfg, self.root)
        self.assertIn('(it can make a branch)', why)
        self.gone()
        self.assertEqual(self.gh.statuses_, {})  # the one probe that cannot be undone never ran

    def test_the_status_is_tried_only_when_the_branch_and_the_page_were_refused(self):
        for power in (('ref', 'status'), ('comment', 'status')):
            self.views['FACTORY_REVIEWER_TOKEN'] = power
            self.assertNotIn('post a status', accounts.start(self.cfg, self.root))
            self.assertEqual(self.gh.statuses_, {})
            self.gone()
        self.views['FACTORY_REVIEWER_TOKEN'] = ('status',)
        self.assertIn('post a status', accounts.start(self.cfg, self.root))
        self.assertEqual(
            [s['context'] for s in sum(self.gh.statuses_.values(), [])], ['kilburn-probe (a test of the reviewing key)']
        )

    def test_a_forged_record_does_not_skip_the_probes_of_doctor_or_the_checks_machine(self):
        self.assertEqual(accounts.start(self.cfg, self.root), '')  # the record is now kept
        self.views['FACTORY_REVIEWER_TOKEN'] = (
            'ref',
        )  # the key was changed under the same value, or the record forged
        self.assertEqual(accounts.start(self.cfg, self.root), '')  # the runner's tick trusts the record: it saves time
        self.assertIn('can do more than review', accounts.start(self.cfg, self.root, True))  # doctor never does
        with (
            mock.patch.object(mergejob, 'git'),
            mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg),
            self.assertRaises(SettingsRefused) as got,
        ):
            mergejob.machine_once(self.gh, self.cfg, self.root)  # nor does the checks machine
        self.assertIn('can do more than review', str(got.exception))
        self.gone()

    def test_a_changed_key_is_tried_again(self):
        self.assertEqual(accounts.start(self.cfg, self.root), '')
        self.opened.clear()
        os.environ['FACTORY_REVIEWER_TOKEN'] = 'key-four'
        self.views['FACTORY_REVIEWER_TOKEN'] = ('ref',)
        self.assertIn('can do more than review', accounts.start(self.cfg, self.root))
        self.assertIn('key-four', self.opened)

    def test_a_key_whose_powers_cannot_be_seen_is_not_proven_and_nothing_is_kept(self):
        self.gh.fail('branch_sha', 'HTTP 502 Bad Gateway', times=1)
        self.assertIn('is not proven', accounts.start(self.cfg, self.root))
        self.assertFalse((self.root / probekept.KEPT).exists())
        self.gh.fail('open_prs', 'HTTP 502 Bad Gateway', times=1)
        self.assertIn('is not proven', accounts.start(self.cfg, self.root))
        self.gone()
        self.assertEqual(accounts.start(self.cfg, self.root), '')

    def test_the_landing_key_is_a_key_of_its_own(self):
        os.environ['FACTORY_MERGE_TOKEN'] = KEYS['FACTORY_REVIEWER_TOKEN']
        self.assertIn('the landing key is also the reviewer key', accounts.start(self.cfg, self.root))

    def test_without_the_setting_nothing_is_tried(self):
        self.views['FACTORY_REVIEWER_TOKEN'] = LANDING
        self.assertEqual(accounts.start(dict(self.cfg, accounts_pool='three'), self.root), '')
        self.assertEqual(self.opened, [])

    def test_the_answer_of_set_up_makes_account_two_the_reviewer_the_lander_and_the_runner(self):
        base = copy.deepcopy(CFG)
        base['accounts'].update(builder='ann-builds', reviewer='ben-reviews', reviewer2='', merger='', runner='')
        base['page_issue'] = 1
        got = probekept.apply(base)
        self.assertEqual(problems(got), [])
        self.assertEqual(got['accounts_pool'], 'two')

    # --- where it is called from
    def test_doctor_says_it_and_the_runner_starts_no_agent(self):
        self.views['FACTORY_REVIEWER_TOKEN'] = ('status',)
        said = []
        with mock.patch.object(setup.shutil, 'which', return_value='/bin/gh'), mock.patch.object(setup, 'GitHub'):
            setup.doctor(self.cfg, said.append, root=self.root)
        self.assertTrue(any(x.startswith('PROBLEM the reviewing key can do more than review') for x in said), said)
        with mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg):
            out = runner.tick(self.gh, self.cfg, self.root)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].startswith('no agent starts: the reviewing key can do more than review'), out)
        self.gone()

    def test_removing_the_gate_lets_the_runner_start(self):  # the proof that the refusal above is the gate's
        self.views['FACTORY_REVIEWER_TOKEN'] = ('status',)
        with (
            mock.patch.object(accounts, 'start', return_value=''),
            mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg),
        ):
            out = runner.tick(self.gh, self.cfg, self.root)
        self.assertFalse(any('the reviewing key' in x for x in out), out)

    def test_the_checks_machine_does_not_land_with_a_key_it_has_not_tried(self):
        self.views['FACTORY_MERGE_TOKEN'] = LANDING
        os.environ['FACTORY_MERGE_TOKEN'] = KEYS['FACTORY_REVIEWER_TOKEN']
        with (
            mock.patch.object(mergejob, 'git'),
            mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg),
            self.assertRaises(SettingsRefused) as got,
        ):
            mergejob.machine_once(self.gh, self.cfg, self.root)
        self.assertIn('landing key', str(got.exception))

    def test_no_agent_launch_and_no_relay_session_carries_the_landing_key(self):
        cfg = dict(self.cfg, accounts=dict(self.cfg['accounts'], reviewer2='cy-reviews'))
        cfg['tokens'] = dict(cfg['tokens'], reviewer2='FACTORY_REVIEWER2_TOKEN')
        with mock.patch.dict(os.environ, {'FACTORY_REVIEWER2_TOKEN': 'key-five'}):
            for role in agents.ROLES:
                env = agents.role_env(cfg, role)
                self.assertNotIn(KEYS['FACTORY_MERGE_TOKEN'], env.values(), role)
                self.assertNotIn('FACTORY_MERGE_TOKEN', env)
            session = relay.agent_env(cfg, '/run/relay.sock')
            self.assertNotIn(KEYS['FACTORY_MERGE_TOKEN'], session.values())
            self.assertNotIn('FACTORY_MERGE_TOKEN', session)


class WhatGitHubSays(KeysWorld):
    """An error is a refusal only when GitHub says so in words (403, "not accessible"): anything else proves nothing."""

    NOT_PROVEN = 'is not proven'
    ERRORS = {
        'a 5xx': 'gh: HTTP 502 Bad Gateway',
        'a 429': 'gh: API rate limit exceeded (HTTP 429)',
        'a rate limit that is a 403': 'gh: You have exceeded a secondary rate limit (HTTP 403)',
        'a 403 that names a rate limit': 'gh: rate limit exceeded: resource not accessible for now (HTTP 403)',
        'a 404': 'gh: Not Found (HTTP 404)',
        'a time-out': 'gh: the request timed out',
    }

    def start_with(self, call, error):
        from sfk.github import refused

        self.errors.clear()
        self.errors[call] = refused(error)
        return accounts.start(self.cfg, self.root)

    def test_each_of_the_three_tries_with_an_error_that_is_no_refusal_is_not_proven_and_nothing_starts(self):
        for call in ('create_branch', 'comment', 'post_status'):
            for what, error in self.ERRORS.items():
                self.views['FACTORY_REVIEWER_TOKEN'] = ()  # the key is right: only the answer is unclear
                got = self.start_with(call, error)
                self.assertIn(self.NOT_PROVEN, got, (call, what))
                self.assertNotIn('can do more than review', got, (call, what))
                self.assertFalse((self.root / probekept.KEPT).exists(), (call, what))
                self.gone()

    def test_a_refusal_in_githubs_words_is_a_refusal_and_the_sentence_is_whole(self):
        self.assertEqual(accounts.start(self.cfg, self.root), '')
        self.views['FACTORY_REVIEWER_TOKEN'] = ('ref',)
        os.environ['FACTORY_REVIEWER_TOKEN'] = 'key-six'
        why = accounts.start(self.cfg, self.root)
        self.assertTrue(why.endswith('(it can make a branch)'), why)
        got = self.start_with('open_prs', 'gh: Not Found (HTTP 404)')
        self.assertIn('The test "read the code" got an answer', got)  # which try it was
        self.assertIn('GitHub said: gh: Not Found (HTTP 404))', got)  # GitHub's own words, cleaned
        self.assertTrue(got.endswith('tell us the words'), got)  # and what to do
        long = 'gh: ' + 'a word ' * 30 + '(HTTP 502)'
        said = self.start_with('create_branch', long).split('GitHub said: ')[1].split('). Try again')[0]
        self.assertTrue(said.endswith(' ...') and len(said) <= 84 and not said.endswith('wo ...'), said)  # no cut word

    def test_the_settings_of_a_first_set_up_may_hold_two_accounts_and_nothing_starts_until_the_page_and_the_keys(self):
        first = dict(self.cfg, page_issue=0)  # set-up writes the settings before it makes the page
        self.assertEqual([p for p in config_problems(first) if 'page' in p or 'account' in p], [])
        why = accounts.start(first, self.root)
        self.assertEqual(why, twoaccounts.NO_PAGE)
        self.assertIn('finish set-up', why)
        with mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg):
            out = runner.tick(self.gh, first, self.root)
        self.assertEqual(out, ['no agent starts: ' + twoaccounts.NO_PAGE])
        self.assertFalse((self.root / probekept.KEPT).exists())
        self.gone()
        self.assertEqual(accounts.start(self.cfg, self.root), '')  # the page exists now: the keys are tried and pass

    def test_the_page_is_asked_before_any_key_on_every_machine(self):
        for name in NAMES:  # a machine that holds no key at all still refuses while the page is not made
            os.environ.pop(name, None)
        self.assertEqual(accounts.start(dict(self.cfg, page_issue=0), self.root, True), twoaccounts.NO_PAGE)

    def test_the_runners_machine_without_the_reviewing_key_starts_no_reviewer_and_says_why(self):
        os.environ.pop('FACTORY_REVIEWER_TOKEN')
        why = accounts.start(self.cfg, self.root)
        self.assertEqual(why, twoaccounts.NO_KEY % 'FACTORY_REVIEWER_TOKEN')
        self.assertIn('run doctor', why)
        with mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: cfg):
            self.assertEqual(runner.tick(self.gh, self.cfg, self.root), ['no agent starts: ' + why])
        self.assertEqual(self.opened, [])

    def test_the_checks_machine_proves_only_the_keys_it_holds_and_starts_no_agent(self):
        os.environ.pop('FACTORY_REVIEWER_TOKEN')
        self.assertEqual(accounts.start(self.cfg, self.root, True), '')
        self.assertEqual(list(probekept.read(self.root)), ['merger'])  # the landing key it holds, and nothing else

    def test_a_remembered_pass_that_cannot_be_read_is_no_pass(self):
        (self.root / probekept.KEPT).parent.mkdir(parents=True, exist_ok=True)
        for text in ('{not json', '[1, 2]', '"x"', ''):
            (self.root / probekept.KEPT).write_text(text)
            self.assertEqual(accounts.start(self.cfg, self.root), '', text)
            self.assertIn('reviewer', probekept.read(self.root))

    def test_the_tick_takes_the_setting_from_mains_rules_not_the_local_ones(self):
        self.views['FACTORY_REVIEWER_TOKEN'] = ('status',)
        local = dict(self.cfg, accounts_pool='three')
        with mock.patch.object(mergejob, 'rules_config', lambda root, ref, cfg: dict(cfg, accounts_pool='two')):
            out = runner.tick(self.gh, local, self.root)
        self.assertTrue(out[0].startswith('no agent starts: the reviewing key can do more than review'), out)


class TheRealClient(unittest.TestCase):
    """The probes driven through the kit's own GitHub client with only its transport (`gh api`) stood in for."""

    def setUp(self):
        from types import SimpleNamespace

        from sfk import github

        self.seen, self.let_through = [], set()
        self.answers = {}  # (method, path-start) -> (code, text) the transport gives instead of the default
        self.cfg = two()
        env = mock.patch.dict(os.environ, {'REVIEWING_KEY': 'key-seven'})
        env.start()
        self.addCleanup(env.stop)

        def transport(cmd, env=None, stdin=None, timeout=None):
            method, path = cmd[cmd.index('-X') + 1], cmd[cmd.index('-X') + 2]
            self.seen.append((method, path))
            for (m, start), (code, text) in self.answers.items():
                if m == method and start in path:
                    return SimpleNamespace(returncode=code, stdout='', stderr=text)
            if method == 'GET' and 'git/ref/heads/main' in path:
                return SimpleNamespace(returncode=0, stdout=json.dumps({'object': {'sha': 'a' * 40}}), stderr='')
            if method == 'GET':
                return SimpleNamespace(returncode=0, stdout='[]', stderr='')
            if method == 'POST' and path.endswith('/comments'):
                return SimpleNamespace(returncode=0, stdout=json.dumps({'id': 77}), stderr='')
            if method == 'POST':
                return SimpleNamespace(returncode=0, stdout='{}', stderr='')
            return SimpleNamespace(returncode=0, stdout='', stderr='')

        for p in (mock.patch.object(github, 'run', transport), mock.patch.object(github, 'WAIT', lambda s: None)):
            p.start()
            self.addCleanup(p.stop)
        self.gh = github.GitHub('acme/widgets', 'REVIEWING_KEY')

    NO = ('gh: Resource not accessible by personal access token (HTTP 403)', 1)

    def refuse_all(self):
        for m, start in (('POST', 'git/refs'), ('POST', 'comments'), ('POST', 'statuses')):
            self.answers[(m, start)] = (self.NO[1], self.NO[0])

    def test_a_narrow_key_passes_with_the_real_client(self):
        self.refuse_all()
        self.assertEqual(accounts.probe_reviewing(self.gh, self.cfg), [])
        self.assertEqual([m for m, _ in self.seen if m == 'DELETE'], [])  # nothing was made, so nothing is undone

    def test_removal_the_decision_taken_out_of_the_core_no_longer_tells_a_refusal_from_a_rate_limit(self):
        self.refuse_all()
        with mock.patch.object(accounts, 'may_not', lambda e: False):  # no 403 counts as "may not"
            self.assertIn('is not proven', accounts.probe_reviewing(self.gh, self.cfg)[0])
        self.answers[('POST', 'git/refs')] = (1, 'gh: API rate limit exceeded (HTTP 403)')
        self.assertIn('is not proven', accounts.probe_reviewing(self.gh, self.cfg)[0])  # a rate limit proves nothing
        with mock.patch.object(accounts, 'may_not', lambda e: True):  # every error counts as "may not"
            self.assertEqual(
                accounts.probe_reviewing(self.gh, self.cfg), []
            )  # and a rate limit now proves a narrow key

    def test_a_bare_403_or_an_sso_block_is_not_a_refusal_in_githubs_words(self):
        for text in ('gh: Forbidden (HTTP 403)', 'gh: Resource protected by organization SAML enforcement (HTTP 403)'):
            self.refuse_all()
            self.answers[('POST', 'git/refs')] = (1, text)
            self.assertIn('is not proven', accounts.probe_reviewing(self.gh, self.cfg)[0], text)

    def test_a_key_refused_the_read_itself_is_not_proven_narrow_and_tries_nothing_more(self):
        self.refuse_all()
        self.answers[('GET', 'git/ref/heads/main')] = (self.NO[1], self.NO[0])  # the very words of a refusal
        got = accounts.probe_reviewing(self.gh, self.cfg)
        self.assertIn('is not proven', got[0])
        self.assertIn('read the code', got[0])
        self.assertEqual([m for m, _ in self.seen if m == 'POST'], [])  # nothing was tried after it

    def test_a_read_that_goes_through_and_gives_no_branch_is_not_proven_and_says_nothing_not_true(self):
        self.refuse_all()
        with mock.patch.object(self.gh, 'branch_sha', lambda branch: ''):
            got = accounts.probe_reviewing(self.gh, self.cfg)
        self.assertIn('is not proven', got[0])
        self.assertIn('GitHub said: nothing)', got[0])
        self.assertEqual([m for m, _ in self.seen if m == 'POST'], [])

    def test_a_key_let_through_is_undone_with_the_real_clients_deletes(self):
        got = accounts.probe_reviewing(self.gh, self.cfg)
        self.assertIn('(it can make a branch)', got[0])
        self.assertTrue(any(m == 'DELETE' and 'git/refs/heads/kilburn-probe/' in p for m, p in self.seen), self.seen)
        self.refuse_all()
        del self.answers[('POST', 'comments')]
        self.seen.clear()
        self.assertIn('(it can write on the page)', accounts.probe_reviewing(self.gh, self.cfg)[0])
        self.assertTrue(any(m == 'DELETE' and p.endswith('issues/comments/77') for m, p in self.seen), self.seen)

    def test_only_a_403_in_githubs_words_counts_as_a_refusal_with_the_real_client(self):
        for text in (
            'gh: Not Found (HTTP 404)',
            'gh: API rate limit exceeded (HTTP 403)',
            'gh: Resource not accessible by personal access token (HTTP 502)',
            'gh: HTTP 502 Bad Gateway',
        ):
            self.refuse_all()
            self.answers[('POST', 'git/refs')] = (1, text)
            self.assertIn('is not proven', accounts.probe_reviewing(self.gh, self.cfg)[0], text)

    def test_the_real_error_keeps_githubs_words_on_detail_and_not_in_its_message(self):
        from sfk.common import FactoryError

        self.refuse_all()
        with self.assertRaises(FactoryError) as got:
            self.gh.create_branch('x', 'a' * 40)
        self.assertNotIn('403', str(got.exception))
        self.assertIn('not accessible', got.exception.detail)


class TwoModeLands(unittest.TestCase):
    """In two mode the merge job's real pass lands a change the builder opened and account two reviewed, with account
    two's landing key; and refuses one that account two opened."""

    def project(self):
        from repo_helpers import Project, manifest

        accounts = {
            'builder': 'bot-build',
            'reviewer': 'bot-review',
            'reviewer2': '',
            'merger': 'bot-review',
            'runner': 'bot-review',
        }
        rules = {
            'accounts': accounts,
            'accounts_pool': 'two',
            'page_issue': 5,
            'risk_policy': {'none': 'none', 'security': 'reviewer'},
        }
        p = Project(rules, files=manifest('T1', ['src/**'], 'true', risk=['security']))
        p.gh.me = 'bot-review'  # the merge job acts as account two's landing key
        p.gh.protected = {  # protection as set-up leaves it: merging restricted to the landing account
            'required_status_checks': {
                'strict': True,
                'contexts': ['factory/scan', 'factory/test', 'factory/grader', 'factory/review'],
            },
            'required_pull_request_reviews': {'dismiss_stale_reviews': True, 'require_last_push_approval': True},
            'allow_force_pushes': {'enabled': False},
            'allow_deletions': {'enabled': False},
            'enforce_admins': {'enabled': True},
            'restrictions': {'users': [{'login': 'bot-review'}], 'teams': [], 'apps': []},
        }
        return p

    def test_a_change_the_builder_opened_and_account_two_reviewed_lands(self):
        p = self.project()
        pr = p.pr('T1', {'src/a': '1'})
        self.assertIn('waiting for approvals', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED')  # account two's reviewing key: a check of the exact head
        lines, _ = p.run()
        self.assertIn('merged', lines[0], lines)
        self.assertEqual([m[1] for m in p.gh.merges], [pr['head']['sha']])  # exactly the head that was reviewed

    def test_a_change_account_two_opened_is_refused_and_does_not_land(self):
        p = self.project()
        pr = p.pr('T1', {'src/a': '1'})
        pr['user'] = {'login': 'Bot-Review'}  # account two's own change, in another case
        p.gh.review(pr, 'bot-build', 'APPROVED')
        lines, _ = p.run()
        self.assertIn('only the builder account opens a change that lands', lines[0])
        self.assertEqual(p.gh.merges, [])

    def test_a_change_opened_from_a_fork_is_not_landed_in_any_mode(self):
        from repo_helpers import Project, manifest

        for p in (self.project(), Project(files=manifest('T1', ['src/**'], 'true'))):
            pr = p.pr('T1', {'src/a': '1'})
            pr['base']['repo'] = {'full_name': 'acme/widgets'}
            pr['head']['repo'] = {'full_name': 'someone-else/widgets'}
            self.assertIn('opened from another repository', p.run()[0][0])
            self.assertEqual(p.gh.merges, [])
            pr['head']['repo'] = {'full_name': 'ACME/Widgets'}  # this repository, in another case
            self.assertNotIn('another repository', p.run()[0][0])

    def test_the_builders_login_in_another_case_is_the_builder(self):
        p = self.project()
        pr = p.pr('T1', {'src/a': '1'})
        pr['user'] = {'login': 'BOT-BUILD'}
        self.assertIn('waiting for approvals', p.run()[0][0])

    def test_without_the_setting_the_author_is_not_asked_and_the_lander_never_approves(self):
        from sfk import mergejob as mj

        three = {'accounts': {'builder': 'b', 'reviewer': 'r', 'merger': 'm'}, 'owners': ['o']}
        cfg = dict(common.DEFAULTS, **three)
        self.assertEqual(accounts.not_builders({'user': {'login': 'r'}}, cfg), '')
        self.assertTrue(mj.missing_approvals({'security'}, {'m'}, dict(cfg, accounts_pool='three')))
        two_cfg = dict(cfg, accounts_pool='two', accounts={'builder': 'b', 'reviewer': 'r', 'merger': 'r'})
        self.assertNotIn('security: ', ' '.join(mj.missing_approvals({'none'}, {'r'}, two_cfg)))
        self.assertTrue(mj.missing_approvals({'security'}, {'b'}, two_cfg))  # the builder never approves


class ThePage(unittest.TestCase):
    def test_the_owners_approval_sentence_on_the_page_is_the_one_constant_of_set_up(self):
        from projectasks import projectqs

        page = ' '.join((Path(__file__).resolve().parent.parent / 'docs' / 'TWO-ACCOUNTS.md').read_text().split())
        self.assertIn(' '.join(projectqs.OWN_LOGIN_SAYS.split()), page)


if __name__ == '__main__':
    unittest.main()
