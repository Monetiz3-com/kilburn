"""W14 AD22: adopt writes what it says through the settings pull request, its file holds no timing that changes between
runs, and what the owner must know is on the page."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_page import commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page


class AdoptKeepsItsWord(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(
            CFG,
        )
        self.cfg['test_cmd'] = 'true'
        self.gh = FakeGitHub()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(self.root, 'src/app.py', 'x = 1\n', 1_700_000_000)
        commit(self.root, '.factory/config.json', json.dumps({'repo': 'acme/widgets'}), 1_700_000_100)

    def run_adopt(self, seconds, builder=None):
        times = iter(seconds)
        real = adopt.timed

        def timed(root, cfg, ref, cmd):
            r, _ = real(root, cfg, ref, cmd)
            return r, next(times)

        said = []
        with (
            mock.patch.object(adopt, 'timed', timed),
            mock.patch.object(adopt, 'must_keep', lambda *a: {'tests': [], 'note': ''}),
        ):
            adopt.run(self.root, self.cfg, self.gh, out=said.append, builder=builder)
        return said

    def test_the_file_is_the_same_on_two_runs_that_took_different_times(self):
        self.run_adopt([3.0, 4.0])
        first = (self.root / adopt.AS_IS).read_text()
        self.run_adopt([40.0, 90.0])
        self.assertEqual((self.root / adopt.AS_IS).read_text(), first)
        self.assertNotIn('seconds', first)

    def test_the_measured_time_goes_into_the_settings_pull_request(self):
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main']['.factory/config.json'] = json.dumps({'repo': 'acme/widgets'})
        said = self.run_adopt([3.0, 400.0], builder=builder)
        text = ' '.join(said)
        self.assertIn('settings pull request', text)
        self.assertEqual(len(builder.created_prs), 1)
        branch = builder.created_prs[0]['head']
        saved = json.loads(builder.pushed[branch]['.factory/config.json'])
        self.assertEqual(saved['gate_measured_seconds'], 400)
        self.assertNotIn('set gate_measured_seconds to', text)  # nothing claims a write that did not happen

    def test_without_a_way_to_open_it_adopt_does_not_claim_to_have_set_anything(self):
        text = ' '.join(self.run_adopt([3.0, 400.0]))
        self.assertIn('no builder account is named here', text)
        self.assertNotIn('set gate_measured_seconds', text)


class AdoptsFilesAreFormatted(AdoptKeepsItsWord):
    """AD3 (audit note): every file adopt writes goes through the project's formatter."""

    def formatter(self):
        script = self.root.parent / ('fmt-%s.py' % self.root.name)
        script.write_text(
            'import json, sys\nfor p in sys.argv[1:]:\n'
            '    d = json.load(open(p))\n    open(p, "w").write(json.dumps(d, indent=4, sort_keys=True) + "\\n")\n'
        )
        return 'python3 %s' % script

    def test_the_as_is_file_is_what_the_formatter_leaves_and_a_second_run_changes_nothing(self):
        self.cfg['format_cmd'] = self.formatter()
        self.run_adopt([3.0, 4.0])
        text = (self.root / adopt.AS_IS).read_text()
        self.assertIn('\n    "', text)  # the formatter's four-space indent, not adopt's own one
        self.assertNotIn('\n "', text)
        said = self.run_adopt([3.0, 4.0])
        self.assertIn('unchanged', ' '.join(said))

    def test_the_settings_pull_request_text_is_formatted_too(self):
        self.cfg['format_cmd'] = self.formatter()
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main']['.factory/config.json'] = json.dumps({'repo': 'acme/widgets'})
        self.run_adopt([3.0, 400.0], builder=builder)
        saved = builder.pushed[builder.created_prs[0]['head']]['.factory/config.json']
        self.assertIn('\n    "gate_measured_seconds"', saved)


class AdoptStartsTheServers(AdoptKeepsItsWord):
    def test_the_gate_is_timed_with_the_services_the_tests_need_running(self):
        flag = self.root.parent / ('flag-%s' % self.root.name)
        recipe = {'start': 'touch %s; exec sleep 300' % flag, 'ready': 'test -f %s' % flag, 'stop': 'rm -f %s' % flag}
        commit(self.root, '.factory/packs/team/servers/db.json', json.dumps(recipe), 1_700_000_200)
        self.cfg.update(
            test_cmd='test -f %s' % flag,  # passes only while the servers (the flag file) are up
            gate_servers=['db'],
        )
        with mock.patch.object(adopt, 'must_keep', lambda *a: {'tests': [], 'note': ''}):
            facts = adopt.as_is(self.root, self.cfg, self.gh)
        self.assertEqual([r['ok'] for r in facts['gate']['runs']], [True, True])
        self.assertFalse(flag.exists())  # and they were stopped again


class ThePageSaysWhatAdoptionFound(unittest.TestCase):
    def body(self, facts):
        tmp, root = repo_with_origin()
        commit(root, adopt.AS_IS, json.dumps(facts), 1_700_000_000)
        return page.unstable_gate(root, 'origin/main' if False else 'HEAD') + page.adopt_findings(root, 'HEAD')

    def test_an_unstable_gate_is_on_the_page(self):
        said = ' '.join(self.body({'gate': {'unstable': True}, 'landed': ['1']}))
        self.assertIn('passed once and failed once', said)

    def test_a_project_nothing_has_landed_in_says_so(self):
        said = ' '.join(self.body({'gate': {'unstable': False}, 'landed': []}))
        self.assertIn('Nothing has landed', said)

    def test_a_steady_gate_and_landed_work_say_nothing(self):
        self.assertEqual(self.body({'gate': {'unstable': False}, 'landed': ['1']}), [])


if __name__ == '__main__':
    unittest.main()
