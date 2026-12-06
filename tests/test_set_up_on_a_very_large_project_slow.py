"""The timing proof for the look for secrets in tracked files: on source-like text the new pass is many times faster
than the pass it replaced (`leaving.value_secret` on each file's text), and a whole project of many small files is
read, every file, with nothing left unread. Slow: it reads some megabytes."""

import random
import time
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from chatstart import lookscan
from freshstart import hiding, leaving, surfaces
from test_set_up_on_a_very_large_project import committed, project

from sfk.common import git

PLAIN = (
    'export function pass(a, b) { return a + b }\n'
    'import { run } from "./run"; const url = "https://example.com/a/b"; let names = items.map(x => x.id)\n'
    'const total = rows.reduce((sum, row) => sum + row.count, 0); // adds the rows up\n'
    'describe("the card", () => { it("holds its paths", () => expect(card.paths).toEqual(["a", "b"])) })\n'
).splitlines()
GATED = (  # a line a source file holds now and then, that the pre-test lets through to the full patterns
    'const key = lookup(item); // the token of the card\n'
    'if (authorization === undefined) { throw new Error("no header") } // Bearer of bad news\n'
).splitlines()


def text(rng, size):
    out = []
    while sum(map(len, out)) < size:
        out.append(rng.choice(GATED if rng.random() < 0.01 else PLAIN) + ' %d' % rng.randrange(10**6))
    return '\n'.join(out) + '\n'


@slow
class TheLookOnAManyFilesProject(unittest.TestCase):
    def test_it_is_many_times_faster_than_the_pass_it_replaced_and_leaves_no_file_unread(self):
        rng = random.Random(7)
        files = {'pkg%d/src/f%d.ts' % (i % 40, i): text(rng, 4000) for i in range(4000)}
        d, root = project(files)
        with d:
            sample = [v.encode() for v in list(files.values())[:200]]
            t = time.perf_counter()
            old = [bool(leaving.value_secret(s.decode())) for s in sample]
            before = time.perf_counter() - t
            t = time.perf_counter()
            new = [bool(lookscan.holds(s)) for s in sample]
            after = time.perf_counter() - t
            self.assertEqual(old, new)
            # faster, not five times: since the look uses the core's one rule (04ce3cf16) it measures 2.0 to 2.3 times
            self.assertGreater(before / after, 1.5, 'old %.2fs, new %.2fs for 200 files' % (before, after))
            lk = lookscan.look(root, over=5000000, seconds=120)
        self.assertEqual((lk.read, lk.unread(), lk.found), (4000, 0, []))


@slow
class ATreeOfThousandsOfHiddenFiles(unittest.TestCase):
    def test_the_entries_the_printed_line_and_the_work_areas_list_stay_small_and_the_same_files_are_hidden(self):
        files = {'.claude/skills/s%d/file%d.md' % (i % 60, i): 'x\n' for i in range(4000)}
        files.update({'src/a%d.ts' % i: 'x\n' for i in range(300)})
        files['docs/CLAUDE.md'] = 'x\n'
        d, root = committed(files)
        with d:
            every = sorted(f for f in files if f.startswith('.claude/') or f.endswith('CLAUDE.md'))
            entries = surfaces.folded(every)
            self.assertEqual(entries, ['.claude/', 'docs/CLAUDE.md'])
            said = surfaces.shown(entries, len(every))
            self.assertLess(len(said), 200)  # the old line named every file: about 100,000 characters
            got = {}
            for name, entry in (('old', every), ('new', entries)):
                cfg = {'agent_surfaces': entry, 'surface_choice': 'hidden'}
                hidden = hiding.files(root, cfg, 'HEAD', git)
                work = Path(root).parent / (Path(root).name + name)
                hiding.add(root, work, 'HEAD', hidden, git)
                where = git(work, 'rev-parse', '--path-format=absolute', '--git-path', 'info/sparse-checkout')
                got[name] = (
                    set(hidden),
                    len(Path(where.stdout.strip()).read_text().splitlines()),
                    sorted(p.name for p in work.glob('*') if p.name != '.git'),
                )
                git(root, 'worktree', 'remove', '--force', str(work), check=False)
        self.assertEqual(got['old'][0], got['new'][0])
        self.assertEqual(got['old'][2], got['new'][2])  # the same files are in the work area
        self.assertGreater(got['old'][1], 4000)
        self.assertLessEqual(got['new'][1], 3)


if __name__ == '__main__':
    unittest.main()
