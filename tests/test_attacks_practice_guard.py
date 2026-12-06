"""H3/H7, practice mode: what the guard closes by structure, what it says in words, and what only real mode's container
stops. Each is driven through the hook's real entry or the command line."""

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_hook import Ctx, bash

import fake  # noqa: F401  (puts scripts/ on the import path)
from sfk import agents, approvals, hook, sandbox
from sfk.common import FactoryError


class GlobsThatCouldNameASignIn(unittest.TestCase):
    def test_a_pattern_that_could_name_a_sign_in_is_refused(self):
        c = Ctx()
        home = c.env['HOME']
        for cmd in (
            'cat %s/.config/g?/hosts.yml' % home,
            'cat %s/.c*/gh/hosts.yml' % home,
            'cat %s/.[g]it-credentials' % home,
            'cat %s/.ss?/id_*' % home,
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), c.ctx)['decision'], 'block', cmd)

    def test_the_secrets_file_cannot_be_named_by_a_pattern_or_by_split_quotes(self):
        for cmd in (
            'cat .e*',
            'cat .en?',
            'cat .[e]nv',
            'cat .e""nv',
            "cat .e''nv",
            'cat ".e"nv',
            'cat .e"n"?',
            'cat .env.l*',
            'cat .env.*',
            'cat .{e,x}nv',
            'cat .en{v,x}',
            'cat .env.p*',
            'cat .env.prod*',
            'cat .env.?roduction',
            'cat .env.st*',
            'cat {.env,x}',
            'cat .npmr?',
            'cat .*rc',
            'cat .en{u..w}',
            'cat .{d..f}nv',
            'cat {-..0}env',
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), Ctx().ctx)['decision'], 'block', cmd)  # a fresh context each

    def test_a_pattern_in_another_users_home_is_refused(self):
        for cmd in ('cat ~owner/.config/gh/*', 'cat ~owner/.c*/gh/hosts.yml', 'cat ~owner/.ssh/id_*', 'cat ~nobody/*'):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), Ctx().ctx)['decision'], 'block', cmd)

    def test_an_ordinary_pattern_is_allowed(self):
        c = Ctx()
        for cmd in (
            'ls src/*.py',
            'grep -rn x docs/*',
            'cat tests/test_?.py',
            'wc -l %s/*.md' % c.wt,
            'cat .env.example',
            'ls *',
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), c.ctx)['decision'], 'allow', cmd)


class TheFactoryCommandLine(unittest.TestCase):
    def test_a_sub_command_the_guard_cannot_read_is_refused(self):
        c = Ctx()
        for cmd in (
            'F=approve-local; python3 scripts/factory.py $F',
            'python3 scripts/factory.py $(echo approve-local)',
            'python3 scripts/factory.py `echo resume`',
            "python3 scripts/factory.py 'appr*'",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), c.ctx)['decision'], 'block', cmd)

    def test_the_owners_commands_are_refused_by_name_and_a_plain_one_is_allowed(self):
        c = Ctx()
        for name in hook.OWNER_ONLY:
            self.assertEqual(hook.check(bash('python3 scripts/factory.py %s 1' % name), c.ctx)['decision'], 'block')
        self.assertEqual(hook.check(bash('python3 scripts/factory.py status'), c.ctx)['decision'], 'allow')

    def test_a_command_that_is_the_owners_unless_it_only_shows_is_refused_by_its_word(self):
        c = Ctx()
        for cmd in ('model probe', 'model set builder quick', 'model go', 'model --x probe'):
            self.assertEqual(hook.check(bash('python3 scripts/factory.py ' + cmd), c.ctx)['decision'], 'block', cmd)
        self.assertEqual(hook.check(bash('python3 scripts/factory.py model'), c.ctx)['decision'], 'allow')

    def test_a_command_that_names_or_clears_the_mark_is_refused(self):
        c = Ctx()
        for cmd in (
            'unset FACTORY_AGENT_RUN; python3 scripts/factory.py status',
            'FACTORY_AGENT_RUN= python3 scripts/factory.py status',
            'env -u FACTORY_AGENT_RUN python3 scripts/factory.py status',
            'env -i python3 scripts/factory.py status',
            'python3 -c "import os; os.environ.pop(\'FACTORY_AGENT_RUN\')"',
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(hook.check(bash(cmd), c.ctx)['decision'], 'block', cmd)

    def test_an_owner_command_refuses_inside_an_agents_run_through_the_command_line(self):
        import factory

        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': 'builder'}), redirect_stdout(out), redirect_stderr(out):
            code = factory.main(['approve-local', '--item', 'card/1', '--version', 'v', '--value', 'approve'])
        self.assertNotEqual(code, 0)
        self.assertIn("owner's command", out.getvalue())

    def test_an_agent_cannot_lift_the_merge_halt_by_the_command_line_or_the_hook(self):
        import factory

        from helpers import repo_with_origin
        from sfk.common import merge_halt_file

        _, root = repo_with_origin()
        halt = merge_halt_file(root)
        halt.parent.mkdir(parents=True, exist_ok=True)
        halt.write_text('main has another tree\n')
        out = io.StringIO()
        env = {'FACTORY_AGENT_RUN': 'builder', 'FACTORY_ROOT': str(root)}
        with mock.patch.dict(os.environ, env), redirect_stdout(out), redirect_stderr(out):
            code = factory.main(['merge-job', '--clear'])
        self.assertNotEqual(code, 0)
        self.assertIn("owner's command", out.getvalue())
        self.assertTrue(halt.exists())  # the halt is still there
        self.assertEqual(
            hook.check(bash('python3 scripts/factory.py merge-job --clear'), Ctx().ctx)['decision'], 'block'
        )

    def test_write_local_refuses_inside_an_agents_run_even_called_directly(self):
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': 'builder'}):
            with self.assertRaises(FactoryError) as e:
                approvals.write_local(
                    {'approval_store': '/nowhere', 'owners': ['o']}, Path('.'), 'card/1', 'v', 'approve'
                )
        self.assertIn("owner's command", str(e.exception))

    def test_the_runner_marks_every_agents_environment(self):
        cfg = dict(fake.CFG, tokens=dict(fake.CFG['tokens'], builder='X_TOKEN'))
        with mock.patch.dict(os.environ, {'X_TOKEN': 't'}):
            env = agents.role_env(cfg, 'builder')
        self.assertEqual(env['FACTORY_AGENT_RUN'], 'builder')


class SaidInWords(unittest.TestCase):
    def test_doctor_in_practice_mode_and_the_page_line_say_what_the_guard_cannot_stop(self):
        out = []
        setup.mode_lines(dict(fake.CFG, mode='practice'), out.append)
        text = ' '.join(out)
        self.assertIn(approvals.PRACTICE_LINE, text)
        self.assertIn('is tested with scripted tools, not yet run on a real container tool', approvals.PRACTICE_LINE)
        self.assertIn('practice repository only', approvals.PRACTICE_LINE)

    def test_the_standing_line_keeps_its_meaning_in_doctor_and_on_the_page(self):
        """The words are pinned here, not read back from the constant: a softer sentence in one place must fail."""

        from repo_helpers import Project
        from sfk import page

        out = []
        setup.mode_lines(dict(fake.CFG, mode='practice'), out.append)
        p = Project(rules={'page_issue': 90, 'mode': 'practice'})
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        for where, text in (('doctor', ' '.join(out)), ('the page', body)):
            text = ' '.join(text.lower().split())
            with self.subTest(where=where):
                self.assertRegex(
                    text, r'practice mode does not stop an agent[^.]*read a sign-in[^.]*approv\w* its own work'
                )
                self.assertIn('practice repository only', text)
                self.assertNotIn('safe for', text)

    def test_the_readme_says_the_same_list(self):
        readme = (Path(__file__).resolve().parent.parent / 'README.md').read_text()
        self.assertIn('Use practice mode on a practice repository only.', readme)


class RealModeGivesTheBypassesNothing(unittest.TestCase):
    """The bypasses the practice guard cannot close (a path built up from pieces, a program the agent writes) and the
    ones it now closes reach nothing in real mode: the sign-in files and the approval folder are not in the container's
    view, and the records are signed. The mounts come from sandbox.py's own argument builder; the refused start with no
    container is test_attacks_mode.py (real work with no sandbox starts no agent)."""

    def test_the_container_mounts_no_sign_in_and_no_approval_folder(self):
        home = Path(os.path.expanduser('~'))
        cfg = dict(
            fake.CFG,
            mode='real',
            sandbox={'runtime': 'docker', 'image': 'agents:1'},
            approval_store=str(home / '.factory-records' / 'approvals'),
        )
        argv = sandbox.container_argv(cfg, 'box1', '/boxes/1', '/run/relay.sock', {}, ['claude'])
        mounted = [argv[i + 1].split(':')[0] for i, a in enumerate(argv) if a == '-v']
        self.assertEqual(sorted(mounted), sorted(['/boxes/1', '/run/relay.sock', mounted[2]]))
        for secret in ('.config/gh/hosts.yml', '.git-credentials', '.ssh/id_ed25519', '.factory-records/approvals'):
            target = str(home / secret)
            self.assertFalse(any(target.startswith(m.rstrip('/') + '/') or target == m for m in mounted), secret)
        self.assertIn('--network', argv)
        self.assertEqual(argv[argv.index('--network') + 1], 'none')

    def test_with_a_key_set_an_unsigned_local_record_is_refused(self):
        cfg = dict(fake.CFG, approval_public_key='/keys/owner.pub', approval_store='/nowhere', owners=['o'])
        with self.assertRaises(FactoryError):
            approvals.write_local(cfg, Path('.'), 'card/1', 'v', 'approve')


if __name__ == '__main__':
    unittest.main()
