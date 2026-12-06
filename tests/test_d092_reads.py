"""0.9.2, reads on large projects (the design is in the part file D-G1 of the 0.9.2 design): one test for each fault,
written first. Each fault has a test marked `expectedFailure` with its id (the gate stays green, and the test turns
into an "unexpected success" the day the fault is fixed: whoever fixes it removes the mark) and controls beside it that
pass now and must keep passing. The size of a large project is faked by lowering the limit the code holds as a
constant, or by a clock that a search of git advances, never by building a large tree.

KI-57 the search of names is split below what git can do in its time.
KI-58 a name in a large file is asked on a large main as on a small one.
KI-59 `plan check` says which requirements it did not reach and how to go on.
KI-51 `plan open` goes on to the end on a large main in one run.
KI-62 set-up reads the files for deploy signs once.
KI-60 doctor says what it is doing while it reads a large project."""

import contextlib
import io
import shutil
import subprocess
import time
import unittest
import unittest.mock as mock
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_an_arrangement_that_cannot_work as arrangement
from chatstart import names
from freshstart import signscan
from onboarding import setup, steady
from planning import contradiction

from helpers import repo_with_origin, sh
from sfk import adapters, common
from sfk.common import DEFAULTS, FactoryError

OWN = ['Zorbex%03d' % i for i in range(12)]  # names no file of the project holds


def quiet():
    return contextlib.redirect_stderr(io.StringIO())


def land(root, files):
    """One more commit of `files` on main, pushed to the origin and fetched (what the origin holds is what is read)."""
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    sh('git', 'add', '-A', cwd=str(root))
    sh('git', 'commit', '-q', '-m', 'files', cwd=str(root))
    sh('git', 'push', '-q', 'origin', 'HEAD:main', cwd=str(root))
    sh('git', 'fetch', '-q', 'origin', cwd=str(root))


def project(case, files):
    """A project with a commit on main that holds `files`, pushed to its origin; its root. Removed when `case` ends."""
    tmp, root = repo_with_origin()
    case.addCleanup(shutil.rmtree, tmp, True)
    land(root, files)
    return root


def grep_patterns(cmd):
    """How many names one `git grep` of the search of names is asked for (the lines of its pattern file), or None."""
    if cmd[:2] != ['git', 'grep'] or '-f' not in cmd:
        return None
    return len(Path(cmd[cmd.index('-f') + 1]).read_text().split())


class TheSearchOfNamesIsSplitBelowWhatGitCanDo(unittest.TestCase):
    """KI-57 (T1): git's time for a search grows with the names in it and the size of main. A search that exceeds
    CALL_SECONDS is cut and the next run tries a smaller group, but never one smaller than ten, and the size it
    tries is half the length of the group that failed, not half of the size it tried."""

    def setUp(self):
        self.root = project(self, {'docs/known.md': 'Acme Widgets pays.\n'})

    def slow_for_more_than(self, most):
        """A git that cannot search a group of more than `most` names in the time it has (code 124, as `run` says)."""
        real = common.run

        def run(cmd, *a, **k):
            n = grep_patterns(cmd)
            if n is not None and n > most:
                return subprocess.CompletedProcess(cmd, 124, '', '')
            return real(cmd, *a, **k)

        return mock.patch.object(common, 'run', run)

    def runs_to_finish(self, words, most, tries=8):
        """How many runs of the search it takes to give an answer (None: still none after `tries`), and the answer."""
        with self.slow_for_more_than(most), quiet():
            for n in range(1, tries + 1):
                try:
                    return n, names.held(self.root, 'HEAD', words)
                except FactoryError:
                    pass
        return None, None

    def test_a_git_that_is_slow_for_ten_names_is_asked_for_fewer_until_it_answers(self):
        runs, held = self.runs_to_finish(OWN, most=5)
        self.assertIsNotNone(runs, 'still no answer after eight runs: the group stays at ten names')
        self.assertEqual(held, set())

    def test_control_a_git_slow_only_for_a_big_group_answers_in_a_few_runs(self):
        words = ['Zorbex%03d' % i for i in range(120)] + ['Acme Widgets']
        runs, held = self.runs_to_finish(words, most=50)
        self.assertIsNotNone(runs)
        self.assertLessEqual(runs, 4)
        self.assertEqual(held, {'Acme Widgets'})  # a name main holds is found, however the groups fell

    def test_control_the_groups_hold_no_name_inside_another(self):
        groups = names.groups_of(['Acme', 'Acme Corp', 'Beta', 'Gamma Ltd'], 200)
        for g in groups:
            self.assertFalse([w for w in g for x in g if w != x and w in x], g)
        self.assertEqual(sorted(w for g in groups for w in g), ['Acme', 'Acme Corp', 'Beta', 'Gamma Ltd'])


class ANameInALargeFileIsAskedOnALargeMainAsOnASmallOne(unittest.TestCase):
    """KI-58 (T2): on a main read whole a file over MOST_FILE bytes is left out, so a name only in it is asked; on a
    main too large to read, git searches every file, so the same name is held and not asked."""

    BIG = 'Initech Systems ships.\n' + 'x' * 2000
    WORDS = ['Initech Systems', 'Acme Widgets']

    def known(self, whole, files):
        root = project(self, files)
        with (
            mock.patch.object(names, 'MOST_FILE', 1000),
            mock.patch.object(names, 'MOST_ALL', 10**9 if whole else 10),
            quiet(),
        ):
            return names.on_main(root, 'HEAD', self.WORDS)

    def test_a_name_only_in_a_file_over_the_bound_is_asked_on_a_large_main_as_on_a_small_one(self):
        files = {'docs/big.md': self.BIG, 'docs/known.md': 'Acme Widgets pays.\n'}
        small, large = self.known(True, files), self.known(False, files)
        self.assertEqual(small, {'Acme Widgets'})  # the small main asks Initech Systems
        self.assertEqual(large, small)

    def test_control_a_name_in_a_small_file_is_held_on_a_large_main_and_a_small_one(self):
        files = {'docs/small.md': 'Initech Systems ships.\n', 'docs/known.md': 'Acme Widgets pays.\n'}
        for whole in (True, False):
            self.assertEqual(self.known(whole, files), {'Initech Systems', 'Acme Widgets'}, whole)

    def test_control_a_name_in_a_vendored_folder_is_asked_on_both(self):
        files = {'vendor/lib.md': 'Initech Systems ships.\n', 'docs/known.md': 'Acme Widgets pays.\n'}
        for whole in (True, False):
            self.assertEqual(self.known(whole, files), {'Acme Widgets'}, whole)


class TheTwoWaysOfLookingUpNamesOnMainGiveTheSameAnswer(unittest.TestCase):
    """The oracle of the rewrite of the search (KI-57, KI-58, KI-51): main read whole and main searched by git, for
    words and links of every shape, give the same set. The rewrite keeps every case below."""

    WORDS = [
        'Initech Systems',
        'Acme Widgets',
        'Wayne Industries',
        'Z\u00fcrich Ltd',
        'https://example.org/a/b?x=1',
        'dev' + chr(64) + 'example.org',
        'Acme',
        'Globex Corp',
        'Hooli',
        'Pied Piper',
    ]
    FILES = {
        'docs/a.md': 'Wayne Industries, founded in Gotham.\n',  # a name before a comma
        'docs/b.md': 'Contact: Z\u00fcrich Ltd (head office).\n',  # not ASCII, in brackets
        'docs/c.md': 'See https://example.org/a/b?x=1 and mail dev'
        + chr(64)
        + 'example.org.\n',  # a link and an address
        'docs/d.md': 'AcmeWidgets and Acme-Widgets are not the name.\nHooli.\n',  # a word inside another, a full stop
        'docs/bin.dat': 'Globex Corp\0 is in a file with a NUL\n',  # binary: left out by both
        'vendor/x.md': 'Pied Piper\n',  # a vendored folder: left out by both
        'package-lock.json': 'Initech Systems\n',  # a lock file: left out by both
    }

    def held(self, whole):
        root = project(self, self.FILES)
        with mock.patch.object(names, 'MOST_ALL', 10**9 if whole else 10), quiet():
            return names.on_main(root, 'HEAD', self.WORDS) & set(self.WORDS)  # the read whole holds more: unasked

    def test_main_read_whole_and_main_searched_by_git_hold_the_same_words(self):
        small, large = self.held(True), self.held(False)
        self.assertEqual(large, small)
        self.assertIn('Wayne Industries', small)
        self.assertIn('Z\u00fcrich Ltd', small)
        self.assertIn('https://example.org/a/b?x=1', small)
        self.assertNotIn('Pied Piper', small)
        self.assertNotIn('Globex Corp', small)


class PlanCheckSaysWhichRequirementsItDidNotReach(unittest.TestCase):
    """KI-59 (T3): past its time limit the search of the code for what the plan calls new says how many requirements it
    searched, not which it left, and gives no way to go on: a second run starts again at the first."""

    def claims(self, n):
        return {'R-%d' % i: 'alpha%d, beta%d' % (i, i) for i in range(1, n + 1)}

    def run_notes(self, root, claims, asked, each=25):
        now = [0.0]

        def ask(root_, ref, kind, words):
            asked.append(words)
            now[0] += each  # each search takes twenty-five seconds: two requirements fill the minute
            return {'hits': []}

        with (
            mock.patch.object(contradiction.time, 'monotonic', lambda: now[0]),
            mock.patch.object(contradiction.codemap, 'ask', ask),
        ):
            return contradiction.notes(root, 'HEAD', claims)

    def test_the_note_names_the_requirements_it_did_not_reach_and_says_how_to_go_on(self):
        root = project(self, {'a.txt': 'x\n'})
        (note,) = self.run_notes(root, self.claims(10), [])
        self.assertIn('2 of 10', note)
        for left in ('R-3', 'R-7', 'and 3 more'):  # the first five that were not reached, then how many more
            self.assertIn(left, note)
        self.assertIn('Run the same command again to go on', note)
        (nowhere,) = self.run_notes('/nowhere', self.claims(10), [])  # no repository: nothing is kept, none promised
        self.assertNotIn('again', nowhere)

    def test_a_second_run_goes_on_from_the_requirements_the_first_one_searched(self):
        root = project(self, {'a.txt': 'x\n'})
        first, second = [], []
        self.run_notes(root, self.claims(10), first)
        self.run_notes(root, self.claims(10), second)
        self.assertEqual(first[0], ['alpha1'])
        self.assertNotIn(['alpha1'], second)  # what the first run searched is not searched again
        self.assertIn(['alpha3'], second)

    def test_control_a_check_that_ends_in_time_says_nothing_of_a_limit_and_names_no_one(self):
        asked = []
        self.assertEqual(self.run_notes('/nowhere', self.claims(2), asked, each=1), [])
        self.assertEqual(len(asked), 4)

    def test_control_the_note_says_how_many_were_checked(self):
        (note,) = self.run_notes('/nowhere', self.claims(10), [])
        self.assertIn('stopped at its time limit of 60 seconds after 2 of 10 requirements', note)


class APassOverMainIsChargedToTheClock:
    """Every `git grep` that starts costs `seconds` on a clock the test holds (what a main too large to read costs)."""

    def __init__(self, seconds):
        self.now, self.seconds, self.passes = [0.0], seconds, 0

    def __enter__(self):
        charge = self

        def charging(outer):
            class Popen(outer):
                def __init__(self, args, *a, **k):
                    if isinstance(args, (list, tuple)) and args and args[0] == 'git' and 'grep' in args:
                        charge.now[0] += charge.seconds
                        charge.passes += 1
                    super().__init__(args, *a, **k)

            return Popen

        self.patches = [
            mock.patch.object(subprocess, 'Popen', charging(subprocess.Popen)),
            mock.patch.object(adapters, 'CommandPopen', charging(adapters.CommandPopen)),  # the project's commands
            mock.patch.object(names, 'CLOCK', lambda: self.now[0]),
        ]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()


class PlanOpenGoesOnToTheEndOnALargeMainInOneRun(unittest.TestCase):
    """KI-51 (T4): the names are looked up in main a group at a time, each group one pass of git over all of main,
    and a run has ALL_SECONDS in all: a main that needs more passes than fit needs a second run ("Run the same command
    again to go on")."""

    def setUp(self):
        self.root = project(
            self, {'docs/known.md': 'Acme Widgets pays. Alpha Beta Gamma Delta Epsilon Zeta Eta Theta.\n'}
        )
        self.words = ['Zorbex%03d' % i for i in range(8)]  # a plan repeats names main does not hold
        self.hard = [
            'Theta Alpha',
            'Eta Beta',
            'Zeta Gamma',
            'Epsilon Delta',
            'Delta Theta',
            'Gamma Eta',
            'Beta Zeta',
            'Alpha Alpha',
        ]

    def lookup(self, seconds_in_all, group, words=None):
        with (
            APassOverMainIsChargedToTheClock(4) as clock,
            mock.patch.object(names, 'ALL_SECONDS', seconds_in_all),
            mock.patch.object(names, 'GROUP', group),
            quiet(),
        ):
            return names.held(self.root, 'HEAD', words or self.words), clock.passes

    def test_eight_names_none_of_them_on_main_are_looked_up_in_one_run_within_ten_seconds(self):
        held, passes = self.lookup(10, 1)
        self.assertEqual(held, set())
        self.assertLessEqual(passes, 2)

    def test_control_with_time_enough_the_same_lookup_finishes_and_holds_nothing(self):
        held, passes = self.lookup(1000, 1, self.hard)  # names whose words main holds: each needs a pass of its own
        self.assertEqual(held, set())
        self.assertEqual(passes, 9)  # the prefilter, then eight groups of one

    def test_control_a_run_that_runs_out_says_how_far_it_got_and_how_to_go_on(self):
        with self.assertRaises(FactoryError) as why:
            self.lookup(10, 1, self.hard)  # names the prefilter cannot rule out: passes of git, and the budget ends
        self.assertIn('Run the same command again to go on', str(why.exception))
        self.assertIn('of 8 names are looked up', str(why.exception))


class SetUpReadsTheFilesForDeploySignsOnce(unittest.TestCase):
    """KI-62 (T5): the read of the files for deploy signs is kept in one slot whose key holds the settings' own
    `approval_store`; set-up asks first with the answers (no store yet) and then with the settings (a store), over and
    over, and each change of key reads the whole project again."""

    def setUp(self):
        self.root = project(self, {'src/app.py': 'x = 1\n', 'deploy/run.sh': 'kubectl apply -f x\n'})
        signscan.CACHE[:] = []

    def reads_of(self, calls):
        with mock.patch.object(signscan, '_listed', wraps=signscan._listed) as listed:
            for cfg in calls:
                signscan.signs(self.root, cfg)
        return listed.call_count

    def test_asking_with_the_answers_then_with_the_settings_then_with_the_answers_reads_once(self):
        store = {'approval_store': '../.factory-records/widgets/approvals'}
        self.assertEqual(self.reads_of([{}, store, {}, store]), 1)

    def test_a_whole_set_up_of_an_existing_project_reads_the_files_once(self):
        case = arrangement.TheReachIsAskedWhereSetUpWouldStopForIt(
            'test_a_typed_no_to_the_question_is_the_record_and_set_up_goes_to_its_end'
        )
        case.setUp()
        self.addCleanup(case.doCleanups)
        with mock.patch.object(signscan, '_listed', wraps=signscan._listed) as listed:
            code, _, stop = case.run_('no')
        self.assertEqual((code, stop), (0, ''))  # set-up went to its end
        self.assertEqual(listed.call_count, 1)

    def test_control_asking_again_with_the_same_settings_does_not_read_again(self):
        store = {'approval_store': '../.factory-records/widgets/approvals'}
        self.assertEqual(self.reads_of([store, store, store]), 1)

    def test_control_a_changed_file_is_read_again(self):
        self.assertEqual(self.reads_of([{}]), 1)
        land(self.root, {'deploy/run.sh': 'terraform apply\n'})
        self.assertEqual(self.reads_of([{}]), 1)


class DoctorSaysWhatItIsDoingWhileItReadsALargeProject(unittest.TestCase):
    """KI-60 (T6): `working` says "doctor: ..." on stderr after three seconds, but wraps two steps of doctor; the step
    that lists the source files no test gate guards (a walk of every tracked file) and the others are silent."""

    def setUp(self):
        self.root = project(self, {'src/app.py': 'x = 1\n'})
        self.cfg = dict(DEFAULTS, repo='acme/widgets', main='main')

    def slow(self, module, name, seconds=1.0):
        real = getattr(module, name)

        def run(*a, **k):
            time.sleep(seconds)
            return real(*a, **k)

        return mock.patch.object(module, name, run)

    def doctor_said(self, *patches, delay=0.2):
        """What doctor says on stderr when three seconds are shortened to a fifth of one (`delay`: the control that says
        nothing keeps the real three, so a busy machine's slow honest step is not taken for a slow one)."""
        from freshstart import duties

        from sfk import gates

        by_name = {'gates': (gates, 'uncovered'), 'duties': (duties, 'page_lines')}
        err = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(steady.working.__wrapped__, '__defaults__', (delay, 10.0)))
            stack.enter_context(mock.patch.object(setup, 'check_setup', lambda *a, **k: 0))
            stack.enter_context(mock.patch.object(setup, 'timer_problems', lambda *a, **k: 0))
            for p in patches:
                stack.enter_context(self.slow(*by_name[p]))
            stack.enter_context(contextlib.redirect_stderr(err))
            setup.doctor_lines(self.cfg, lambda line: None, self.root)
        return err.getvalue()

    def test_the_walk_of_the_files_no_test_gate_guards_says_it_is_going(self):
        said = self.doctor_said('gates')
        self.assertIn('gate', said.lower(), 'a step of a second said nothing: %r' % said)

    def test_control_a_step_that_is_wrapped_says_its_line_after_the_delay(self):
        said = self.doctor_said('duties')
        self.assertIn('doctor: looking through the files for what could put the project live (still going)', said)

    def test_control_a_quick_doctor_says_nothing(self):
        self.assertEqual(self.doctor_said(delay=3.0), '')


if __name__ == '__main__':
    unittest.main()
