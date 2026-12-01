"""`fresh uninstall` on a big project: the list is made in bounded time (a work area is one unit, a folder is asked
against the tracked paths in one lookup), says it is still looking when that takes more than a few seconds, knows the
kit's own sign-in copies and stand-ins, and takes several undos in one run with one typed token."""

import io
import signal
import subprocess
import time
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_16 as going
from freshstart import madeby, uninstall

from sfk import plan

FILES, FOLDERS, IN_AREA = 30000, 12000, 20000
BOUND = 25  # seconds for the whole listing of this tree; the quadratic look took minutes


def git(root, *args):
    subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True)


class Large(going.Going):
    def big(self):
        for i in range(FILES):
            f = Path(self.root, 'src', 'd%03d' % (i % 300), 'f%05d.txt' % i)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('x')
        git(self.root, 'add', '-A')
        git(self.root, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'big', '--no-verify')
        for i in range(FOLDERS):  # folders of the runner's, untracked
            Path(self.root, '.factory', 'runs', 'c%03d' % (i % 400), 'r%05d' % i).mkdir(parents=True)
        area = Path(self.root, '.factory', 'work', 'area-1')
        for i in range(IN_AREA):
            f = area / ('p%03d' % (i % 200)) / ('g%05d.txt' % i)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('y')
        (area / 'empty-inside').mkdir()
        (area / '.git').write_text('gitdir: /nowhere\n')

    def test_a_big_project_with_a_work_area_is_listed_in_bounded_time_and_the_area_is_one_unit(self):
        self.big()

        def too_long(*_):
            raise AssertionError('the list took more than %d seconds' % BOUND)

        old = signal.signal(signal.SIGALRM, too_long)  # a look that never ends still ends the test
        signal.alarm(BOUND)
        started = time.monotonic()
        try:
            items = self.items()
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)
        took = time.monotonic() - started
        self.assertLess(took, BOUND, 'the list took %.1f seconds' % took)
        empty = [i for i in items if i.kind == 'empty']
        self.assertTrue(empty and len(empty[0].path) >= FOLDERS)  # the runner's empty folders are listed
        self.assertFalse(any('area-1' in str(p) for i in empty for p in i.path))  # nothing inside a work area

    def test_a_long_look_says_it_is_still_going(self):
        self.big()
        out = io.StringIO()
        with mock.patch.object(uninstall, 'PROGRESS_EVERY', 0), redirect_stdout(out):
            self.items()
        self.assertIn('Still looking: the folders of .factory', out.getvalue())
        quiet = io.StringIO()  # a look shorter than the interval says nothing (a busy machine cannot make it long)
        with mock.patch.object(uninstall, 'PROGRESS_EVERY', 3600), redirect_stdout(quiet):
            self.items()
        self.assertNotIn('Still looking', quiet.getvalue())

    def test_the_kits_sign_in_copies_and_stand_ins_are_its_own_not_yours(self):
        for rel in (
            'signin/work/.credentials.json',
            'signin/work/.claude.json',
            'runs/c1/r1/.factory/signin/signin/auth.json',
        ):
            f = Path(self.root, '.factory', rel)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('{}')
        items = self.items()
        own = next(i for i in items if i.what.startswith("the kit's own working files in .factory"))
        mine = {Path(p).name for p in own.path}
        self.assertTrue({'.credentials.json', '.claude.json', 'auth.json'} <= mine)
        self.assertFalse(any('signin' in i.what and 'yours' in i.what for i in items))

    def test_several_undos_in_one_run_take_one_typed_token_and_say_what_each_does(self):
        a, b = '.github/ISSUE_TEMPLATE/factory-card.md', 'docs/plan/requirement.md'
        before = self.tree()
        first = self.handle(a)
        both = '%s,%s' % (first, self.handle(b))
        code, text, asked = self.go_back(both)
        self.assertEqual(code, 0, text)
        asked.assert_called_once()
        self.assertEqual(asked.call_args[0][1], first.split(':')[1])  # the first token, once
        self.assertEqual(text.count('Removing '), 2)
        self.assertEqual(set(before) - set(self.tree()), {a, b})
        code, text, asked = self.go_back('%s,1:000000' % first)  # one that is not in the list: nothing at all
        self.assertEqual((code, asked.called), (1, False))


class Kinds(going.Going):
    """Every kind of thing set-up made is in the list: removable, or kept with its reason, or said as not looked at."""

    def line(self, what):
        return ' | '.join(uninstall.say(i) for i in self.items() if what in i.what)

    def test_the_two_marker_lines_in_the_owners_master_document_are_taken_back_and_the_requirements_stay(self):
        prd = self.root / plan.PRD
        prd.write_text(
            '# Mine\n\n%s\n- R1 the owner reads this\n%s\n\nmy closing words\n' % (plan.REQ_BEGIN, plan.REQ_END)
        )
        self.assertIn(
            'kit kept no record', self.line('marker lines')
        )  # no record that the kit added them: kept, said why
        madeby.note_made(self.root, 'master_markers', True)
        item = next(i for i in self.items() if i.what.startswith(plan.PRD + ', the two marker lines'))
        self.assertEqual((item.sure, item.lines), (True, (plan.REQ_BEGIN, plan.REQ_END)))
        self.assertEqual(self.go_back('%d:%s' % (item.slot, uninstall.token(item)))[0], 0)
        self.assertEqual(prd.read_text(), '# Mine\n\n- R1 the owner reads this\n\nmy closing words\n')
        self.assertFalse((self.root / 'docs' / 'kit-made.json').exists())  # nothing else is written for it

    def test_the_owner_section_of_the_readme_the_plan_the_history_and_the_owners_file_are_each_said(self):
        (self.root / 'README.md').write_text('# x\n<!-- factory-owner:begin -->\nowners\n<!-- factory-owner:end -->\n')
        (self.root / 'docs' / 'history' / 'old-way').mkdir(parents=True)
        (self.root / 'docs' / 'history' / 'old-way' / 'PRD.md').write_text('old')
        (self.root / 'docs' / 'plan' / 'mine.md').write_text('my plan')
        (self.root / '.github' / 'CODEOWNERS').write_text('* @owner\n')
        said = ' | '.join(uninstall.say(i) for i in self.items())
        for words in (
            "README.md holds the kit's owner section",
            'files in docs/history, the history a take-over kept',
            'files in docs/plan, the plan',
            "the owners' file .github/CODEOWNERS",
        ):
            self.assertIn(words, said)

    def test_no_line_of_the_list_says_it_takes_all_of_zero_paths_and_a_long_command_is_whole(self):
        for item in self.items():
            self.assertNotIn('(0 paths)', uninstall.say(item), item.what)
        long = uninstall.Item(
            'github',
            'x',
            'gh label delete ' + ' '.join('l%d' % i for i in range(150)),
            False,
            None,
            None,
            '',
            99,
            False,
            (),
            '',
        )
        self.assertIn('l149', uninstall.say(long))  # for the owner to run: the whole command

    def test_with_no_way_to_ask_github_the_kinds_it_holds_are_named_as_not_looked_at(self):
        item = uninstall.listing(self.root, self.cfg, self.home, None, 'run `gh auth login`')[-1]
        said = uninstall.say(item)
        for words in (
            'the page issue',
            'the labels',
            'branches and refs',
            'protection of the main branch',
            'CODEOWNERS',
        ):
            self.assertIn(words, said)
        self.assertIn('run `gh auth login`', said)

    def test_a_slow_github_is_said_while_it_is_asked(self):
        slow = self.runner.issues_all
        self.runner.issues_all = lambda *a, **k: (time.sleep(0.4), slow(*a, **k))[1]
        out = io.StringIO()
        with mock.patch.object(uninstall, 'PROGRESS_EVERY', 0.1), redirect_stdout(out):
            self.items()
        self.assertIn('Still looking: GitHub: the page issue', out.getvalue())


class Stays(going.Going):
    def test_an_owners_file_among_the_sign_in_copies_stays_and_is_named_and_the_folder_is_not_removable(self):
        mine, kit = Path(self.root, '.factory', 'signin', 'MY-NOTES.txt'), Path(self.root, '.factory', 'signin', 'a')
        kit.mkdir(parents=True)
        (kit / '.credentials.json').write_text('{}')
        mine.write_text('my notes')
        items = self.items()
        own = next(i for i in items if i.what.startswith("the kit's own working files in .factory"))
        self.assertIn(kit / '.credentials.json', own.path)  # the copy the kit writes goes
        self.assertNotIn(mine, own.path)  # the owner's file does not
        self.assertIn('MY-NOTES.txt', ' '.join(uninstall.say(i) for i in items))  # and is named
        self.assertFalse([i for i in items if i.what == '.factory/'])  # not an undo that ends in "not empty"
        for i in items:
            if i.what.startswith("the kit's own working files"):
                self.assertEqual(self.go_back('%d:%s' % (i.slot, uninstall.token(i)))[0], 0)
        self.assertEqual(mine.read_text(), 'my notes')
        self.assertFalse((kit / '.credentials.json').exists())

    def test_a_long_removal_says_what_it_is_removing(self):
        runs = Path(self.root, '.factory', 'runs', '7')
        runs.mkdir(parents=True)
        for i in range(300):
            (runs / ('r%03d' % i)).mkdir()
            (runs / ('r%03d' % i) / 'meta.json').write_text('x')
        own = next(i for i in self.items() if i.what.startswith("the kit's own working files in .factory"))
        out = io.StringIO()
        real = Path.unlink
        with (
            mock.patch.object(uninstall, 'PROGRESS_EVERY', 0.05),
            mock.patch.object(Path, 'unlink', lambda p, *a, **k: (time.sleep(0.002), real(p, *a, **k))[1]),
            redirect_stdout(out),
        ):
            uninstall.undo(own)
        self.assertRegex(out.getvalue(), r'Still removing: \d+ of \d+ files of: the kit\'s own working files')
