"""Install formats what it writes (AD3)."""

import ast
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_sf7
import test_hook
import test_runner
from onboarding import install, setup
from reporting import pagerender
from unfit import unfit

import fake
from helpers import repo_with_origin
from repo_helpers import Project
from sfk import approvals, page, runner


class InstallFormatsEveryFileItWrites(unittest.TestCase):
    """AD3: every file install writes goes through the project's formatter, and a second run changes nothing."""

    def setUp(self):
        self.root, self.home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)  # install acts in a project's own folder
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        self.addCleanup(mock.patch.stopall)
        self.cfg = {'format_cmd': 'sh -c \'for f in "$@"; do echo formatted >> "$f"; done\' sh'}

    def test_each_skill_and_the_map_carry_the_formatters_mark_and_stay_current(self):
        lines = []
        install.install(self.root, self.cfg, 'claude-code', out=lines.append)
        files = sorted((self.root / '.claude' / 'skills').glob('*/SKILL.md')) + [self.root / 'CLAUDE.md']
        self.assertGreater(len(files), 1)
        for f in files:
            self.assertIn('formatted', f.read_text(), f)
        self.assertTrue(all(s == 'current' for s in install.states(self.root, self.cfg, 'claude-code').values()))
        lines.clear()
        install.install(self.root, self.cfg, 'claude-code', out=lines.append)
        self.assertTrue(any('0 written' in x for x in lines), lines)

    def test_a_formatter_that_cannot_read_markdown_never_stops_install_and_the_skills_are_written_as_they_are(self):
        script = Path(tempfile.mkdtemp()) / 'fmt.sh'  # like black: code is formatted, a markdown file is a parse error
        script.write_text('#!/bin/sh\nfor f in "$@"; do case "$f" in *.md) exit 1;; esac; done\n')
        script.chmod(0o755)
        said = []
        with mock.patch('builtins.print', lambda *a, **k: said.append(' '.join(map(str, a)))):
            lines = []
            install.install(self.root, {'format_cmd': str(script)}, 'claude-code', out=lines.append)
        self.assertTrue(any('18 written' in x or 'written, 0 kept' in x for x in lines), lines)
        self.assertTrue(any('did not handle SKILL.md' in x for x in said), said[:2])
        self.assertTrue((self.root / '.claude' / 'skills').is_dir())
        self.assertTrue(all(s == 'current' for s in install.states(self.root, {}, 'claude-code').values()))

    def test_a_skill_the_kit_changed_without_a_new_version_reaches_the_project(self):
        kit = Path(tempfile.mkdtemp())
        (kit / 'skills' / 'flow').mkdir(parents=True)
        skill = kit / 'skills' / 'flow' / 'one.md'
        skill.write_text('---\nname: one\ndescription: d\n---\nfirst text\n')
        install.install(self.root, self.cfg, 'claude-code', kit=kit, out=lambda *_: None)
        skill.write_text('---\nname: one\ndescription: d\n---\nsecond text\n')  # the same kit version
        install.install(self.root, self.cfg, 'claude-code', kit=kit, out=lambda *_: None)
        written = next((self.root / '.claude' / 'skills').glob('*/SKILL.md')).read_text()
        self.assertIn('second text', written)


SFK = Path(__file__).resolve().parent.parent / 'scripts'


class TheOwnerNeverEditsAFile(unittest.TestCase):
    """AD4: no owner-facing text tells the owner to edit the settings: each says which command or question sets the
    value. The kit's own words rule holds the family, and every string in the kit is held against a wider one."""

    def files(self):
        return sorted(p for d in _paths.CODE_FOLDERS for p in SFK.glob(d + '/*.py')) + [SFK / 'factory.py']

    def test_the_words_of_the_adoption_package_are_held_to_the_rule_too(self):
        self.assertTrue({'cutover.py', 'fragments.py', 'page.py', 'factory.py'} <= {p.name for p in self.files()})

    def strings(self):
        for path in self.files():
            if path.name == 'words.py':  # the rule itself is written in the words it refuses
                continue
            tree = ast.parse(path.read_text())
            docs = {
                id(n.body[0].value)
                for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
                and n.body
                and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)
            }
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                    yield '%s:%d' % (path.name, n.lineno), n.value

    def test_no_string_in_the_kit_tells_the_owner_to_edit_the_settings(self):
        found = [
            (where, text[:80])
            for where, text in self.strings()
            if 'a settings edit' in unfit(text) and text not in ('.factory/config.json', '.factory/config')
        ]
        self.assertEqual(found, [])

    def test_the_words_rule_refuses_the_family(self):
        for text in (
            'Set lander to old in the settings on main.',
            'Edit the value in the config file, then run doctor again.',
            'Put the command in your settings.',
            'Fix it in the settings by hand.',
            'Change the settings to name the page.',
            'Update .factory/config.json with the address.',
            'Edit the settings.',
            'Open the settings file and write the address.',
            'Fix the start command (gate_servers), then run adopt again',
            'Set accounts.merger to the login the machine runs as',
            'Fix them or change the test command (test_cmd), then run set-up again',
            'isolation: none (agents run as you; set sandbox.runtime to docker or podman)',
            'WARNING hidden checks are only hidden when the checks run on the machine (set checks_on: machine)',
            'owners is empty: nobody owns .github/ (set owners, then protect --apply)',
            'a risky card needs two reviewer accounts (set accounts.reviewer2, or give the models different families)',
            'The buttons are off because approve_url is not set: set it to the address the cloud set-up printed.',
            'approved changes wait. Set the label',
        ):
            self.assertIn('a settings edit', unfit(text), text)
        for text in (
            'Run set-up again and answer the question about the formatting command.',
            'Run set-up again and merge what it proposes.',
            'Something in your settings cannot be used (x).',
            'Nothing to change: the settings and files already match these answers.',
        ):
            self.assertEqual(unfit(text), [], text)


PRACTICE = (
    'Practice mode does not stop an agent that sets out to read a sign-in on this machine or to approve its own work; '
    "real mode's container is built to stop that; it is tested with scripted tools, not yet run on a real "
    'container tool. Use practice mode on a practice repository only.'
)


WHOLE = {
    'README.md': (
        'A project that has not said otherwise is a practice project. In practice mode the pre-tool guard stops the '
        'common mistakes of an agent (a push to main, a merge, a plain read of a sign-in or an approval file, a '
        "pattern that could name one, the owner's commands, a command that clears the mark the owner's commands "
        'check). A program the agent writes and runs, or a path it builds up from pieces, gets past a guard that reads '
        "commands. Real mode's container keeps your GitHub sign-in and the approval folder out of the agent's view, "
        'and the records are signed.'
    ),
    'docs/FIRST_HOUR.md': (
        'A new project is a practice project until you say it is real work. In practice mode the agents run as you, '
        'on your computer. The guard that watches each tool call stops the common mistakes: a push to `main`, a '
        "merge, a plain read of a sign-in or of the approval folder, a pattern that could name one, the owner's "
        'commands. A program the agent writes and runs, or a path it builds up from pieces, gets past a guard that '
        'reads commands.'
    ),
}


class ThePracticeSentenceIsOneExactSentence(unittest.TestCase):
    """The sentence is held here as an exact copy. Doctor, the page, the README and the first-hour guide each hold
    exactly it, so any rewrite (a softer word, a sentence added to it) is a deliberate change to this test."""

    def test_the_one_constant_is_the_exact_sentence(self):
        self.assertEqual(approvals.PRACTICE_LINE, PRACTICE)

    def test_doctors_whole_practice_note_is_this_exact_text(self):
        """A sentence added next to the practice sentence ("it need not: practice mode is safe") fails here."""
        out = []
        setup.mode_lines(dict(fake.CFG, mode='practice'), out.append)
        self.assertEqual(
            out,
            [
                'NOTE    This is a practice project: the guard stops the common mistakes of an agent, and your '
                'approvals are only as safe as that guard. ' + PRACTICE
            ],
        )

    def test_the_pages_whole_standing_block_is_this_exact_text(self):
        p = Project(rules={'page_issue': 90, 'mode': 'practice'})
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        block = body.split('<!-- factory-page -->\n', 1)[1].split('## ', 1)[0]
        self.assertEqual(block, '# Kilburn status page\n\n> ' + PRACTICE + '\n\n> ' + approvals.HONEST_LIMIT + '\n\n')

    def test_doctor_holds_it(self):
        out = []
        setup.mode_lines(dict(fake.CFG, mode='practice'), out.append)
        self.assertTrue(' '.join(out).endswith(PRACTICE), out)  # it ends the line: nothing is added after it

    def test_the_page_holds_it_as_its_standing_line(self):
        p = Project(rules={'page_issue': 90, 'mode': 'practice'})
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        self.assertIn('> ' + PRACTICE + '\n', body)

    def test_the_readme_and_the_first_hour_guide_hold_it(self):
        root = Path(__file__).resolve().parent.parent
        for name in ('README.md', 'docs/FIRST_HOUR.md'):
            paragraphs = [' '.join(x.split()) for x in (root / name).read_text().split('\n\n')]
            self.assertIn(PRACTICE, paragraphs, name)  # a paragraph of its own: nothing is added to it
            self.assertIn(WHOLE[name], paragraphs, name)  # the paragraph beside it, whole: no softer sentence beside it
            # once only (a standing ruling): the explanation beside it says what the sentence does not
            self.assertEqual(' '.join(paragraphs).count('does not stop an agent that sets out'), 1, name)


class EveryKindOfRefusedChangeIsOnTheCardAndThePage(unittest.TestCase):
    """Each refused change an agent attempts, made through the hook's real entry, is one plain line on the card
    and on the page, none carries a path on this computer, and every one is kept, not only the last."""

    def setUp(self):
        test_attacks_sf7.ARefusedChange.setUp(self)
        self.root = repo_with_origin()[1]  # a real repository: the page is computed from main

    def attempts(self, ctx):
        kit = str(ctx.tmp / 'kit')
        return [
            ('kit', test_hook.edit(kit + '/x.py')),
            ('factory-files', test_hook.edit(str(ctx.root) + '/.factory/work/9/a.txt')),
            ('outside-worktree', test_hook.edit('/opt/elsewhere/b.txt')),
            ('unknown-target', test_hook.bash('echo hi > /opt/some/$X/c.txt')),
        ]

    def test_a_card_parked_because_its_changes_were_refused_says_which_on_the_page(self):
        w = test_runner.World(self.gh)

        def launch(cfg, role, text, cwd, log_dir):  # three refused changes in one turn park the card
            Path(log_dir).mkdir(parents=True, exist_ok=True)
            c = test_hook.Ctx(FACTORY_RUN_DIR=str(log_dir), FACTORY_TASK_PATHS='src/**')
            for i in range(3):
                test_hook.run_entry(test_hook.edit('docs/x%d.md' % i), c.env)
            (Path(log_dir) / 'agent.log').write_text('$ x\nexit 0\n--- prompt\np\n--- stdout\nok\n--- stderr\n')
            return w.launch(cfg, role, text, cwd, log_dir)[0], Path(log_dir) / 'agent.log'

        runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=test_runner.no_gate)
        body, _ = page.compute(self.root, self.cfg, self.gh, readings={'failing': [], 'ok': True})
        waiting = body.split('## Waiting for the owner')[1].split('##')[0]
        self.assertIn('A change was refused and nothing was changed: docs/x2.md is outside this task', waiting)

    def test_the_place_is_cut_out_but_the_words_around_it_stay(self):
        run = Path(tempfile.mkdtemp())
        why = 'the kit is closed (/opt/a/x) and agents may not (ever) edit it'
        (run / 'events.jsonl').write_text(json.dumps({'decision': {'decision': 'block', 'rule': 'kit', 'reason': why}}))
        from sfk import hook

        kept = 'A change was refused and nothing was changed: the kit is closed and agents may not (ever) edit it.'
        self.assertEqual(hook.refusals(run), [kept])

    def test_the_four_kinds_made_through_the_hook_reach_the_card_and_the_page_without_a_local_path(self):
        w, seen, tmp = test_runner.World(self.gh), [], []

        def launch(cfg, role, text, cwd, log_dir):
            Path(log_dir).mkdir(parents=True, exist_ok=True)
            for i in range(4):
                c = test_hook.Ctx(FACTORY_RUN_DIR=str(log_dir))  # a fresh context for each: a block halts its own
                kind, call = self.attempts(c)[i]
                tmp.append(str(c.tmp))
                for name in ('blocks.json', 'park.json'):
                    (Path(log_dir) / name).unlink(missing_ok=True)
                r = test_hook.run_entry(dict(call), c.env)
                seen.append((kind, r.returncode))
            (Path(log_dir) / 'agent.log').write_text('$ x\nexit 0\n--- prompt\np\n--- stdout\nok\n--- stderr\n')
            return w.launch(cfg, role, text, cwd, log_dir)[0], Path(log_dir) / 'agent.log'

        runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=test_runner.no_gate)
        self.assertEqual(len(seen), 4, seen)
        said = [c['body'] for c in self.gh.comments_[1] if c['body'].startswith('Factory: A change was refused')]
        self.assertEqual(len(said), 4, said)  # every kind is kept, one line each
        row = next(r for r in page.cards(self.root, self.cfg, self.gh, {}) if r['n'] == 1)
        body, data = page.compute(self.root, self.cfg, self.gh, readings={'failing': [], 'ok': True})
        shown = pagerender.render_html(
            data, self.cfg
        )  # the page the owner opens, where each card's refused changes stand
        for text in ['\n'.join(said), row['refused'], body, shown]:
            self.assertNotIn('/opt/', text)
            self.assertFalse([t for t in tmp if t in text], text)
        for word in ('kit', 'closed', 'outside your own worktree', 'cannot tell where'):
            self.assertIn(word, row['refused'])


if __name__ == '__main__':
    unittest.main()
