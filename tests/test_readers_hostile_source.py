"""Source files that a hostile project could write to make a reader stall: a quote that never closes, repeated, used to
send the comment pass back over the line from each one (time that grew with the square of the line)."""

import time
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from readers import rules

LIMIT = 30  # seconds, a backstop against a hang: linear reading of these takes hundredths to a second, a square minutes
C_LIKE = ('JavaScript', 'Java', 'Go', 'Rust', 'Kotlin', 'C#', 'C', 'C++', 'PHP', 'Swift')


class HostileSource(unittest.TestCase):
    def test_quotes_that_never_close_are_read_in_linear_time(self):
        for text in (
            '"\\' * 200000,
            "'\\" * 200000,
            '"\\"' * 150000,
            "'" * 400000,
            '"' + "'" * 400000,
            '`\\' * 1000000,
            '`' * 1000000,
        ):
            for lang in (x for x in C_LIKE if x in rules.RULES):
                start = time.monotonic()
                rules.scan(lang, text.encode())
                self.assertLess(time.monotonic() - start, LIMIT, '%s %r' % (lang, text[:6]))

    def test_a_keyword_and_a_long_run_of_blanks_on_every_line_is_read_in_linear_time(self):
        from readers import scala

        # lines at the reader's own length limit: a pattern with two runs of blanks around an optional bracket went
        # back over each line about a million times
        cases = (('JavaScript', 'import'), ('Ruby', 'require'), ('PHP', 'include'), ('Scala', 'import static'))
        for lang, word in cases:
            line = word + ' \t' * 950 + 'x\n'
            data = (line * 400).encode()
            start = time.monotonic()
            scala.READERS['Scala'](data) if lang == 'Scala' else rules.scan(lang, data)
            self.assertLess(time.monotonic() - start, LIMIT, lang)

    def test_the_jvm_test_reader_and_the_pytest_configuration_reader_are_linear(self):
        from readers import jvmtests, pytestconf

        cases = (
            (jvmtests.plain, '/*\n' * 30000),  # a comment that never ends, over and over
            (jvmtests.plain, '"\\' * 20000),  # a quote that never closes
            (jvmtests.plain, ' ' * 100000 + 'x.'),  # a long run of blanks that is not beside a dot
            (pytestconf.patterns, '\n' * 120000 + 'x'),  # blank lines before a key
        )
        for run, text in cases:
            start = time.monotonic()
            run(text)
            self.assertLess(time.monotonic() - start, LIMIT, '%s %r' % (run.__module__, text[:4]))

    def test_the_import_forms_of_the_build_profiles_are_linear(self):
        import glob
        import json
        from pathlib import Path

        from readers import jvmtests

        root = Path(__file__).resolve().parent.parent
        for path in sorted(glob.glob(str(root / 'profiles' / '*.json'))):
            profile = json.loads(Path(path).read_text())
            if 'imports' not in profile:
                continue
            start = time.monotonic()
            jvmtests.facts('import a.{\n' * 80000, profile)  # a selector list opened and never closed, over and over
            self.assertLess(time.monotonic() - start, LIMIT, path)

    def test_workflow_files_are_read_in_linear_time_and_as_they_were(self):
        import tempfile
        from pathlib import Path

        from readers import workflows

        def run(text):
            root = Path(tempfile.mkdtemp())
            (root / '.github' / 'workflows').mkdir(parents=True)
            (root / '.github' / 'workflows' / 'a.yml').write_text(text)
            start = time.monotonic()
            got = workflows.scheduled_workflows(root), workflows.timed_mergers(root)
            return got, time.monotonic() - start

        usual = 'on:\n  schedule:\n    - cron: \'0 3 * * 1-5\'  # nightly\n    - cron: "*/15 * * * *"\n'
        usual += 'jobs:\n  s: git push\n'
        self.assertEqual(
            run(usual)[0], ([('a.yml', '0 3 * * 1-5', 21), ('a.yml', '*/15 * * * *', 2880)], [('a.yml', '')])
        )
        for text in (
            '\n' * 150000 + 'x',  # blank lines, and no schedule at the end of them
            'schedule:\n' + '\n' * 150000 + 'x',  # a schedule, and blank lines before nothing
            'schedule:\n- cron: x' + ' ' * 30000 + 'y',  # a run of blanks inside a value
            'schedule:\ncron: 1 2 3 4 5\n' + 'gh api ' * 100000,  # a command that never reaches its end
        ):
            self.assertLess(run(text)[1], LIMIT, text[:12])

    def test_the_reading_of_a_jvm_test_file_is_what_it_was(self):
        from readers import jvmtests

        got = jvmtests.plain('a . b  .c /* x\ny */ "s // t" // z\nd')
        self.assertEqual(got, 'a.b.c \n  "s // t"  \nd')  # as before the patterns were changed
        self.assertEqual(jvmtests.plain('x = "q" . y /* c */ . z'), 'x = "q".y.z')

    def test_a_quote_that_does_not_close_keeps_the_rest_of_its_line_and_loses_no_other_line(self):
        for first in ("x = /'/.test(a)", "fn f<'a>() {}"):
            raw = rules.scan('JavaScript', (first + '\nimport b from "c"\n').encode())['raw']
            self.assertEqual([r['mod'] for r in raw], ['c'], first)

    def test_a_string_is_kept_whole_and_a_comment_is_blanked(self):
        text = 'import a from "x//y"; // import z from "gone"\n/* import q from "also" */\nimport b from "c"\n'
        raw = [r['mod'] for r in rules.scan('JavaScript', text.encode())['raw'] if not r.get('commented')]
        self.assertEqual(raw, ['x//y', 'c'])


if __name__ == '__main__':
    unittest.main()
