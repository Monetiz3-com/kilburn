"""the infrastructure card. `infra/**` is a risk path with the label `risk/infra`, whose policy is the owner's
approval. Through the runner's step: where agents run on this computer the card's start line says the agent has the
reach of the owner's account, including any provider sign-in there; in a container it says nothing of the kind. In both
shapes the environment an agent is given holds no provider credential (canaries planted in the process's environment
and in a file)."""

import os
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_real_guard
from infra import card

from fake import CFG
from sfk import adapters, agents, common, mergejob, relay, runner

HERE = {'sandbox': {'where': 'this-computer'}}
CANARIES = {
    'AWS_SECRET_ACCESS_KEY': 'canary-aws',
    'AWS_ACCESS_KEY_ID': 'canary-aws-id',
    'CLOUDFLARE_API_TOKEN': 'canary-cf',
    'cloudflare_api_token': 'canary-lower',
    'my_token': 'canary-mine',
    'Db_Password': 'canary-db',
    'SERVICE_API_KEY': 'canary-svc',
    'DATABASE_URL': 'postgres://app:canary-db-pass' + '@' + 'db' + '.internal/app',  # the address holds a sign-in
    'DB_PASS': 'canary-pass',
    'GITHUB_PAT': 'canary-pat',
    'SIGNING_KEY': 'canary-signing',
    'SENTRY_DSN': 'canary-dsn',
    'NPM_AUTH': 'canary-npm',
}
WORDS = 'including any provider sign-in on this computer'


class TheInfraCardStarts(unittest.TestCase):
    setUp, person_merges_specs, world, card = (
        getattr(test_real_guard.EveryEntry, n) for n in ('setUp', 'person_merges_specs', 'world', 'card')
    )

    def run(self, result=None):
        with mock.patch.dict(os.environ, test_real_guard.EveryEntry.TOKENS):
            return super().run(result)

    def start(self, paths, **cfg):
        body = test_real_guard.test_unplanned.CARD.replace('`src/export.py`', ', '.join('`%s`' % p for p in paths))
        with mock.patch.object(test_real_guard.test_unplanned, 'CARD', body):
            self.card(**cfg)
        self.manifests['1']['paths'] = paths
        me = self.cfg['accounts']['runner']
        popen = mock.Mock(side_effect=FileNotFoundError)
        with mock.patch.object(adapters, 'subprocess', types.SimpleNamespace(**dict(vars(subprocess), Popen=popen))):
            try:
                runner.step(self.gh, self.cfg, self.root, self.gh.issue(1), me)
            except FileNotFoundError:
                pass
        return ' '.join(c.get('body') or '' for c in self.gh.comments(1))

    def test_an_infra_card_where_agents_run_on_this_computer_says_whose_reach_it_has(self):
        said = self.start(['infra/main.tf'], mode='real', **HERE)
        self.assertIn(
            'Agents run on this computer, with the reach of your account (your files and sign-ins), ' + WORDS, said
        )

    def test_the_same_card_in_a_container_and_a_card_that_is_not_infra_say_nothing_of_it(self):
        self.assertNotIn(
            WORDS, self.start(['infra/main.tf'], mode='real', sandbox={'runtime': 'docker', 'image': 'b:1'})
        )
        self.setUp()
        self.assertNotIn(WORDS, self.start(['src/export.py'], mode='real', **HERE))

    def test_the_label_the_path_and_the_policy_are_data_in_the_settings(self):
        cfg = common.DEFAULTS
        self.assertIn('risk/infra', cfg['risk_labels'])
        self.assertEqual(cfg['risk_policy']['infra'], 'owner')
        self.assertEqual(
            mergejob.risk_labels({'risk': [], 'kind': 'behaviour'}, ['infra/main.tf'], dict(common.DEFAULTS)),
            {'infra'},
        )
        self.assertEqual(
            mergejob.risk_labels({'risk': [], 'kind': 'behaviour'}, ['src/a.py'], dict(common.DEFAULTS)), {'none'}
        )

    def test_the_folder_is_the_setting_for_the_label_and_the_start_line_alike(self):
        moved = dict(common.DEFAULTS, infra_dir='ops/cloud/')
        rules = {'risk': [], 'kind': 'behaviour'}
        self.assertEqual(mergejob.risk_labels(rules, ['ops/cloud/main.tf'], moved), {'infra'})
        self.assertEqual(mergejob.risk_labels(rules, ['infra/main.tf'], moved), {'none'})  # not the folder any more
        self.assertTrue(card.is_infra(['ops/cloud/a.tf'], moved))
        self.assertFalse(card.is_infra(['infra/a.tf'], moved))
        self.assertTrue(card.is_infra(['./infra/a.tf'], common.DEFAULTS))


class NoProviderCredentialReachesAnAgent(unittest.TestCase):
    def cfg(self, **more):
        return dict(CFG, **more)

    def planted(self):
        return mock.patch.dict(os.environ, dict(CANARIES, **test_real_guard.EveryEntry.TOKENS))

    def test_the_role_environment_holds_none_of_them_in_a_container_and_on_this_computer(self):
        for where in ({'sandbox': {'runtime': 'docker', 'image': 'b:1'}}, HERE):
            with self.planted():
                env = agents.role_env(self.cfg(**where), 'builder')
            for name, value in CANARIES.items():
                self.assertNotIn(value, env.values(), name)

    def test_naming_a_secret_in_agent_env_in_any_letter_case_still_hands_over_nothing(self):
        for where in ({'sandbox': {'runtime': 'docker', 'image': 'b:1'}}, HERE):
            with self.planted():
                env = agents.role_env(self.cfg(agent_env=list(CANARIES), **where), 'builder')
                under_the_relay = relay.agent_env(self.cfg(agent_env=list(CANARIES), **where), '/s')
            for name, value in CANARIES.items():
                self.assertNotIn(value, env.values(), name)
                self.assertNotIn(value, under_the_relay.values(), name)

    def test_a_name_that_is_not_secret_like_passes_when_the_owner_lists_it_and_a_secret_like_one_never(self):
        for name in ('my_token', 'Db_Password', 'SERVICE_API_KEY', 'client_secret', 'ApiKey', 'STRIPE_KEY', 'DB_PASS'):
            self.assertTrue(common.secret_like(name), name)
        for name in ('AWS_REGION', 'LANG', 'CLOUDFLARE_ZONE_ID', 'PATH', 'KEYBOARD', 'PATTERN'):
            self.assertFalse(common.secret_like(name), name)
        self.assertTrue(common.secret_like('DATABASE_URL', 'postgres://u:p' + '@' + 'host/db'))
        self.assertFalse(
            common.secret_like('SITE_URL', 'https://example.com/a' + '@' + 'b')
        )  # an @ after the first slash
        with mock.patch.dict(os.environ, dict(test_real_guard.EveryEntry.TOKENS, AWS_REGION='eu-west-1')):
            env = agents.role_env(self.cfg(agent_env=['AWS_REGION'], **HERE), 'builder')
        self.assertEqual(env.get('AWS_REGION'), 'eu-west-1')

    def test_a_credential_in_a_file_is_not_in_the_environment_of_an_agent(self):
        folder = Path(tempfile.mkdtemp(prefix='cred-'))
        (folder / 'credentials').write_text('canary-file')
        with self.planted(), mock.patch.dict(os.environ, {'AWS_SHARED_CREDENTIALS_FILE': str(folder / 'credentials')}):
            env = agents.role_env(self.cfg(**HERE), 'builder')
        self.assertNotIn('AWS_SHARED_CREDENTIALS_FILE', env)
        self.assertNotIn(str(folder), ' '.join(env.values()))


if __name__ == '__main__':
    unittest.main()
