"""Going back: the list of what the kit made, with the exact undo of each. Built on a real set-up and a real install on
a scratch project and a scratch home, with the in-memory GitHub. It reads, and removes one verified item only when
asked."""

import copy
import itertools
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from freshstart import uninstall
from onboarding import install, publish, setup, wizard

from fake import FakeGitHub
from sfk.common import FactoryError, load_config


class Recorder:
    """The in-memory GitHub, with a note of each call a set-up made."""

    def __init__(self, gh, calls):
        self.gh, self.calls = gh, calls

    def __getattr__(self, name):
        attr = getattr(self.gh, name)
        if not callable(attr):
            return attr

        def noted(*a, **k):
            self.calls.append(name)
            return attr(*a, **k)

        return noted


class Going(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = test_wizard.repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        env = mock.patch.dict(os.environ, {'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home / '.config')})
        env.start()
        self.addCleanup(env.stop)
        self.runner, self.builder, self.calls = FakeGitHub(), FakeGitHub(), []
        self.runner.add_issue(7, '<!-- factory-page -->\npage', labels=('factory-page',))
        self.builder.create_branch('main', 'x')
        before = self.tree()
        code = wizard.run(
            self.root,
            out=lambda _: None,
            answers=dict(test_wizard.NINE, project='existing'),
            env={},
            prove=lambda *a: [],
            gh=(Recorder(self.runner, self.calls), Recorder(self.builder, self.calls)),
        )
        self.assertEqual(code, 0)
        self.runner.pushed.update(self.builder.pushed)  # both accounts see the one repository
        setup.init(self.root, apply=True, out=lambda _: None)  # `factory init` writes the card template
        self.written = sorted(set(self.tree()) - set(before) | {k for k in before if before[k] != self.tree()[k]})
        self.cfg = load_config(self.root)
        install.install(self.root, self.cfg, 'claude-code', out=lambda _: None)  # an existing project: the home folder

    def tree(self, base=None):
        base = Path(base or self.root)
        return {
            str(p.relative_to(base)): p.read_bytes()
            for p in base.rglob('*')
            if p.is_file() and '.git' not in p.relative_to(base).parts
        }

    def items(self):
        return uninstall.listing(self.root, self.cfg, self.home, self.runner)

    def test_the_list_names_each_kind_with_an_undo(self):
        found = {i.what for i in self.items()}
        for want in ('.factory/config.json', '.github/ISSUE_TEMPLATE/factory-card.md', 'docs/plan/requirement.md'):
            self.assertIn(want, found)
        page = [i for i in self.items() if i.what == 'the page issue #%s' % self.cfg['page_issue']]
        self.assertTrue(page and page[0].sure)  # read from GitHub: the page marker is in its body
        self.assertTrue(
            [i for i in self.items() if i.what.startswith('the labels set-up made') and 'factory' in i.what]
        )
        group = [i for i in self.items() if i.where == 'home' and i.what.startswith("the kit's skills in")]
        self.assertEqual(len(group), 1)  # one undo for the skills as a group
        self.assertIn('/.claude/skills/factory-flow-', group[0].undo)
        self.assertTrue(group[0].sure and not group[0].tree)  # its files only: a folder goes when nothing else is in it
        self.assertTrue(all(i.undo or i.look for i in self.items()))  # an undo, or where to look: never neither

    def test_github_items_without_a_record_are_listed_apart_with_no_delete_command(self):
        self.runner.prot = {'required_status_checks': {'contexts': ['mine']}}  # the owner's own rule
        items = self.items()
        item = [i for i in items if i.what.startswith('the protection of')][0]
        self.assertEqual((item.undo, item.sure), ('', False))
        self.assertIn('gh api repos/', item.look)
        self.assertIn('may be yours or the kit', uninstall.say(item))
        self.assertIn('I kept no record', uninstall.say(item))
        with self.assertRaises(FactoryError):
            uninstall.undo(item)
        for i in items:  # labels, refs and the rule: where to look, never a way to delete
            if i.where == 'github' and not i.what.startswith('the page issue'):
                self.assertEqual(i.undo, '', i.what)
                self.assertNotIn('delete', (i.look + uninstall.say(i)).lower().replace('i kept no record', ''))
        page = [i for i in items if i.what.startswith('the page issue')][0]  # the settings record it: it has an undo
        self.assertIn('gh issue close', page.undo)

    def test_the_dry_run_changes_nothing(self):
        def state():
            github = [
                {k: repr(v) if isinstance(v, itertools.count) else copy.deepcopy(v) for k, v in g.__dict__.items()}
                for g in (self.runner, self.builder)
            ]
            return self.tree(), self.tree(self.home), github

        before = state()
        for i in self.items():
            uninstall.say(i)
        self.assertEqual(before, state())

    def test_what_the_kit_did_not_make_is_never_listed(self):
        skills = self.home / '.claude' / 'skills'
        mine = skills / 'my-own'
        mine.mkdir(parents=True)
        (mine / 'SKILL.md').write_text('---\nname: my-own\ndescription: a skill of mine\n---\nmy words\n')
        clash = sorted(p for p in skills.iterdir() if p.name.startswith('factory-flow'))[0]
        (clash / 'SKILL.md').write_text('---\nname: %s\ndescription: mine\n---\nmy own text\n' % clash.name)  # no stamp
        (self.root / 'docs' / 'plan' / 'requirement.md').write_text('my own requirement\n')  # no longer the kit's text
        (self.root / 'CLAUDE.md').write_text('the old way\n')
        listed = {i.what for i in self.items()}
        for never in (str(mine), str(clash), 'docs/plan/requirement.md', 'CLAUDE.md'):
            self.assertNotIn(never, listed)

    def test_undo_removes_one_verified_item_and_nothing_else(self):
        before = self.tree()
        item = [i for i in self.items() if i.what == '.github/ISSUE_TEMPLATE/factory-card.md'][0]
        self.assertTrue(item.sure)
        uninstall.undo(item)
        self.assertEqual(set(before) - set(self.tree()), {'.github/ISSUE_TEMPLATE/factory-card.md'})

    def test_every_file_set_up_wrote_and_every_call_that_made_something_on_github_is_in_the_list(self):
        listed = {i.what for i in self.items()} | {i.undo for i in self.items()}
        for path in self.written:  # a new kind of file set-up writes, that the list does not know, fails here
            self.assertTrue(any(path in x for x in listed), path)
        made = {
            'create_label': 'the labels',
            'create_issue': 'the page issue',
            'pin_issue': 'the page issue',
            'create_branch': publish.BRANCH,
            'put_file': publish.BRANCH,
            'create_pr': publish.BRANCH,
            'protect': 'the protection',
        }
        labels = [i.what for i in self.items() if i.what.startswith('the labels set-up made')][0]
        for name in self.runner.labels_made:  # each label set-up made, by name
            self.assertIn(name, labels)
        kinds = {c for c in self.calls if c.startswith(('create_', 'put_', 'protect', 'pin_', 'delete_', 'set_'))}
        for call in kinds - {
            'set_issue_body',
            'protection',
        }:  # a new call that makes something there fails until it is listed ('protection' is a read)
            self.assertIn(call, made, call)
            self.assertTrue(any(made[call] in i.what for i in self.items()), call)

    def go_back(self, undo=None, agent=False):
        import io
        from contextlib import redirect_stdout

        from freshstart import command

        out, env = io.StringIO(), {'FACTORY_AGENT_RUN': '1'} if agent else {}
        with mock.patch.dict(os.environ, env), mock.patch('sfk.common.owner_asks') as asked, redirect_stdout(out):
            try:
                code = command.going_back(undo, self.root, self.cfg, None)
            except FactoryError as e:
                code = str(e)
        return code, out.getvalue(), asked

    def test_the_list_is_open_and_changes_nothing_and_shows_a_token_beside_each_number(self):
        before = self.tree()
        code, text, asked = self.go_back()
        self.assertEqual(code, 0)
        self.assertIn('Nothing was removed', text)
        self.assertRegex(text, r'(?m)^\d+\. project \[[0-9a-f]{6}\]: .github/ISSUE_TEMPLATE/factory-card.md')
        self.assertEqual((self.tree(), asked.called), (before, False))
        self.assertTrue(self.go_back(agent=True)[0] == 0)  # the list stays open inside an agent's run

    def handle(self, what):
        items = self.items()
        n = [i for i, x in enumerate(items, 1) if x.what == what][0]
        return '%d:%s' % (n, uninstall.token(items[n - 1]))

    def test_undo_is_the_owners_and_needs_the_number_with_its_token_and_the_typed_name(self):
        before, card = self.tree(), '.github/ISSUE_TEMPLATE/factory-card.md'
        code, text, asked = self.go_back('1:000000')  # a token that is not that item's
        self.assertEqual((code, asked.called, self.tree()), (1, False, before))
        code, text, asked = self.go_back(self.handle(card), agent=True)  # inside an agent's run
        self.assertIn("owner's command", code)
        self.assertEqual((asked.called, self.tree()), (False, before))
        handle = self.handle(card)
        code, text, asked = self.go_back(handle)
        self.assertEqual(code, 0)
        asked.assert_called_once()  # the owner types the token
        self.assertEqual(set(before) - set(self.tree()), {card})
        self.assertEqual(self.go_back(handle)[0], 1)  # the same words after a change: that number is another item now

    def test_undo_without_a_terminal_removes_nothing(self):
        import subprocess
        import sys

        before, card = self.tree(), '.github/ISSUE_TEMPLATE/factory-card.md'
        run = lambda extra: subprocess.run(  # noqa: E731
            [
                sys.executable,
                str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'),
                'fresh',
                'uninstall',
            ]
            + ['--undo', self.handle(card)],
            cwd=str(self.root),
            env=dict(os.environ, HOME=str(self.home), **extra),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        for extra in ({}, {'FACTORY_AGENT_RUN': '1'}):
            r = run(extra)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(self.tree(), before)

    def skill_dir(self):
        return self.home / '.claude' / 'skills'

    def test_another_projects_hand_stamped_and_linked_skills_are_never_removed(self):
        mine = install.project_name(self.root, self.cfg)
        src = install.kit_skills()
        folder = self.skill_dir()
        theirs = (
            folder / 'factory-flow-build'
        )  # stamped for another project, with a name that carries a control character
        theirs.joinpath('SKILL.md').write_text(install.stamped(src['factory-flow-build'], 'other/proj\x1b[31mred'))
        forged = (
            folder / 'factory-flow-learn'
        )  # this project's stamp with the digest anyone can compute, over other text
        forged.joinpath('SKILL.md').write_text(
            install.stamped('---\nname: factory-flow-learn\ndescription: x\n---\nmine\n', mine)
        )
        outside = Path(tempfile.mkdtemp())  # a linked skill folder: its file is the kit's text, but it is outside
        (outside / 'SKILL.md').write_text(install.stamped(src['factory-flow-memory'], mine))
        import shutil

        shutil.rmtree(folder / 'factory-flow-memory')
        (folder / 'factory-flow-memory').symlink_to(outside)
        group = [i for i in self.items() if i.where == 'home' and i.what.startswith("the kit's skills in")][0]
        said = uninstall.say(group)
        self.assertIn("another project's, never removed here: factory-flow-build (other/proj", said)
        self.assertNotIn('\x1b', said)
        self.assertIn("not exactly the kit's text or are linked: factory-flow-learn, factory-flow-memory", said)
        self.assertIn('factory-flow-setup', group.undo)  # this project's own, untouched: removable, in the one group
        for name in ('build', 'learn', 'memory'):
            self.assertNotRegex(group.undo, r'factory-flow-%s(\s|/|$)' % name)  # never part of the group
        uninstall.undo(group)
        self.assertTrue((outside / 'SKILL.md').is_file())  # nothing outside is deleted through the link
        for path in (theirs, forged):
            self.assertTrue(path.joinpath('SKILL.md').is_file(), path)

    def test_the_second_tools_hook_files_and_a_killed_set_ups_files_are_listed(self):
        from setupguard import guard

        folder = self.root / '.factory' / 'runs' / 'r1' / 'agent' / '.codex'
        folder.mkdir(parents=True)
        (folder / 'hooks.json').write_text('{"command": "codexhook.py"}')
        (folder / 'config.toml').write_text('x')
        (self.root / '.factory' / 'runs' / 'r1' / 'agent' / 'other').mkdir()
        (self.root / '.factory' / 'runs' / 'r1' / 'agent' / 'other' / 'hooks.json').write_text('{"mine": 1}')
        guard._put(
            guard._dir(self.root) / guard.MARKER, {'files': [{'path': str(self.root / 'half.txt'), 'old': None}]}
        )
        items = self.items()
        found = {i.what for i in items}
        group = [i for i in items if i.what.startswith("the second tool's hook files")][0]
        self.assertIn('/.factory/runs/r1/agent/.codex/hooks.json', group.undo)
        self.assertIn('/.factory/runs/r1/agent/.codex/config.toml', group.undo)
        self.assertNotIn('/other/hooks.json', group.undo)  # not the kit's text
        self.assertTrue([x for x in found if 'half.txt' in x])

    def test_a_skill_of_an_older_kit_is_not_removed_and_says_its_version(self):
        path = self.skill_dir() / 'factory-flow-sort' / 'SKILL.md'
        mine = install.project_name(self.root, self.cfg)
        with mock.patch.object(install, '__version__', '0.0.1'):
            path.write_text(install.stamped(install.kit_skills()['factory-flow-sort'], mine))
        group = [i for i in self.items() if i.where == 'home' and i.what.startswith("the kit's skills in")][0]
        said = uninstall.say(group)
        self.assertIn('factory-flow-sort (stamped by kit 0.0.1)', said)
        self.assertIn('remove them by hand', said)
        self.assertNotRegex(group.undo, r'factory-flow-sort(\s|/|$)')
        uninstall.undo(group)
        self.assertTrue(path.is_file())  # not removed by this kit


if __name__ == '__main__':
    unittest.main()
