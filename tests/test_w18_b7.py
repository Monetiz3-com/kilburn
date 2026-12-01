"""Each attack goes through the entry a person or the loop uses (the machine pass) and fails when
its guarded line is removed."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import health
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob
from sfk.common import merge_halt_file


class W189TheHaltFileIsReadOnce(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def attempt(self, make):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        for ctx in ('factory/scan', 'factory/test'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        halt = merge_halt_file(self.p.root)
        halt.parent.mkdir(parents=True, exist_ok=True)
        make(halt)
        for _ in range(3):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertNotIn('T1', self.p.landed())  # nothing lands under a halt, whatever the marker holds
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('merge_job_halted', health.readings(self.p.root)['failing'])  # and health says the same
        from sfk import decisions

        titles = [x['title'] for x in decisions.halt_items(self.p.root, {})]
        self.assertIn('Landing is stopped', titles)  # and the page offers the way to start it again
        return halt

    def test_an_empty_halt_file_stops_the_machine_pass(self):
        self.attempt(lambda h: h.write_text(''))

    def test_a_bare_newline_stops_the_machine_pass(self):
        self.attempt(lambda h: h.write_text('\n'))

    def test_a_folder_at_the_halt_path_stops_the_pass_and_crashes_nothing(self):
        halt = self.attempt(lambda h: (h.mkdir(), (h / 'x').write_text('y')))
        import factory

        from sfk.common import merge_halted

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.p.root)}):
            self.assertEqual(factory.main(['merge-job', '--clear']), 0)  # the lift removes a folder too
        self.assertFalse(os.path.lexists(halt))
        self.assertEqual(merge_halted(self.p.root), '')

    def test_a_link_that_leads_nowhere_at_the_halt_path_stops_the_pass(self):
        self.attempt(lambda h: h.symlink_to(h.parent / 'nowhere'))  # present, and cannot be read


class W1812ASecretInThePullRequestTitle(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def land(self, title):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        pr['title'] = title
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        for _ in range(3):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        return pr

    def test_a_token_in_the_title_is_refused_before_it_becomes_the_commit_subject_on_main(self):
        pr = self.land('Add the export, key ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8')
        self.assertNotIn('T1', self.p.landed())
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('title', self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['description'])

    def test_a_plain_title_still_lands(self):
        self.land('Add the export')
        self.assertIn('T1', self.p.landed())


class W1813TheAdviceOnAConflictIsNotAHaltingCommand(unittest.TestCase):
    def test_the_refusal_names_a_command_the_hook_lets_an_agent_run(self):
        import re

        from test_hook import Ctx, bash

        from sfk import hook

        p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        p.main_commit('base', {'src/feature.txt': 'a\n'})
        pr = p.pr('T1', {'src/feature.txt': 'pr\n'})
        p.main_commit('moved', {'src/feature.txt': 'main\n'})
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            p.run()
        said = p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['description']
        advice = re.findall(r'`([^`]+)`', said)
        self.assertEqual(advice, ['git merge origin/main'], said)
        for cmd in advice + ['git push origin task/T1']:  # the merge, then the plain push that carries it
            c = Ctx()  # a fresh context each: a block would halt the next
            self.assertEqual(hook.decide(bash(cmd), c.ctx)['decision'], 'allow', cmd)
        c = Ctx()
        self.assertEqual(hook.decide(bash('git push --force-with-lease'), c.ctx)['decision'], 'stop')  # still barred


class W1814TheCardsRiskLabelAppliesToItsSpec(unittest.TestCase):
    def test_a_security_card_whose_spec_manifest_omits_risk_does_not_land_on_one_look(self):
        from test_mergejob import manifest

        from sfk.common import DEFAULTS

        p = Project({'risk_policy': DEFAULTS['risk_policy']}, files=FEATURE)
        p.gh.add_issue(5, 'Do it', labels=('factory', 'risk/security'), title='Risky')
        spec = dict(manifest('5', ['src/**'], 'sh tests/acceptance/5/test_a.sh'))  # no risk listed
        full = '# 5\n\n## Who can use it\nOwners.\n\n## What could go wrong\nNothing.\n\n## How it is undone\nRevert.\n'
        files = {'tests/acceptance/5/test_a.sh': 'test -f src/t5\n', 'docs/tasks/5/contract.md': full}
        pr = p.pr('5.s', dict(spec, **files))
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            p.run()
            p.gh.review(pr, 'bot-review', 'APPROVED')  # one look
            lines, _ = p.run()
        self.assertEqual(p.gh.merges, [], lines)
        self.assertIn('waiting for approvals', lines[0])


class W1816AShellTestMayRunTheBuildButNotReadIt(unittest.TestCase):
    def verdict(self, script):
        from test_mergejob import manifest

        p = Project()
        spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh'))
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': script}))
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            return p.run()[0][0]

    def test_a_shell_test_that_greps_the_source_it_judges_is_refused(self):
        for script in (
            "test -f src/export.py && grep -q 'def export_rows' src/export.py\n",
            'cat src/export.py | grep -q export_rows\n',
            'test "$(sed -n 1p src/export.py)" = x\n',
            'grep -r export_rows src\n',
            'out=$(cat src/export.py)\n',
            "test -f src/export.py && grep -q 'def export_rows' 'sr''c/export.py'\n",
            "test -f src/export.py && grep -q 'def export_rows' sr\\c/export.py\n",
            "test -f src/export.py && cd 'sr''c' && grep -q 'def export_rows' export.py\n",
            'test -f src/export.py && cd "s"rc && grep -q \'def export_rows\' export.py\n',
            "test -f src/export.py && (cd sr\\c && grep -q 'def export_rows' export.py)\n",
            "test -f src/export.py && cd s?c && grep -q 'def export_rows' export.py\n",
            'D=src; cd "$D" && grep -q export_rows export.py\n',
            'cd .. && grep -rq export_rows src\n',
            'F=src/export.py; [ -f "$F" ] && grep -q \'def export_rows\' "$F"\n',
            "grep -rq --exclude-dir=tests 'def export_rows' .\n",
            "test -f src/export.py && grep -q 'def export_rows' s*/export.py\n",
            'while read l; do :; done < src/export.py\n',
            'python3 -c \'print(open("src/export.py").read())\'\n',
        ):
            with self.subTest(script=script):
                self.assertIn('imports or reads code under the paths of task T5', self.verdict(script))

    def test_a_shell_test_that_runs_the_build_or_asks_if_it_exists_goes_on(self):
        for script in (
            'test -f src/export.py\n',
            'sh src/export.sh | grep -q rows\n',
            'out=$(python3 src/export.py x)\n',
            './src/bin/tool --rows\n',
        ):
            with self.subTest(script=script):
                self.assertNotIn('imports or reads code', self.verdict(script))


class W1817ASpecMustNameTheWaveTaskItsCardServes(unittest.TestCase):
    def verdict(self, **named):
        from test_mergejob import manifest

        from sfk import queue

        p = Project(files=FEATURE)
        task = {'key': 'wave-1/export', 'goal': 'Export', 'acceptance': ['rows'], 'paths': ['src/**']}
        p.gh.add_issue(5, queue.card_body(task), labels=('factory',), title='Export', author='bot-merge')
        files = manifest('5', ['src/**'], 'sh tests/acceptance/5/test_a.sh')
        files['docs/tasks/5/task.json'] = dict(files['docs/tasks/5/task.json'], **named)
        p.pr('5.s', dict(files, **{'tests/acceptance/5/test_a.sh': 'test -f src/t5\n'}))
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            return p.run()[0][0]

    def test_a_spec_manifest_without_wave_task_is_refused(self):
        self.assertIn('"wave_task": "wave-1/export"', self.verdict())

    def test_a_spec_manifest_naming_another_wave_task_is_refused(self):
        self.assertIn('"wave_task": "wave-1/export"', self.verdict(wave_task='wave-1/other'))

    def test_a_spec_manifest_naming_its_wave_task_goes_on(self):
        self.assertNotIn('wave_task', self.verdict(wave_task='wave-1/export'))

    def test_a_recut_that_drops_the_wave_task_is_refused(self):
        from test_mergejob import manifest

        from sfk import queue

        p = Project(files=FEATURE)
        task = {'key': 'wave-1/export', 'goal': 'Export', 'acceptance': ['rows'], 'paths': ['src/**']}
        p.gh.add_issue(5, queue.card_body(task), labels=('factory',), title='Export', author='bot-merge')
        landed = manifest('5', ['src/**'], 'sh tests/acceptance/5/test_a.sh')
        landed['docs/tasks/5/task.json'] = dict(landed['docs/tasks/5/task.json'], wave_task='wave-1/export')
        p.main_commit('Spec.\n\nTask: 5.s', dict(landed, **{'tests/acceptance/5/test_a.sh': 'test -f src/t5\n'}))
        narrower = manifest('5', ['src/export/**'], 'sh tests/acceptance/5/test_a.sh')  # no wave_task
        p.pr('5.r', narrower)
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            line = p.run()[0][0]
        self.assertIn('"wave_task": "wave-1/export"', line)


class W1836OneGateTimeLimit(unittest.TestCase):
    def test_a_hidden_check_gets_the_same_limit_as_the_accept_command(self):
        from pathlib import Path
        from tempfile import mkdtemp

        from repo_helpers import manifest

        base = Path(mkdtemp()) / 'hidden'
        (base / 'T2').mkdir(parents=True)
        (base / 'T2' / 'slow.sh').write_text('sleep 2\n')  # more than the raw limit, less than twice the measured time
        p = Project(
            {
                'test_cmd': 'true',
                'test_timeout_minutes': 0.02,
                'gate_measured_seconds': 60,
                'hidden_checks_dir': str(base),
            },
            files=FEATURE,
        )
        p.main_commit('T2', manifest('T2', ['src/**'], 'sleep 2'))
        p.pr('T2', {'src/t2.txt': 'x'})
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            line = p.run()[0][0]
        self.assertNotIn('did not run', line)  # the accept command takes the same 2 s under the extended limit
        self.assertNotIn('hidden check', line)


class W1844TheToolsOwnFolderVariableIsTheRunsOwn(unittest.TestCase):
    def test_codex_home_is_the_runs_own_folder_and_never_the_owners(self):
        import json
        from pathlib import Path
        from tempfile import mkdtemp

        from fake import CFG
        from sfk import agents

        tmp = Path(mkdtemp())
        cfg = json.loads(json.dumps(CFG))
        probe = ['sh', '-c', 'echo "[$CODEX_HOME][$OTHER_VAR]" > got.txt']
        cfg['models']['primary'] = {'family': 'claude', 'runtime': 'claude-code', 'command': probe}
        cfg['models']['secondary'] = {'family': 'gpt', 'runtime': 'codex', 'command': probe}
        # the builder runs on the side the jobs setting gives it, and only a Codex side gets CODEX_HOME: the run's own
        for side, want in (('secondary', '/signin/signin]'), ('primary', '[]')):
            cfg['jobs']['builder']['side'] = side
            with mock.patch.dict(
                os.environ, {'FACTORY_BUILDER_TOKEN': 'b', 'CODEX_HOME': '/owner/codex', 'OTHER_VAR': 'x'}
            ):
                ok, _ = agents.launch(cfg, 'builder', 'go', tmp, tmp / 'logs')
            self.assertTrue(ok)
            got = (tmp / 'got.txt').read_text().strip()
            self.assertIn(want, got.replace('][', ']', 1) if side == 'primary' else got, side)
            self.assertNotIn('/owner/codex', got, side)
            self.assertTrue(got.endswith('[]'), side)  # OTHER_VAR is still not passed


class W1873AFailedGradeNeverPostsLiveText(unittest.TestCase):
    HOSTILE = ('src/rep```x @everyone [x](http://e.vil)/f.py', 'src/a`b`c/~~~/<img src=x onerror=1>/@octocat/f.py')

    def comment_of(self, hostile):
        import shlex

        p = Project({'test_cmd': 'echo %s; exit 1' % shlex.quote(hostile), 'page_issue': 7}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):
            p.run()
        (body,) = [c['body'] for c in p.gh.comments(pr['number']) if 'grader failed' in (c.get('body') or '')]
        return body

    def test_a_task_change_with_hostile_names_in_the_log_gets_a_comment_that_says_nothing_live(self):
        for hostile in self.HOSTILE:
            with self.subTest(hostile=hostile):
                body = self.comment_of(hostile)
                self.assertEqual(body.count('```'), 2, body)  # the one block, opened and closed by the job
                for live in ('@everyone', '@octocat'):
                    self.assertNotIn(live, body.replace('@\u200b', ''), live)
                self.assertNotRegex(body, r'(?<!\\)(\[x\]\(http|<img)')  # no link and no tag: each is backslash-escaped

    def test_every_other_place_that_posts_a_name_from_a_change_says_it_safely(self):
        from monitoring import monitor

        from fake import CFG
        from sfk import runner, selfreport

        wicked = 'src/rep```x @everyone [x](http://e.vil)/f.py'
        p = Project({'test_cmd': 'true'}, files=FEATURE)
        p.gh.add_issue(5, 'card', labels=('factory',), title='Card')
        runner.record_error(p.gh, p.cfg(), p.root, p.gh.issue(5), RuntimeError(wicked))  # the step error comment
        monitor.alert(p.gh, dict(CFG, alert_issue=5), [{'rule': 'x', 'source': wicked, 'excerpt': wicked}])
        selfreport.open_card(p.gh, p.cfg(), 'k1', 'Title', wicked, ['it works'], [wicked])  # the urgent card's body
        posted = ' '.join(str(c.get('body')) for c in p.gh.comments(5))
        posted += ' '.join(str(i.get('body')) for i in p.gh.issues_.values() if i['number'] != 5)
        posted = '\n'.join(x for x in posted.split('\n') if not x.startswith('Paths it may change'))  # a code span
        self.assertIn(
            "src/rep'''x", ' '.join(str(i.get('body')) for i in p.gh.issues_.values())
        )  # its span stays whole
        for live in ('@everyone', '```x'):
            self.assertNotIn(live, posted.replace('@\u200b', ''), live)
        self.assertNotRegex(posted, r'(?<!\\)\[x\]\(http')
