"""The stored analysis and what code says about it with no model (the store): `analysis status` through the real
entry, on a project of three areas whose map is built. A paragraph is stale when a file it lists changed; a file outside
every paragraph changes nothing; a renamed file with the same content id stays fresh; a record that is half written, or
for an area the map does not have, is not counted."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import store

ROOT = Path(__file__).resolve().parent.parent
FACTORY = str(ROOT / 'scripts' / 'factory.py')


def body(area):
    """600 lines of code of its own (an area under 500 lines is merged, a copy of another's is not an area)."""
    return ''.join('def %s_%d():\n    return %d\n' % (area, i, i) for i in range(300))


def sh(folder, *args):
    r = subprocess.run(['git', *args], cwd=str(folder), capture_output=True, text=True, check=True)
    return r.stdout.strip()


def analysis(folder, *args):
    """What `analysis status` says, as the package answers it (the command line's entry for it is a part of its own)."""
    from analysis import report

    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = report.status(str(folder), list(args))
    return code, out.getvalue().strip()


def factory(folder, *args):
    r = subprocess.run([sys.executable, FACTORY, *args], cwd=str(folder), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


class Project:
    """Three areas (api, web, core), each with a build file and a code file."""

    def __init__(self):
        self.root = Path(tempfile.mkdtemp())
        sh(self.root, 'init', '-q', '.')
        sh(self.root, 'config', 'user.email', 'a@b')
        sh(self.root, 'config', 'user.name', 'x')
        (self.root / '.git' / 'info' / 'exclude').write_text(
            '.factory/state/\n'
        )  # the kept map and analysis: untracked
        for a in ('api', 'web', 'core'):
            (self.root / a / 'src').mkdir(parents=True)
            (self.root / a / 'package.json').write_text('{"name": "%s"}\n' % a)
            (self.root / a / 'src' / 'm.py').write_text(body(a))
            (self.root / a / 'src' / 'other.py').write_text('x = %r\n' % a)
        self.commit('first')

    def commit(self, message):
        sh(self.root, 'add', '-A')
        sh(self.root, 'commit', '-q', '-m', message)
        return sh(self.root, 'rev-parse', 'HEAD')

    def areas(self):
        factory(self.root, 'map', 'build')
        top = json.loads(next(self.root.glob('.factory/state/map/*/map.json')).read_text())
        return [a['id'] for a in top['areas']]

    def describe(self, area, *paths, at=None):
        """A kept paragraph of `area` listing `paths` as they are at HEAD."""
        held = store.blobs(self.root, 'HEAD')
        store.write(
            self.root,
            area,
            {
                'area': area,
                'paragraphs': [
                    {
                        'text': 'what %s does' % area,
                        'verdict': 'checked',
                        'files': [{'path': p, 'blob': held[p]} for p in paths],
                        'commit': at or sh(self.root, 'rev-parse', 'HEAD'),
                        'quotes': [{'path': paths[0], 'quote': 'def x():'}],
                    }
                ],
            },
        )

    def status(self):
        self.areas()
        return analysis(self.root, 'status')


class TheStoreSaysWhatIsStale(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.areas = self.p.areas()
        self.assertEqual(sorted(self.areas), ['api', 'core', 'web'], self.areas)
        for a in self.areas:
            self.p.describe(a, '%s/src/m.py' % a)

    def test_all_three_described_and_nothing_changed_is_all_fresh(self):
        self.assertEqual(self.p.status(), (0, '3 of 3 areas described; 3 paragraphs: 3 fresh, 0 stale.'))

    def test_a_changed_file_turns_exactly_the_paragraphs_that_list_it_stale(self):
        (self.p.root / 'web/src/m.py').write_text(body('web') + 'y = 1\n')
        self.p.commit('web changed')
        self.assertEqual(self.p.status()[1], '3 of 3 areas described; 3 paragraphs: 2 fresh, 1 stale.')
        held = store.blobs(self.p.root, 'HEAD')
        flags = {a: store.fresh(store.read(self.p.root, a)['paragraphs'][0], held) for a in self.areas}
        self.assertEqual(flags, {'api': True, 'web': False, 'core': True})

    def test_a_file_outside_every_paragraph_changes_nothing(self):
        (self.p.root / 'api/src/other.py').write_text('x = "changed"\n')
        self.p.commit('a file nobody described')
        self.assertEqual(self.p.status()[1], '3 of 3 areas described; 3 paragraphs: 3 fresh, 0 stale.')

    def test_a_renamed_file_with_the_same_content_id_stays_fresh_and_a_changed_one_at_its_path_does_not(self):
        sh(self.p.root, 'mv', 'api/src/m.py', 'api/src/renamed.py')
        self.p.commit('renamed, content kept')
        self.assertEqual(self.p.status()[1], '3 of 3 areas described; 3 paragraphs: 3 fresh, 0 stale.')
        (self.p.root / 'api/src/renamed.py').write_text(body('api') + 'z = 1\n')
        self.p.commit('then changed')
        self.assertEqual(self.p.status()[1], '3 of 3 areas described; 3 paragraphs: 2 fresh, 1 stale.')

    def test_a_file_whose_content_moved_to_another_file_and_whose_own_changed_is_stale(self):
        """The same blob elsewhere in the tree does not make a changed file at its own path fresh."""
        (self.p.root / 'web/src/m.py').write_text(
            (self.p.root / 'api/src/m.py').read_text()
        )  # web now holds api's blob
        self.p.commit('web holds what api holds')
        self.assertIn('2 fresh, 1 stale', self.p.status()[1])

    def test_a_half_written_record_and_one_for_no_area_are_not_counted(self):
        (store.folder(self.p.root) / 'web.json').write_text('{"paragraphs": [{"text": "cut off')
        store.write(self.p.root, 'nowhere', {'paragraphs': [{'text': 't', 'files': []}]})
        (store.folder(self.p.root) / '.write-leftover').write_text('half')
        self.assertEqual(self.p.status()[1], '2 of 3 areas described; 2 paragraphs: 2 fresh, 0 stale.')

    def test_a_record_keeps_the_commit_it_was_written_at(self):
        first = sh(self.p.root, 'rev-parse', 'HEAD')
        (self.p.root / 'api/src/other.py').write_text('x = 2\n')
        self.p.commit('later')
        self.p.status()
        self.assertEqual(store.read(self.p.root, 'api')['paragraphs'][0]['commit'], first)  # reading never rewrites it

    def test_without_a_built_map_it_says_so_in_words(self):
        fresh = Project()
        code, said = analysis(fresh.root, 'status')
        self.assertEqual(code, 1)
        self.assertIn('No map is built', said)
        self.assertIn('factory map build', said)

    def test_an_area_id_that_is_not_a_file_name_is_refused_on_write(self):
        with self.assertRaises(ValueError):
            store.write(self.p.root, '../escape', {'paragraphs': []})


if __name__ == '__main__':
    unittest.main()
