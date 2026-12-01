"""`factory doctor` for an infrastructure secret that is missing: it prints the one command that stores it, in the
owner's own terminal, and never asks for the value. A secret store stand-in on the machine; no provider, no network."""

import copy
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import rolewords

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG
from sfk import services

CANARY = 'canary-token-value-0451'


def store(body):
    p = Path(tempfile.mkdtemp()) / 'store.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


class InfraDoctor(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        # the store holds one secret, the plan role's; the apply role's is missing
        self.cfg['secret_cmd'] = [store('case "$1" in CF_PLAN) echo %s;; *) exit 1;; esac' % CANARY), '{name}']
        row = {'for': 'dns'}
        self.cfg['services'] = [
            dict(row, name='cloudflare plan', environment='infra-plan', secret='CF_PLAN'),
            dict(row, name='cloudflare apply', environment='infra-apply', secret='CF_APPLY'),
        ]
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def doctor(self):
        lines = []
        with mock.patch('builtins.input', side_effect=AssertionError('doctor asked for something')):
            bad = services.doctor(self.cfg, lines.append)
        return bad, '\n'.join(lines)

    def test_a_missing_infra_secret_prints_the_store_command_for_that_name(self):
        bad, text = self.doctor()
        self.assertEqual(bad, 1)
        self.assertIn('The secret for the service cloudflare apply (infra-apply) is missing (CF_APPLY)', text)
        self.assertIn(rolewords.store_command('CF_APPLY'), text)
        self.assertIn('--name factory/CF_APPLY', text)
        self.assertNotIn('CF_PLAN', text.split('missing')[1])  # the one that is stored is not mentioned again

    def test_the_command_reads_the_value_in_the_owners_terminal_and_the_factory_asks_for_none(self):
        _, text = self.doctor()  # input() raises if doctor reads anything
        self.assertIn('in your own terminal, not in a chat', text)
        self.assertIn('read -rs', rolewords.store_command('X'))  # the value is typed silently, there
        self.assertIn(
            'file:///dev/stdin', rolewords.store_command('X')
        )  # and goes to the store, not into a command's text
        for ask in ('paste', 'send me', 'enter the value', 'type the value here', 'reply with'):
            self.assertNotIn(ask, text.lower())

    def test_a_value_is_never_printed_and_a_present_secret_is_only_found(self):
        _, text = self.doctor()
        self.assertNotIn(CANARY, text)
        self.assertIn('cloudflare plan (infra-plan): secret found', text.replace('info    ', ''))

    def test_a_service_that_is_not_infrastructure_keeps_its_own_words(self):
        self.cfg['services'][1]['environment'] = 'production'
        _, text = self.doctor()
        self.assertIn('Store it in your own terminal with your secret store, then run doctor again', text)
        self.assertNotIn('create-secret', text)

    def test_a_name_with_a_quote_or_a_second_command_never_reaches_the_command(self):
        for name in ("X'; rm -rf ~; echo '", 'A B', 'a$(id)', '', None):
            with self.subTest(name):
                said = rolewords.store_command(name)
                self.assertIn('--name factory/NAME ', said)
                self.assertNotIn('rm -rf', said)
                self.assertNotIn('$(', said.replace('"$v"', ''))
        self.assertIn('--name factory/CF_APPLY ', rolewords.store_command('CF_APPLY'))

    def test_the_command_cannot_carry_a_value_or_a_second_command_in_through_a_name(self):
        self.cfg['services'][1]['secret'] = 'CF_APPLY; rm -rf x'  # a name that is not a name is refused before this
        self.assertIsNotNone(services.name_problem('CF_APPLY; rm -rf x'))


if __name__ == '__main__':
    unittest.main()
