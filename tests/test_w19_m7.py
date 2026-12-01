"""W19 M7: the owner's view of the code map. The page says the reader's own three sentences about main's code, doctor
says the same numbers in one line, adoption builds the map first. Nothing of the map is written to main. Through the
real reader and the real page, doctor and adopt."""

import copy
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import codemap as reader
import test_page
from adoption import adopt
from onboarding import setup
from reporting import pagerender

from fake import CFG
from repo_helpers import commit_all, git_, write
from sfk import page

FILES = {
    'big/pyproject.toml': '[project]\nname="big"\n',
    'big/m.py': 'x = 1\n' * 700,
    'big/test_m.py': 'import unittest\nfrom big import m\n',
    'small/pyproject.toml': '[project]\nname="small"\n',
    'small/n.py': 'y = 1\n' * 600,
    'other/pyproject.toml': '[project]\nname="other"\n',
    'other/blob.min.js': 'x\n',
}


class TheOwnersView(unittest.TestCase):
    setUp = test_page.Page.setUp
    post = test_page.Page.post
    body = test_page.Page.body

    def project(self, files=FILES, **cfg):
        write(self.root, files)
        commit_all(self.root, 'a project')
        git_(self.root, 'push', '-q', 'origin', 'main')
        self.cfg = dict(copy.deepcopy(CFG), project='existing', **cfg)

    def mapped(self):
        """What the plan check or the runner does: build the map of main's head (the page never does)."""
        reader.ensure(str(self.root), 'refs/remotes/origin/main')

    def test_the_page_says_the_readers_three_sentences_with_the_numbers_and_not_its_table(self):
        self.project()
        self.mapped()
        body = self.body()
        self.assertIn('## The code, in numbers', body)
        self.assertIn('The project has 4 areas and about 1,303 lines of code', body)
        self.assertIn('The largest by code are big (702 lines), small (600 lines)', body)
        self.assertIn('2 areas have no tests the factory can find', body)
        self.assertIn('were left out', body)  # how much it could not read
        for later in ('Part', 'Share of the project', 'Changed most'):
            self.assertNotIn(later, body)  # the table and the rest are the reader's, not the page's

    def test_nothing_of_the_map_is_written_to_main_or_the_working_tree(self):
        self.project()
        self.mapped()
        self.body()
        self.assertNotIn('state', git_(self.root, 'status', '--porcelain'))  # the reader's own folder ignores itself
        self.assertNotIn('.factory/state', git_(self.root, 'ls-files'))

    def test_with_the_map_off_the_page_has_no_section(self):
        self.project()
        self.mapped()
        self.cfg['map'] = 'off'
        self.assertNotIn('The code, in numbers', self.body())

    def test_a_page_post_with_no_kept_map_starts_no_build_and_says_so_in_one_plain_line(self):
        self.project()
        built = []
        with mock.patch.object(reader, 'build', side_effect=lambda *a, **k: built.append(a)):
            with mock.patch.object(reader, 'ensure', side_effect=lambda *a, **k: built.append(a)):
                body = self.body()
        self.assertEqual(built, [])  # the reader was never asked to build
        kept = self.root / '.factory' / 'state' / 'map'  # at most the reader's empty folder: no map, no cache
        self.assertEqual([p.name for p in kept.glob('*') if p.name != '.gitignore'] if kept.exists() else [], [])
        self.assertIn('The code has not been mapped yet; it is mapped the next time a plan is checked', body)
        self.assertNotIn('The project has', body)

    def land(self, n=1):
        """What a landing is to the page: another commit on main, fetched."""
        for i in range(n):
            git_(self.root, 'commit', '-q', '--allow-empty', '-m', 'landing %d' % i)
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')

    def test_after_a_landing_the_page_shows_the_newest_kept_map_with_its_age_and_builds_nothing(self):
        self.project()
        self.mapped()
        mapped_at = git_(self.root, 'rev-parse', 'origin/main').strip()[:7]
        self.assertNotIn('As of', self.body())
        built = []
        with mock.patch.object(reader, 'build', side_effect=lambda *a, **k: built.append(a)):
            with mock.patch.object(reader, 'ensure', side_effect=lambda *a, **k: built.append(a)):
                self.land()
                one = self.body()
                self.land()
                two = self.body()
        self.assertEqual(built, [])  # the page still starts no build
        self.assertIn('The project has 4 areas and about 1,303 lines of code', one)  # the kept map's own sentences
        self.assertIn('(As of %s, 1 landing ago;' % mapped_at, one)
        self.assertIn('(As of %s, 2 landings ago;' % mapped_at, two)
        self.assertNotIn('not been mapped', one + two)
        self.mapped()  # a plan check or a grade maps the new head
        self.assertNotIn('As of', self.body())

    def test_a_map_older_than_fifty_landings_is_not_shown(self):
        self.project()
        self.mapped()
        self.land(51)
        self.assertIn('has not been mapped yet', self.body())

    def test_a_reader_that_fails_is_the_same_plain_line_and_the_page_still_posts(self):
        self.project()
        self.mapped()
        with mock.patch.object(reader, 'owner_text', side_effect=OSError('broken')):
            self.assertIn('has not been mapped yet', self.body())

    def test_a_folder_named_to_look_like_markup_cannot_become_markup_on_the_page(self):
        name = 'x<img src=a onerror=b>'
        self.project(dict(FILES, **{name + '/a.py': 'z = 3\n' * 900}))
        self.mapped()
        body, data = page.compute(self.root, self.cfg, self.gh, readings=test_page.CLEAN)
        self.assertIn('x\\<img src=a onerror=b\\>', body)  # every `<` and `>` carries the escape that stops markup
        self.assertNotIn(
            '<img', pagerender.render_html(data, self.cfg)
        )  # the web page escapes the same text its own way
        self.assertIn('The code, in numbers', body)

    def test_doctor_says_the_same_numbers_in_one_line(self):
        self.project()
        said = []
        with mock.patch.object(setup.shutil, 'which', return_value='/bin/gh'), mock.patch.object(setup, 'GitHub') as gh:
            gh.return_value.login.return_value = 'x'
            setup.doctor(dict(self.cfg), said.append, root=self.root)
        self.assertEqual(
            [x for x in said if 'the code:' in x],
            ['info    the code: 4 areas, about 1,303 lines of code; 2 with no tests found; 5 files not read closely'],
            said,
        )

    def test_adoption_builds_the_map_and_says_the_sentences(self):
        self.project()
        said = []
        adopt.run(self.root, dict(self.cfg, test_cmd='true'), self.gh, out=said.append)
        self.assertTrue([x for x in said if x.startswith('adopt: The project has 4 areas')], said)
        self.assertTrue(list((self.root / '.factory' / 'state' / 'map').glob('*/map.json')))


if __name__ == '__main__':
    unittest.main()
