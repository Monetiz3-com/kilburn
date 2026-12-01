"""The old agent-instruction files are gated: with them on main and no choice, the tick starts no agent; each of the
three choices lifts it; a change an agent makes to one is refused by the merge job."""

import copy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import oldfiles

from fake import CFG, FakeGitHub
from sfk import agents, mergejob, runner, surfacerules

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


class TheGate(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.started = []
        self.main = {}
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.object(
                mergejob, 'rules_config', lambda root, ref, cfg: dict(cfg, **{k: self.main[k] for k in self.main})
            ),
        ):
            p.start()
            self.addCleanup(p.stop)

    def tick(self):
        def launch(cfg, role, text, cwd, log_dir, task=None):
            self.started.append(role)
            return False, None

        return runner.tick(self.gh, copy.deepcopy(CFG), self.root, launch=launch, gate=lambda *a: False)

    def test_no_agent_starts_on_old_files_until_the_owner_has_chosen(self):
        self.main = {'agent_surfaces': ['CLAUDE.md', '.claude/']}
        lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(
            any('no agent starts' in x and 'CLAUDE.md' in x and 'surface_choice' in x for x in lines), lines
        )
        for choice in ('new-home', 'hidden', 'visible'):
            with self.subTest(choice=choice):
                self.main = {'agent_surfaces': ['CLAUDE.md'], 'surface_choice': choice}
                self.tick()
                self.assertTrue(self.started, choice)
                self.started.clear()

    def test_files_that_are_all_kept_visible_list_nothing_to_hide_and_wait_for_no_choice(self):
        self.main = {'agent_surfaces': [], 'surface_choice': ''}  # what set-up records when it found only kept files
        self.tick()
        self.assertTrue(self.started)

    def test_a_project_with_no_old_files_is_not_held(self):
        self.main = {}
        self.tick()
        self.assertTrue(self.started)


class TheLook(TheGate):
    """Each start looks at the names in main's tree: a file the owner's list does not cover stops it."""

    def tree(self, *names, listed=(), choice=''):
        def git(*a):
            subprocess.run(
                ['git', '-c', 'user.name=t', '-c', 'user.email=none', *a],
                cwd=self.root,
                check=True,
                capture_output=True,
            )

        git('init', '-q', '-b', 'main')
        for n in names or ('app.py',):
            (self.root / n).parent.mkdir(parents=True, exist_ok=True)
            (self.root / n).write_text('x')
        git('add', '-A')
        git('commit', '-qm', 'main')
        git('update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.main = {'agent_surfaces': list(listed), 'surface_choice': choice}

    def test_an_empty_list_with_an_instruction_file_on_main_stops_every_start_in_words(self):
        self.tree('CLAUDE.md', 'src/app.py')
        lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(any('no agent starts' in x and 'CLAUDE.md' in x and 'doctor' in x for x in lines), lines)
        self.assertTrue(any('not a measure of what a tool loads' in x for x in lines), lines)

    def test_a_file_added_after_the_owners_choice_stops_it_and_the_choice_holds_while_nothing_changed(self):
        self.tree('CLAUDE.md', 'x/AGENTS.md', listed=['CLAUDE.md'], choice='hidden')
        lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(any('x/AGENTS.md' in x and 'CLAUDE.md,' not in x for x in lines), lines)
        self.main = {'agent_surfaces': ['CLAUDE.md', 'x/AGENTS.md'], 'surface_choice': 'hidden'}
        self.tick()
        self.assertTrue(self.started)  # the choice covers exactly the files it was made over, and nothing changed

    def test_a_listed_folder_covers_all_it_holds_a_listed_file_covers_only_itself_and_a_removal_never_stops(self):
        self.tree(
            '.cursor/rules/NEW.mdc',
            '.claude/settings.json',
            'x/AGENTS.md',
            listed=['.cursor/', '.claude/'],
            choice='hidden',
        )
        lines = self.tick()
        self.assertEqual(self.started, [])  # a file is covered only by its own entry or by the folder that holds it
        self.assertTrue(any('x/AGENTS.md' in x and '.cursor/rules/NEW.mdc' not in x for x in lines), lines)
        self.main = {'agent_surfaces': ['.cursor/', '.claude/', 'x/AGENTS.md'], 'surface_choice': 'hidden'}
        self.tick()
        self.assertTrue(self.started)  # the folders are the choice, with all they hold (and hide) beside their files
        self.started.clear()
        self.main['agent_surfaces'] += ['.cursor/rules/gone.mdc']  # a file that is no longer there
        self.tick()
        self.assertTrue(self.started)

    def test_a_listed_folder_chosen_visible_covers_nothing_that_gains_files_later(self):
        self.tree('.cursor/rules/NEW.mdc', '.claude/settings.json', listed=['.cursor/', '.claude/'], choice='visible')
        lines = self.tick()
        self.assertEqual(self.started, [])  # the owner chose over the folders as they were, not over what they gained
        self.assertTrue(any('.cursor/rules/NEW.mdc' in x and '.claude/settings.json' in x for x in lines), lines)
        self.main = {'agent_surfaces': ['.cursor/rules/NEW.mdc', '.claude/settings.json'], 'surface_choice': 'visible'}
        self.tick()
        self.assertTrue(self.started)  # nothing changed: the exact files are the choice

    def test_more_names_than_the_cap_stop_the_start_in_words_and_so_does_a_tree_that_cannot_be_read(self):
        self.tree('a.py', 'b.py', 'c.py', 'd.py', 'z/CLAUDE.md')
        with mock.patch.object(surfacerules, 'LIMIT', 3):
            lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(any('could not all be looked at' in x for x in lines), lines)
        self.tick()  # within the cap the held file past it is found by name
        self.assertEqual(self.started, [])
        subprocess.run(['git', 'update-ref', '-d', 'refs/remotes/origin/main'], cwd=self.root, check=True)
        lines = self.tick()  # a repository whose main cannot be read
        self.assertEqual(self.started, [])
        self.assertTrue(any('could not all be looked at' in x for x in lines), lines)

    def test_doctor_names_the_files_the_list_does_not_cover(self):
        self.tree('CLAUDE.md')
        out = []
        self.assertEqual(oldfiles.say(dict(CFG, **self.main), self.root, out.append), 1)
        self.assertTrue(any(x.startswith('PROBLEM ') and 'CLAUDE.md' in x for x in out), out)

    def test_a_folder_that_is_no_repository_or_one_git_cannot_open_is_not_looked_at_and_stops(self):
        for broken in (False, True):
            with self.subTest(broken=broken):
                self.started.clear()
                (self.root / '.git').mkdir(exist_ok=True) if broken else None  # an empty git folder
                self.main = {}
                with mock.patch.object(surfacerules, 'uncovered', surfacerules.uncovered.real):
                    lines = self.tick()
                self.assertEqual(self.started, [])
                self.assertTrue(any('could not all be looked at' in x for x in lines), lines)

    def test_the_look_is_one_listing_of_names_and_fast_on_twenty_thousand_files(self):
        import time

        names = ['src/d%d/f%d.py' % (i % 200, i) for i in range(20000)] + ['docs/CLAUDE.md']
        self.tree(*names)
        began = time.time()
        found = surfacerules.uncovered(self.main, self.root, 'refs/remotes/origin/main')
        self.assertEqual(found, (['docs/CLAUDE.md'], True))
        self.assertLess(time.time() - began, 5)


class TheScope(unittest.TestCase):
    def test_a_change_to_an_instruction_file_is_refused_at_any_depth_and_in_any_case(self):
        cfg = {'agent_surfaces': ['docs/RULES.md', '.aider/']}
        for f in (
            'CLAUDE.md',
            'a/b/AGENTS.md',
            'x/.claude/settings.json',
            'src/claude.md',
            'docs/RULES.md',
            '.aider/y',
        ):
            self.assertTrue(surfacerules.scope_problems([f], cfg), f)
        for f in ('src/app.py', 'notclaude.md', 'docs/OTHER.md', 'README.md'):
            self.assertEqual(surfacerules.scope_problems([f], cfg), [], f)

    def test_the_known_names_include_the_newer_ones_the_prefix_rule_and_a_name_with_a_trailing_space(self):
        for f in (
            'AGENTS.override.md',
            'x/.junie/a.md',
            '.zed/settings.json',
            '.vscode/settings.json',
            'CLAUDE.md ',
            'a/.claude /s.json',
            '.aiderignore',
            'x/.aider.chat.history.md',
        ):
            self.assertTrue(surfacerules.holds(f, {}), f)
        for f in ('src/aider.py', '.vscode/launch.json', 'claudemd'):
            self.assertFalse(surfacerules.holds(f, {}), f)

    def test_a_file_only_named_like_one_is_held_and_the_refusal_says_only_the_owner_changes_it(self):
        said = surfacerules.scope_problems(['docs/claude.md'], {})[0]
        self.assertIn('named like one', said)
        self.assertIn('only you change it', said)

    def test_the_merge_job_refuses_an_agents_change_to_one(self):
        rules = {'kind': 'behaviour', 'id': 't1', 'allowed': ['**'], 'forbidden': [], 'target': 't1'}
        with (
            mock.patch.object(mergejob, 'restored_manifests', lambda *a: {}),
            mock.patch.object(mergejob.pack, 'closed_problems', lambda *a: []),
        ):
            with self.assertRaises(mergejob.Refusal) as e:
                mergejob.in_scope('r', 'm', 'h', ['CLAUDE.md', 'src/app.py'], {}, {}, rules, copy.deepcopy(CFG))
            self.assertIn('CLAUDE.md', str(e.exception))
            self.assertNotIn('app.py', str(e.exception))
            mergejob.in_scope('r', 'm', 'h', ['src/app.py'], {}, {}, rules, copy.deepcopy(CFG))

    def test_the_two_rows_are_main_s(self):
        self.assertIn('agent_surfaces', mergejob.RULE_KEYS)
        self.assertIn('surface_choice', mergejob.RULE_KEYS)


if __name__ == '__main__':
    unittest.main()
