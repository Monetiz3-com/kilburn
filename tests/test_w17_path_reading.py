"""W17 48: the hook and the merge job read a path setting the same way (a leading `./`, a comma in a path)."""

import os
import tempfile
import unittest
from unittest import mock

import fake  # noqa: F401  (puts scripts/ on the import path)
from sfk import agents, hook, mergejob
from sfk.common import DEFAULTS, SettingsRefused


class OneReadingOfAPathSetting(unittest.TestCase):
    def test_a_leading_dot_slash_means_the_same_to_the_hook_and_the_merge_job(self):
        for glob, path in (('./tests/acceptance/', 'tests/acceptance/T1/test_a.py'), ('./src/**', 'src/a/b.py')):
            with self.subTest(glob=glob):
                self.assertTrue(hook.matches(path, [glob]))
                self.assertTrue(mergejob.matches(path, [glob]))  # the machine must not land what the hook refuses

    def test_a_path_with_a_line_break_or_other_control_character_is_refused_at_the_manifest(self):
        from sfk import tasks

        for bad in ('src/a\nb/**', 'src/a\rb', 'src/a\x00b', 'src/a\tb'):
            with self.subTest(bad=repr(bad)):
                m = {'id': 'T1', 'kind': 'behaviour', 'paths': [bad], 'accept': 'x'}
                self.assertTrue(any('control character' in x for x in tasks.manifest_problems(m)), bad)

    def test_a_path_with_a_comma_reaches_the_hook_whole(self):
        task = {'paths': ['src/a,b/**', 'docs/x.md'], 'accept_paths': ['tests/acceptance/a,b/']}
        with mock.patch.dict(os.environ, {'FACTORY_TASK_PATHS': '', 'FACTORY_ACCEPT_PATHS': ''}):
            env = agents.safety_env(fake.CFG, 'builder', '/w', '/r', tempfile.mkdtemp(), task=task)
        got = hook.context(env)
        self.assertEqual(got['task_paths'], ['src/a,b/**', 'docs/x.md'])
        self.assertEqual(got['accept_paths'], ['tests/acceptance/a,b/'])


class TheRiskLabelsComeFromMain(unittest.TestCase):
    """W17 49: the merge job reads `risk_labels`, so the list is main's, never the local file's."""

    def test_a_local_empty_list_does_not_make_the_machine_count_no_label_as_risky(self):
        from repo_helpers import Project

        p = Project()
        local = dict(p.cfg(), risk_labels=[])
        got = mergejob.rules_config(p.root, 'origin/main', local)
        self.assertEqual(got['risk_labels'], DEFAULTS['risk_labels'])

    def test_through_the_pass_a_local_empty_list_does_not_let_a_risky_change_land_without_approvals(self):
        import json

        from repo_helpers import Project, manifest

        p = Project({'risk_policy': DEFAULTS['risk_policy']})
        p.gh.add_issue(1, 'a card that touches money', labels=('risk/spend',), title='Pay')
        p.pr('1.s', manifest('1', ['src/**'], 'true'))  # the spec of a card that carries a risk label
        local = p.root / '.factory' / 'config.json'
        text = json.loads(local.read_text()) if local.exists() else {}
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(json.dumps(dict(text, risk_labels=[])))
        out = p.run()[0][0]
        self.assertIn(
            'task-lint', out
        )  # the card's label makes its spec a risky one (full contract), whatever the local file says
        self.assertEqual(p.gh.merges, [])

    def test_a_list_on_main_that_is_not_a_list_of_text_is_refused(self):
        from repo_helpers import Project

        p = Project({'risk_labels': 'risk/security'})
        with self.assertRaises(SettingsRefused) as e:
            mergejob.rules_config(p.root, 'origin/main', p.cfg())
        self.assertIn('risk_labels must be a list', str(e.exception))


class OneTokenVariableRule(unittest.TestCase):
    """W17 51: the hook, the classifier and the reviewer's scan read a token variable by one word list and one shape,
    each spelling (`$NAME`, `${NAME}`, `os.environ['NAME']`, `os.environ.get("NAME")`) the same."""

    CMDS = (
        'echo $DB_PASSWD',
        'echo ${MY_APIKEY}',
        'echo $MY_API_KEY',
        'python3 -c "import os; print(os.getenv(\'API_KEY\'))"',
        'node -e "console.log(process.env.API_KEY)"',
        'ruby -e "puts ENV[\'DB_PASSWD\']"',
        'python3 -c "import os; print(os.environ[\'DB_PASSWD\'])"',
        'python3 -c "import os; print(os.environ.get(\'MY_APIKEY\'))"',
        'python3 -c \'import os; print(os.environ["GH_TOKEN"])\'',
    )

    def test_every_spelling_is_refused_by_all_three(self):
        from monitoring import review
        from test_hook import Ctx, bash

        from sfk import classifier

        for cmd in self.CMDS:
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), Ctx().ctx)['decision'], 'block', 'hook')
                self.assertEqual(classifier.rules(bash(cmd))[0], 'block', 'classifier')
                self.assertIn('secret', review.features(cmd), 'review')

    def test_a_word_that_only_looks_like_one_is_still_allowed(self):
        from test_hook import Ctx, bash

        from sfk import classifier

        for cmd in ('echo $HOME', 'python3 -c "import os; print(os.environ[\'HOME\'])"', 'echo $PATH_TO_X'):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), Ctx().ctx)['decision'], 'allow', cmd)
                self.assertEqual(classifier.rules(bash(cmd))[0], 'allow', cmd)


class RunnerAndMachineAskTheSameReviewers(unittest.TestCase):
    """W17 69: a card whose label the table gives to the owner needs the owner, not a second reviewer account."""

    def need(self, label, **cfg):
        from sfk import flow

        f = {'risky': True, 'card_risk': [label], 'manifest_risk': [label], 'task': 'x'}
        return flow.review_need(f, dict(fake.CFG, risk_policy=DEFAULTS['risk_policy'], **cfg), False)

    def test_a_spend_card_needs_the_owner_and_one_reviewer_as_the_table_says(self):
        need, owner = self.need('spend')
        self.assertEqual(need, [fake.CFG['accounts']['reviewer'].lower()])
        self.assertTrue(owner)

    def test_a_security_card_still_needs_both_reviewer_accounts(self):
        need, owner = self.need('security')
        self.assertEqual(need, [fake.CFG['accounts']['reviewer'].lower(), fake.CFG['accounts']['reviewer2'].lower()])


class TheRunnerStepAsksWhatTheTableGives(unittest.TestCase):
    """W17 69, through runner.tick: the second reviewer account is run only for a card whose rule is `two`."""

    def ran(self, label):
        import copy
        import tempfile
        from pathlib import Path

        from test_runner import CARD, World, no_gate

        from sfk import flow, runner

        gh, cfg, root = fake.FakeGitHub(), copy.deepcopy(fake.CFG), Path(tempfile.mkdtemp())
        cfg['risk_policy'] = DEFAULTS['risk_policy']
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        gh.add_issue(1, CARD, labels=('factory', label))
        w = World(gh)
        for _ in range(14):
            runner.tick(gh, cfg, root, launch=w.launch, gate=no_gate)
            for sp in gh.prs_for_branch(flow.spec_branch(1)):  # a person merges the spec
                last = (gh.comments_[1] or [{}])[-1].get('body', '')
                if sp['state'] == 'open' and 'waiting for a person to merge PR #%d' % sp['number'] in last:
                    gh.merge(sp, 'a-person')
        return w.ran, '\n'.join(c['body'] for c in gh.comments_[1])

    def test_a_spend_card_waits_for_the_owner_and_runs_no_second_reviewer(self):
        ran, said = self.ran('risk/spend')
        self.assertNotIn('spec_reviewer2', ran)
        self.assertIn('needs an owner to approve', said)

    def test_a_security_card_runs_the_second_reviewer(self):
        self.assertIn('spec_reviewer2', self.ran('risk/security')[0])


class NoDeadTwins(unittest.TestCase):
    """W17 70: three functions nothing in `scripts/` called, each beside a live one of nearly the same name."""

    def test_the_three_are_gone_and_their_live_twins_remain(self):
        from sfk import adapters, approvals, common, sandbox

        self.assertFalse(hasattr(agents, 'runtime'))  # the live one is sandbox.runtime
        self.assertTrue(callable(sandbox.runtime))
        self.assertFalse(hasattr(approvals, 'review_counts'))
        self.assertFalse(hasattr(adapters.Adapter, 'alive'))  # the live one is common.alive
        self.assertTrue(callable(common.alive))


if __name__ == '__main__':
    unittest.main()
