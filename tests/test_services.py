"""Outside services: a secret reaches only the check or the environment it serves, and never a log or an agent."""

import copy
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import agents, services

VALUE = 'hunter2-not-a-real-value'
STAGING_VALUE = 'staging-value-123'


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


class Services(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        # the secret store stand-in: prints the value for a name; fails for any other
        self.cfg['secret_cmd'] = [
            script(
                'case "$1" in AWS_PROD_KEY) echo %s;; DB_STAGING_URL) echo %s;; *) echo "no $1 %s" >&2; exit 1;; esac'
                % (VALUE, STAGING_VALUE, VALUE)
            ),
            '{name}',
        ]
        self.cfg['services'] = [
            {
                'name': 'aws',
                'for': 'hosting',
                'environment': 'production',
                'secret': 'AWS_PROD_KEY',
                'check': script('test -n "$AWS_PROD_KEY"'),
            },
            {
                'name': 'db',
                'for': 'database',
                'environment': 'staging',
                'secret': 'DB_STAGING_URL',
                'check': script('test -n "$DB_STAGING_URL"'),
            },
        ]
        self.lines = []
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'SOME_OTHER_VAR': 'keep-me-out'}).start()
        self.addCleanup(mock.patch.stopall)

    def doctor(self):
        self.lines.clear()
        return services.doctor(self.cfg, self.lines.append)

    def shown(self):
        return '\n'.join(self.lines)

    def test_a_connected_service_is_reported_connected(self):
        self.assertEqual(self.doctor(), 0)
        self.assertIn('ok      service aws (production): connected', self.shown())
        self.assertIn('ok      service db (staging): connected', self.shown())

    def test_a_check_that_prints_its_secret_has_it_withheld(self):
        self.cfg['services'][0]['check'] = script(
            'echo "connecting with $AWS_PROD_KEY"; echo "$AWS_PROD_KEY" >&2; exit 1'
        )
        self.assertEqual(self.doctor(), 1)
        self.assertNotIn(VALUE, self.shown())
        self.assertIn('[withheld]', self.shown())
        self.assertIn('PROBLEM The service aws (production) is not connected', self.shown())

    def test_a_secret_that_spans_lines_is_withheld_whole_and_line_by_line(self):
        multi = 'tok3n-part-one-Zq81\nsecond-line-Xw27pp'
        shown = services.scrub('connect failed with key ' + multi + '\n', [multi])
        self.assertNotIn('Zq81', shown)
        self.assertNotIn('Xw27pp', shown)
        one_line = services.scrub('line is second-line-Xw27pp only', [multi])
        self.assertNotIn('Xw27pp', one_line)

    def test_output_that_looks_like_a_secret_is_withheld_whole(self):
        token = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        self.cfg['services'][0]['check'] = script('echo "token %s"; exit 1' % token)
        self.doctor()
        self.assertNotIn(token, self.shown())
        self.assertIn('(output withheld', self.shown())

    def test_a_failing_check_is_not_connected_with_its_exit_code(self):
        self.cfg['services'][1]['check'] = script('exit 7')
        self.assertEqual(self.doctor(), 1)
        self.assertIn('PROBLEM The service db (staging) is not connected (its check exited with 7)', self.shown())

    def test_a_missing_secret_is_reported_by_name_never_by_value(self):
        self.cfg['services'][0]['secret'] = 'NOT_STORED'
        self.assertEqual(self.doctor(), 1)
        self.assertIn('PROBLEM The secret for the service aws (production) is missing (NOT_STORED)', self.shown())
        self.assertNotIn(VALUE, self.shown())  # the store's own error text is not shown either

    def test_no_secret_command_is_one_problem_not_a_guess(self):
        del self.cfg['secret_cmd']
        self.assertEqual(self.doctor(), 1)
        self.assertIn('no command to fetch their secrets is named', self.shown())

    def test_a_service_with_no_check_command_is_only_information(self):
        del self.cfg['services'][0]['check']
        self.assertEqual(self.doctor(), 0)
        self.assertIn('no check command', self.shown())

    def test_no_services_means_no_report(self):
        self.cfg['services'] = []
        self.assertEqual(self.doctor(), 0)
        self.assertEqual(self.lines, [])

    def test_a_service_for_production_is_absent_from_the_staging_environment(self):
        stg = services.release_env(self.cfg, 'staging')
        prod = services.release_env(self.cfg, 'production')
        self.assertEqual(stg.get('DB_STAGING_URL'), STAGING_VALUE)
        self.assertNotIn('AWS_PROD_KEY', stg)
        self.assertEqual(prod.get('AWS_PROD_KEY'), VALUE)
        self.assertNotIn('DB_STAGING_URL', prod)
        self.assertNotIn('SOME_OTHER_VAR', stg)  # only the allowlist and the secrets of that environment

    def test_a_secret_that_cannot_be_read_stops_the_release_environment(self):
        self.cfg['services'][0]['secret'] = 'NOT_STORED'
        with self.assertRaises(services.FactoryError) as e:
            services.release_env(self.cfg, 'production')
        self.assertIn('NOT_STORED', str(e.exception))
        self.assertNotIn(VALUE, str(e.exception))

    def test_an_agent_environment_holds_no_service_secret_name(self):
        self.cfg['agent_env'] = ['AWS_PROD_KEY', 'DB_STAGING_URL', 'SOME_OTHER_VAR']
        self.cfg['tokens']['builder'] = 'T24_BUILDER_TOKEN'
        self.cfg['accounts']['builder'] = 'bot-build'
        with mock.patch.dict(
            os.environ, {'AWS_PROD_KEY': VALUE, 'DB_STAGING_URL': STAGING_VALUE, 'T24_BUILDER_TOKEN': 'tok'}
        ):
            env = agents.role_env(self.cfg, 'builder')
        self.assertEqual(sorted(set(env) & {'AWS_PROD_KEY', 'DB_STAGING_URL'}), [])
        self.assertNotIn(VALUE, json.dumps(env))
        self.assertIn('SOME_OTHER_VAR', env)  # other allowlisted names still pass

    def test_set_up_prints_the_one_command_to_store_a_secret_and_never_asks_for_it(self):
        _, root = repo_with_origin()
        lines = []
        answers = dict(wizard_answers(), services='aws|hosting|production|AWS_PROD_KEY')
        cfgdir = root / '.factory'
        cfgdir.mkdir()
        (cfgdir / 'config.json').write_text(json.dumps({'secret_store_cmd': 'store-secret --name {name}'}))
        wizard.run(root, out=lines.append, answers=answers, env={}, gh=(FakeGitHub(), FakeGitHub()))
        text = '\n'.join(lines)
        self.assertIn('store-secret --name AWS_PROD_KEY', text)
        self.assertIn('in your own terminal', text)


def wizard_answers():
    return {
        'repo': 'acme/widgets',
        'builder_model': 'claude',
        'reviewer_model': 'gpt',
        'builder': 'acme-builder',
        'reviewer': 'acme-reviewer',
        'merger': 'acme-lander',
        'runner': 'acme-runner',
        'owners': 'the-owner',
        'logins_in': 'config',
        'write': 'y',
        'doctor': 'n',
    }


if __name__ == '__main__':
    unittest.main()
