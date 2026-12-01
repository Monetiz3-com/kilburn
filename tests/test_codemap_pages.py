"""A list the map cuts says "N of M" and how to see the rest, and the owner's text says what was only counted
(scripts/codemap). Every test builds a real git project and goes through `factory map ...`."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo, many


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        files = {'svc/pyproject.toml': '[project]\nname="svc"\n'}
        files.update(many('svc/src', 96, 'x = 1\n' * 10))
        files.update({'svc/sub/deep%d.py' % i: 'y = %d\n' % i * 5 for i in range(3)})
        cls.r.commit(files)
        assert cls.r.run('build')[0] == 0

    def rows(self, out):
        return [ln.split('|')[1].strip() for ln in out.splitlines() if ln.startswith('| ') and 'File' not in ln[:8]]

    def test_an_area_with_more_files_than_fit_says_how_many_and_pages_with_from(self):
        code, out = self.r.run('show', 'svc', '--area')
        self.assertIn('Files 1 to 40 of 100, largest first; `factory map show svc --from 41`', out)
        first = self.rows(out)
        code, out2 = self.r.run('show', 'svc', '--area', '--from', '41')
        self.assertIn('Files 41 to 80 of 100', out2)
        code, out3 = self.r.run('show', 'svc', '--area', '--from', '81')
        self.assertIn('Files 81 to 100 of 100, largest first, the last of them.', out3)
        seen = first + self.rows(out2) + self.rows(out3)
        self.assertEqual(len(seen), 100)  # nothing twice, nothing missing: every file can be reached
        self.assertEqual(len(set(seen)), 100)

    def test_a_from_past_the_end_says_there_is_nothing_there_not_a_range(self):
        out = self.r.run('show', 'svc', '--area', '--from', '99999')[1]
        self.assertIn('Files: there are only 100, so --from 99999 shows none.', out)
        self.assertNotIn('Files 100 to 100', out)

    def test_a_path_filter_keeps_the_files_under_a_path_or_pattern(self):
        code, out = self.r.run('show', 'svc', '--area', '--match', 'svc/sub')
        self.assertEqual(self.rows(out), ['svc/sub/deep0.py', 'svc/sub/deep1.py', 'svc/sub/deep2.py'])
        self.assertIn('Files 1 to 3 of 3 that match', out)
        code, out = self.r.run('show', 'svc', '--area', '--match', 'svc/src/f00*.py')
        self.assertEqual(len(self.rows(out)), 10)

    def test_a_short_list_is_not_followed_by_a_paging_line(self):
        r = Repo()
        r.commit(many('a/src', 5, 'x = 1\n' * 10))
        r.run('build')
        code, out = r.run('show', 'a', '--area')
        self.assertNotIn('Files 1 to', out)


class CountedNotRead(unittest.TestCase):
    def test_the_owners_text_names_each_language_only_counted_and_its_share_of_the_code_before_any_import_figure(self):
        r = Repo()
        files = {'a/pyproject.toml': '[project]\nname="a"\n'}
        files.update(many('a/src', 4, 'x = 1\n' * 100))
        files['a/tools/run.lua'] = 'print(1)\n' * 300
        files['a/tools/gen.pl'] = 'print 1;\n' * 100
        r.commit(files)
        code, out = r.run('show')
        text = out.split('\n\n')[0]
        self.assertRegex(
            text, r'About \d+% of that code \(Lua and Perl, [\d,]+ lines\) was only counted by size and never read'
        )
        self.assertLess(text.index('never read'), (out + 'Share of the').index('Share of the'))

    def test_a_tiny_share_is_said_as_under_one_percent_not_as_zero(self):
        r = Repo()
        files = {'a/pyproject.toml': '[project]\nname="a"\n'}
        files.update(many('a/src', 40, 'x = 1\n' * 100))
        files['a/tools/run.lua'] = 'print(1)\n' * 12
        r.commit(files)
        text = r.run('show')[1].split('\n\n')[0]
        self.assertIn('Under 1% of that code (Lua, 12 lines) was only counted', text)

    def test_the_doctors_line_says_it_too(self):

        from reporting import codewords

        from sfk import codemap as door

        r = Repo()
        files = {'a/pyproject.toml': '[project]\nname="a"\n'}
        files.update(many('a/src', 4, 'x = 1\n' * 100))
        files['a/tools/run.lua'] = 'print(1)\n' * 300
        r.commit(files)
        r.run('build')
        with mock.patch.object(door, 'ask', return_value=r.map()), mock.patch.object(door, 'on', return_value=True):
            line = codewords.one_line(r.root, {'main': 'main'})
        self.assertRegex(line, r'lines of code, \d+% of it \(Lua\) only counted by size and never read; ')

    def test_the_doctors_line_names_a_tsconfig_it_could_not_read_and_what_that_costs(self):
        from reporting import codewords

        from sfk import codemap as door

        r = Repo()
        files = {'web/tsconfig.json': '{"extends": "@tsconfig/node16/tsconfig.json"}\n'}
        files.update(many('web/src', 4, 'export const a = 1;\n' * 100))
        r.commit(files)
        r.run('build')
        with mock.patch.object(door, 'ask', return_value=r.map()), mock.patch.object(door, 'on', return_value=True):
            line = codewords.one_line(r.root, {'main': 'main'})
        self.assertIn(
            'the map could not read web/tsconfig.json: the reach of TypeScript files under web cannot be told', line
        )

    def test_nothing_is_said_when_every_language_was_read(self):
        r = Repo()
        r.commit(many('a/src', 3, 'x = 1\n' * 100))
        code, out = r.run('show')
        self.assertNotIn('never read', out)


if __name__ == '__main__':
    unittest.main()
