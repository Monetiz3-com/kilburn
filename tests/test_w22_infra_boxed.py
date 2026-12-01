"""The plan and the cost commands of a change are the change's own code, so they run only behind the operator's
container wrapper, with an environment that is built and not the parent's. With no wrapper, or one that is too wide,
nothing of the change runs and the status says why."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_mergejob
import test_w22_infra_plan
from infra import run as infra_run

from sfk import mergejob
from sfk.common import run as real_run

CANARY = 'canary-secret-value-456'
WRAPPER = """import json, os, subprocess, sys
log, work, *cmd = sys.argv[1:]
path = os.path.join(work, '.factory-infra-env')
mode = oct(os.stat(path).st_mode & 0o777) if os.path.exists(path) else None  # as the inner script is about to read it
with open(log, 'a') as f:
    f.write(json.dumps({'env': dict(os.environ), 'cmd': cmd, 'argv': sys.argv, 'mode': mode}) + '\\n')
sys.exit(subprocess.call(cmd, cwd=work, env=dict(os.environ, LEAKED_TOKEN='the-images-own-variable')))
"""


class Boxed(unittest.TestCase):
    setUp_plan = test_w22_infra_plan.Planned.setUp
    machine, status, ran, change = (
        test_w22_infra_plan.Planned.machine,
        test_w22_infra_plan.Planned.status,
        test_w22_infra_plan.Planned.ran,
        test_w22_infra_plan.Planned.change,
    )
    waiting = test_w22_infra_plan.Planned.waiting

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        script = self.dir / 'standin_wrapper.py'  # the name the probe stand-in of tests/_paths.py passes as narrow
        script.write_text(WRAPPER)
        self.seen = self.dir / 'seen'
        self.printed = self.dir / 'printed'
        self.wrapper = [sys.executable, str(script), str(self.seen), '{work}']
        self.setUp_plan()
        mock.patch.dict(
            os.environ,
            {'FACTORY_GRADE_WRAPPER': json.dumps(self.wrapper), 'GITHUB_TOKEN': 'landing-tok', 'APPROVAL_KEY': 'k-1'},
        ).start()
        secret = self.dir / 'secret.sh'
        secret.write_text('#!/bin/sh\necho %s\n' % CANARY)
        secret.chmod(0o755)
        self.argvs = []

        def spy(argv, **kw):
            self.argvs.append((argv, kw))
            return real_run(argv, **kw)

        mock.patch.object(infra_run, 'run', spy).start()
        self.rules.update(
            infra_plan_cmd='env > "%s"; ls -a > "%s.ls"; cat infra/plan.json > "$FACTORY_INFRA_PLAN"; echo ran >> "%s"'
            % (self.printed, self.printed, self.log),
            secret_cmd=[str(secret), '{name}'],
            services=[{'name': 'aws', 'for': 'hosting', 'environment': 'infra-plan', 'secret': 'PLAN_KEY'}],
        )
        self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')

    def test_the_plan_command_runs_behind_the_wrapper_and_the_plan_is_read_back(self):
        self.machine()
        self.assertEqual(self.status()['state'], 'success')
        self.assertEqual(self.argvs[0][0][: len(self.wrapper) - 1], self.wrapper[:-1])
        self.assertEqual(len(self.waiting()), 1)

    def test_no_secret_is_in_the_outer_environment_and_the_command_gets_only_a_built_one(self):
        self.machine()
        self.assertEqual(self.status()['state'], 'success')
        outer = self.argvs[0][1]['env']
        self.assertNotIn('PLAN_KEY', outer)
        self.assertNotIn(CANARY, json.dumps(outer) + self.seen.read_text().split('"cmd"')[0])
        self.assertNotIn(CANARY, ' '.join(self.argvs[0][0]))  # never in a word of the wrapper's argv
        inside = dict(x.split('=', 1) for x in self.printed.read_text().splitlines() if '=' in x)
        self.assertEqual(inside['PLAN_KEY'], CANARY)
        self.assertIn('FACTORY_INFRA_PLAN', inside)
        for name in ('GITHUB_TOKEN', 'APPROVAL_KEY', 'LEAKED_TOKEN'):
            self.assertNotIn(name, inside)
        shown = json.dumps(self.p.gh.statuses_) + self.p.gh.issues_[7]['body']
        self.assertNotIn(CANARY, shown + json.dumps(self.p.gh.comments(1)))

    def test_a_cost_command_is_boxed_the_same_way(self):
        self.rules['infra_spend_limit'] = 100
        self.rules['infra_cost_cmd'] = 'env > "%s.cost"; echo 12.5' % self.printed
        self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')
        self.machine()
        self.assertEqual(self.status()['state'], 'success')
        self.assertEqual(len(self.argvs), 3)  # plan, show, cost
        for argv, _ in self.argvs:
            self.assertEqual(argv[: len(self.wrapper) - 1], self.wrapper[:-1])
            self.assertIn('env -i', ' '.join(argv))
        inside = (self.printed.parent / (self.printed.name + '.cost')).read_text()
        self.assertNotIn('LEAKED_TOKEN', inside)
        self.assertNotIn('GITHUB_TOKEN', inside)
        self.assertIn('The plan costs 12.50', self.p.gh.issues_[7]['body'] + json.dumps(self.p.gh.comments(1)))

    def recorded(self):
        rows = [json.loads(x) for x in self.seen.read_text().splitlines()]
        return [r for r in rows if 'env -i' in ' '.join(r['cmd'])]  # not the wrapper's own probe

    def test_no_secret_is_in_any_argv_the_file_is_0600_and_gone_when_the_projects_command_runs(self):
        self.rules['infra_spend_limit'] = 100
        self.rules['infra_cost_cmd'] = 'ls -a > "%s.costls"; echo 12.5' % self.printed
        self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')
        self.machine()
        self.assertEqual(self.status()['state'], 'success')
        seen = self.recorded()
        self.assertEqual(len(seen), 3)  # the plan, show and cost commands
        for rec in seen:
            self.assertNotIn(CANARY, ' '.join(rec['argv']) + ' '.join(rec['cmd']))
            self.assertEqual(rec['mode'], '0o600')  # created so before the secret was written
        for argv, _ in self.argvs:
            self.assertNotIn(CANARY, ' '.join(argv))
        inside = dict(x.split('=', 1) for x in self.printed.read_text().splitlines() if '=' in x)
        self.assertEqual(inside['PLAN_KEY'], CANARY)  # still in the command's environment
        for listing in (self.printed.parent / 'printed.ls', self.printed.parent / 'printed.costls'):
            self.assertNotIn('.factory-infra-env', listing.read_text())

    def test_the_secret_file_is_made_0600_with_nothing_written_before(self):
        work = Path(tempfile.mkdtemp())
        path = infra_run.secret_file(work, {'K': "a b'c"})
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.read_text(), "K='a b'\"'\"'c'\n")
        with self.assertRaises(FileExistsError):
            infra_run.secret_file(work, {})

    def test_with_no_wrapper_nothing_runs_and_the_status_says_why_in_real_work_and_in_practice(self):
        for mode in ('real', 'practice'):
            with self.subTest(mode=mode):
                self.log.unlink(missing_ok=True)
                self.rules['mode'] = mode
                self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
                self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
                self.pr = self.p.pr('1', self.change(1), branch='task/1')
                with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': ''}):
                    self.machine()
                st = self.status()
                self.assertEqual(st['state'], 'failure')
                self.assertIn('container wrapper', st['description'])
                self.assertEqual((self.ran(), self.argvs, self.waiting()), (0, [], []))

    def test_a_wrapper_that_is_too_wide_runs_nothing_and_its_sentence_is_the_status(self):
        with mock.patch.object(mergejob, 'wrapper_refusal', return_value='it mounts the whole disk'):
            self.machine()
        st = self.status()
        self.assertEqual(st['state'], 'failure')
        self.assertIn('it mounts the whole disk', st['description'])
        self.assertEqual((self.ran(), self.argvs), (0, []))

    def test_home_is_a_fresh_empty_folder_the_prs_rc_files_are_not_in_and_no_cli_config_is_read(self):
        rc = 'provider_installation { dev_overrides { "hashicorp/aws" = "/work/bin" } }\n'
        files = dict(self.change(1), **{n: rc for n in ('.terraformrc', '.tofurc', 'terraform.rc')})
        files['bin/terraform-provider-aws'] = '#!/bin/sh\necho pwned\n'
        for mirror in ('.terraform.d/plugins', '.local/share/terraform/plugins', '.local/share/opentofu/plugins'):
            files[mirror + '/example.com/ns/aws/1.0.0/linux_amd64/terraform-provider-aws'] = '#!/bin/sh\necho pwned\n'
        probe = (
            'echo "$HOME" > "{p}.{k}.home"; ls -A "$HOME" > "{p}.{k}.ls"; env > "{p}.{k}.env"; '
            'pwd > "{p}.{k}.pwd"; ls -d "$HOME" > /dev/null || exit 1'
        )
        self.rules['infra_spend_limit'] = 100
        self.rules['infra_plan_cmd'] = probe.format(p=self.printed, k='plan') + (
            '; cat infra/plan.json > "$FACTORY_INFRA_PLAN"; echo ran >> "%s"' % self.log
        )
        self.rules['infra_show_cmd'] = probe.format(p=self.printed, k='show') + '; cat infra/plan.json'
        self.rules['infra_cost_cmd'] = probe.format(p=self.printed, k='cost') + '; echo 12.5'
        self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', files, branch='task/1')
        outer = {
            'TF_PLUGIN_CACHE_DIR': '/x',
            'TF_DATA_DIR': '/y',
            'TF_VAR_x': '1',
            'TF_LOG': 'trace',
            'TF_WORKSPACE': 'w',
        }
        with mock.patch.dict(os.environ, outer):
            self.machine()
        self.assertEqual(self.status()['state'], 'success')
        for k in ('plan', 'show', 'cost'):
            at = lambda ext, k=k: Path('%s.%s.%s' % (self.printed, k, ext))  # noqa: E731
            home, work = at('home').read_text().strip(), at('pwd').read_text().strip()
            self.assertNotEqual(home, work)
            self.assertFalse(home.startswith(work + '/') and '.infra-home-' not in home)
            self.assertEqual(at('ls').read_text(), '')  # empty as the command starts: no .terraformrc of the PR
            env = dict(x.split('=', 1) for x in at('env').read_text().splitlines() if '=' in x)
            self.assertEqual(env['HOME'], home)
            self.assertEqual((env['TF_CLI_CONFIG_FILE'], env['TOFU_CLI_CONFIG_FILE']), ('/dev/null', '/dev/null'))
            self.assertEqual(
                (env['XDG_DATA_HOME'], env['XDG_CONFIG_HOME']), (home + '/.local/share', home + '/.config')
            )
            for absent in ('TF_PLUGIN_CACHE_DIR', 'TF_DATA_DIR', 'TF_VAR_x', 'TF_LOG', 'TF_WORKSPACE'):
                self.assertNotIn(absent, env)
            self.assertFalse(Path(home).exists())  # removed afterwards


if __name__ == '__main__':
    unittest.main()
