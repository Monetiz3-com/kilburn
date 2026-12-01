"""The leak pass of `tests/full.py` names a test that passes alone and fails in company, and the file that ran
before it: proved on a planted pair, one file that replaces a standard library function and does not put it back,
and one that needs it."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import full

LEAKS = (
    'import json\nimport unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n'
    '        json.loads = None  # set and never put back\n'
)
NEEDS = (
    'import json\nimport unittest\n\n\nclass B(unittest.TestCase):\n    def test_b(self):\n'
    "        self.assertEqual(json.loads('1'), 1)\n"
)


class TheLeakPass(unittest.TestCase):
    def folder(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'test_a_leaks.py').write_text(LEAKS)
        (tmp / 'test_b_needs.py').write_text(NEEDS)
        self.addCleanup(__import__('shutil').rmtree, tmp, True)
        return tmp

    def test_a_planted_pair_is_named_with_the_file_that_ran_before_it(self):
        found, ran = full.leak_pass(['test_a_leaks', 'test_b_needs'], set(), {}, self.folder(), 2)
        found = [x for x in found if 'leaves' not in x]  # (what the planted file does to the module is the next test)
        self.assertEqual(ran, 6)  # two tests in each of three orders
        forward = [x for x in found if '(forward order, after test_a_leaks)' in x]
        self.assertEqual(len(forward), 1, found)  # the shuffle may put the pair the same way round: one more is fine
        self.assertIn('test_b_needs.B.test_b fails in company', forward[0])
        self.assertIn('passes alone', forward[0])
        self.assertIn('run it again: python3 tests/full.py --pair test_a_leaks,test_b_needs', forward[0])
        self.assertTrue(all('test_b_needs.B.test_b' in x for x in found), found)  # and nothing else is named

    def test_a_failure_in_company_prints_its_first_error_line_in_the_leak_pass_and_in_a_pair(self):
        folder = self.folder()
        found, _ = full.leak_pass(['test_a_leaks', 'test_b_needs'], set(), {}, folder, 2)
        said = [x for x in found if 'fails in company' in x]
        self.assertTrue(said and all(x.endswith(": TypeError: 'NoneType' object is not callable") for x in said), found)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            full.pair(['test_a_leaks', 'test_b_needs'], folder)
        self.assertIn("(after test_a_leaks): TypeError: 'NoneType' object is not callable", out.getvalue())

    def test_a_test_that_fails_alone_too_is_not_a_leak(self):
        found, _ = full.leak_pass(['test_a_leaks', 'test_b_needs'], {'test_b_needs.B.test_b'}, {}, self.folder(), 2)
        self.assertEqual(found, [])

    def test_a_long_order_is_split_into_halves_and_a_short_one_is_not(self):
        names = ['a', 'b', 'c', 'd']
        self.assertEqual(full.halves(names, {n: 1 for n in names}, 4), [names])
        self.assertEqual(full.halves(names, {n: 1000 for n in names}, 4), [['a', 'b'], ['c', 'd']])
        self.assertEqual(full.halves(['a'], {'a': 99999}, 1), [['a']])


SETS = (
    'import re\n\nimport unittest\n\nimport sfk.plan as plan\n\n\nclass S(unittest.TestCase):\n    def test_s(self):\n'
    "        plan.REQ_LINE = re.compile('x')  # a module's setting changed and not put back\n"
)


class ThePairRunsAgain(unittest.TestCase):
    def test_the_two_files_named_run_in_that_order_and_the_failure_is_printed(self):
        import contextlib
        import io

        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, tmp, True)
        (tmp / 'test_a_leaks.py').write_text(LEAKS)
        (tmp / 'test_b_needs.py').write_text(NEEDS)
        said = {}
        for names, code in ((['test_a_leaks', 'test_b_needs'], 1), (['test_b_needs', 'test_a_leaks'], 0)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(full.pair(names, tmp), code, out.getvalue())
            self.assertIn('2 tests run', out.getvalue())
            said[names[0]] = out.getvalue()
        self.assertIn('FAIL: test_b_needs.B.test_b (after test_a_leaks)', said['test_a_leaks'])
        self.assertNotIn('FAIL', said['test_b_needs'])


class ThePairNamesAreFiles(unittest.TestCase):
    def test_a_file_name_with_its_ending_or_a_path_is_taken_and_one_that_is_no_test_file_is_said(self):
        import contextlib
        import io

        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, tmp, True)
        (tmp / 'test_b_needs.py').write_text(NEEDS)
        for name in ('test_b_needs', 'test_b_needs.py', 'tests/test_b_needs.py'):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(full.pair([name], tmp), 0, name)
            self.assertIn('1 tests run, 0 fail', out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(full.pair(['test_halts'], tmp), 2)
        self.assertIn(
            'not a test file: test_halts (a file of the tests, such as test_budget or test_budget.py)',
            out.getvalue(),
        )
        self.assertNotIn('FAIL', out.getvalue())
        (tmp / 'helpers_only.py').write_text('X = 1\n')  # a file with no test in it is not a pass
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(full.pair(['helpers_only'], tmp), 2)
        self.assertIn('no test in helpers_only', out.getvalue())


class ASettingLeftChangedIsSeenWithoutAnyNeighbourFailing(unittest.TestCase):
    """The order-dependent failure that needs a particular neighbour (a later test sets the pattern back, or none runs
    that cares) is found from the test that leaves it: the module's setting after the test is not what it was."""

    def test_a_test_that_leaves_a_modules_setting_changed_is_named(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, tmp, True)
        (tmp / 'test_sets.py').write_text(SETS)
        found, _ = full.leak_pass(['test_sets'], set(), {}, tmp, 1)
        mine = [x for x in found if 'test_sets.S.test_s leaves sfk.plan.REQ_LINE changed' in x]
        self.assertTrue(mine, found)
        self.assertIn('run it again: python3 tests/full.py --pair test_sets', mine[0])

    def test_a_cache_or_a_register_that_grows_is_not_a_setting(self):
        before = full.state()
        from sfk import mergejob

        mergejob.ACTIVITY.append('a status written')
        self.addCleanup(mergejob.ACTIVITY.clear)
        self.assertEqual(full.moved(before, full.state()), [])


ENV = (
    'import os\nimport unittest\n\n\nclass E(unittest.TestCase):\n    def test_e(self):\n        pass\n\n\n'
    "def tearDownModule():  # a module's own tear-down is outside the per-test restore of tests/_paths.py\n"
    "    os.environ['A_SETTING_LEFT_BEHIND'] = '1'  # set and never put back\n"
)


class AnEnvironmentVariableLeftSetIsNamed(unittest.TestCase):
    def test_a_variable_a_test_sets_and_leaves_is_seen_and_one_it_puts_back_is_not(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, tmp, True)
        (tmp / 'test_env_leak.py').write_text(ENV)
        (tmp / 'test_env_ok.py').write_text(
            'import os\nimport unittest\nfrom unittest import mock\n\n\nclass K(unittest.TestCase):\n'
            '    def test_k(self):\n        patch = mock.patch.dict(os.environ, {"PUT_BACK": "1"})\n'
            '        patch.start()\n        self.addCleanup(patch.stop)\n'
        )
        found, _ = full.leak_pass(['test_env_leak', 'test_env_ok'], set(), {}, tmp, 1)
        mine = [x for x in found if 'leaves env.A_SETTING_LEFT_BEHIND changed' in x]
        self.assertTrue(mine, found)
        self.assertFalse([x for x in found if 'PUT_BACK' in x], found)


class TheHelpRunsNothing(unittest.TestCase):
    def test_help_prints_the_usage_and_stops(self):
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(full.main(['--help']), 0)
        self.assertIn('The full set, what a landing runs', out.getvalue())
        self.assertIn('--pair', out.getvalue())

    def test_an_option_it_does_not_know_prints_what_it_is_and_runs_nothing(self):
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(full.main(['--bogus']), 2)
        self.assertIn('unknown option --bogus', out.getvalue())
        for known in ('--all', '--seed', '--leak-slow', '--pair', '-v', '-f', '--only'):
            self.assertIn(known, full.OPTIONS)


class TheOrders(unittest.TestCase):
    def test_the_third_order_is_a_shuffle_that_the_seed_makes_again(self):
        names = ['f%d' % i for i in range(20)]
        one, two, other = full.orders(names, 5), full.orders(names, 5), full.orders(names, 6)
        self.assertEqual([x[0] for x in one], ['forward', 'reverse', 'shuffle-5'])
        self.assertEqual(one[0][1], names)
        self.assertEqual(one[1][1], names[::-1])
        self.assertEqual(one, two)
        self.assertNotEqual(one[2][1], other[2][1])
        self.assertEqual(sorted(one[2][1]), names and sorted(names))


if __name__ == '__main__':
    unittest.main()
