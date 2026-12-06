"""`git grep -E` and `git log -E` use the system's own POSIX regular expressions. glibc accepts `\\b`, `\\w`, `\\s`,
`\\d` and `\\<`; a Mac's does not (it reads `\\b` as the letter b), so a pattern that holds one finds nothing there, in
silence: a script whose only sign of a deploy was `scp ...` reported none. Every pattern the kit hands to git as `-E` is
plain POSIX: this test finds each place that does it, holds the patterns of each to the portable set, and fails on a
new place that is not listed here, so a pattern added later is judged too."""

import ast
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import deploysigns, planmeaning, repo, surfacenames, timed
from namesearch import search

from sfk import setupstops

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
# a backslash only before what means something in a POSIX expression (Python's `re.escape` also writes one before
# a hyphen, a space and a hash, which a Mac may read otherwise), no lone backslash at the end, none inside a bracket
# (a Mac and glibc read it differently), no `(?` group and no lazy quantifier
GNU_ONLY = re.compile(r'(?<!\\)(?:\\\\)*(?:\\[^.\[\]\\()*+?{}|^$]|\\$|\[[^\]]*\\)|\(\?|[*+?}]\?')


def patterns():
    """{file: the patterns it hands to git as -E}: the constants it uses, and a sample of each one it builds."""
    return {
        'freshstart/signscan.py': [deploysigns.LOOSE],
        'freshstart/older.py': [surfacenames.PATTERN, surfacenames.ere('.factory/a-b c#d.json')],
        'freshstart/timed.py': [timed.OUTSIDE],  # not given by `-E` in its own file: it goes through `older.grep`
        'freshstart/repo.py': [repo.PUSH_RULES],  # `git config --get-regexp` reads a POSIX expression too
        'sfk/setupstops.py': [setupstops.ORIGIN_KEYS],
        'freshstart/planmeaning.py': list(planmeaning.GAPS.values()),
        'sfk/codemap.py': ['^Task: %s$' % surfacenames.ere('T1-a.b')],
        'namesearch/search.py': [search.GREP],
    }


def uses_extended_git():
    """The files under scripts/ with a call (or a list that is one) that has 'grep' or 'log' and the flag '-E' among its
    string arguments, or `--get-regexp`. The limit: a pattern built from variables is not followed (the sample of each
    one is in `patterns`, held by hand), and a call that gets its words from a variable is not seen."""
    found = set()
    for path in SCRIPTS.rglob('*.py'):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Call, ast.List)):
                parts = node.args if isinstance(node, ast.Call) else node.elts
                words = [a.value for a in parts if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                if ('-E' in words and ('grep' in words or 'log' in words)) or '--get-regexp' in words:
                    found.add(str(path.relative_to(SCRIPTS)))
    return found


class Portable(unittest.TestCase):
    def test_no_pattern_given_to_git_as_extended_holds_an_escape_or_group_a_mac_lacks(self):
        for where, found in patterns().items():
            for pattern in found:
                self.assertIsNone(
                    GNU_ONLY.search(pattern), '%s hands git a pattern a Mac reads otherwise: %s' % (where, pattern)
                )

    def test_the_patterns_are_found_where_the_kit_hands_them_over_and_a_new_place_is_listed_here(self):
        self.assertEqual(uses_extended_git(), {k for k in patterns() if k != 'freshstart/timed.py'})  # timed: by older

    def test_the_search_that_makes_a_pattern_literal_escapes_only_what_a_pattern_reads(self):
        text = 'a-b c#d~e&f.g[h]'
        self.assertEqual(surfacenames.ere(text), r'a-b c#d~e&f\.g\[h\]')
        self.assertTrue(re.fullmatch(surfacenames.ere(text), text))

    def test_the_guard_sees_what_it_is_there_to_see(self):
        for bad in (
            r'\bscp\b',
            r'a\wb',
            r'x\s+y',
            r'\<word\>',
            r'(?:a|b)',
            r'a.*?b',
            r'\d+',
            r'a\-b',
            r'a\ b',
            r'\#x',
            r'a\/b',
            r'\t',
            r'\n',
            r'\"',
            r'\:',
            'abc\\',  # a lone backslash at the end
            r'[\d]',  # a backslash inside a bracket
            r'[a\-z]',
            r'[^\s,]',
            r'[a\.b]',  # a bracket whose backslash is before a character that is allowed outside one
            r'[x\]]',
        ):
            self.assertIsNotNone(GNU_ONLY.search(bad), bad)
        for good in (
            r'a\.b',
            r'(^|[^A-Za-z0-9_])scp([^A-Za-z0-9_]|$)',
            r'cron\(',
            r'\\b',
            r'\[x\]\{1\}\|\^\$\*\+\?',
            'abc\\\\',  # an escaped backslash at the end
            r'\[a-z\]',  # escaped brackets are not a bracket
        ):
            self.assertIsNone(GNU_ONLY.search(good), good)


class TheTaskIdInTheLogSearch(unittest.TestCase):
    def test_the_id_is_escaped_for_a_posix_expression_before_it_is_searched_for(self):
        from unittest import mock

        from sfk import codemap

        seen = []
        done = mock.Mock(stdout='abc\n')
        with mock.patch.object(codemap, 'git', lambda root, *a, **k: seen.append(a) or done):
            self.assertEqual(codemap.landing('.', 'main', 'T1.a-b+c'), 'abc')
        (grep,) = [x for x in seen[0] if x.startswith('--grep=')]
        self.assertEqual(grep, r'--grep=^Task: T1\.a-b\+c$')  # no backslash before the hyphen, one before `.` and `+`


class Fetches(unittest.TestCase):
    def test_every_fetch_and_pull_of_the_kit_goes_through_the_one_place_that_says_how_git_is_run(self):
        """`sfk.common.safe_git` adds `remote.origin.followRemoteHEAD=never` to a fetch or a pull (git 2.48 and later
        write refs/remotes/origin/HEAD otherwise, and a look that writes nothing then writes into .git): a fetch made
        by `subprocess` directly would not have it."""
        outside = []
        for path in SCRIPTS.rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and getattr(node.func, 'value', None) is not None:
                    if getattr(node.func.value, 'id', '') == 'subprocess':
                        words = [
                            e.value
                            for a in node.args
                            if isinstance(a, ast.List)
                            for e in a.elts
                            if isinstance(e, ast.Constant)
                        ]
                        if 'git' in words[:1] and ('fetch' in words or 'pull' in words):
                            outside.append('%s:%d' % (path.relative_to(SCRIPTS), node.lineno))
        self.assertEqual(outside, [])

    def test_a_fetch_and_a_pull_are_given_the_key_and_a_status_is_not(self):
        from sfk import common

        for sub, given in (('fetch', True), ('pull', True), ('status', False), ('push', False)):
            argv, _ = common.safe_git(['git', '-C', '.', sub, 'origin'])
            self.assertEqual('remote.origin.followRemoteHEAD=never' in argv, given, sub)


if __name__ == '__main__':
    unittest.main()
