"""`factory plan check` with the REAL reader (`scripts/codemap`) on a real git repository: nothing stood in."""

import unittest

import test_plan_map as pm

CODE = {
    'src/billing/invoice.py': 'def post_entry(x):\n    return x\n' * 50,
    'src/billing/rates.py': 'RATE = 1\n',
    'src/web/page.py': 'from src.billing import invoice\n\n\ndef show():\n    return invoice.post_entry(1)\n',
}


def check(paths, cfg=None, **kw):
    return pm.run_check(paths, cfg, reader='real', code=CODE, **kw)


class TheRealReaderHoldsAPlan(unittest.TestCase):
    def test_with_the_map_on_good_paths_pass_and_the_lines_are_counted_from_the_real_files(self):
        code, text = check(['src/billing/'], {'map': 'on'})
        self.assertEqual(code, 0, text)
        self.assertIn('task A covers 101 lines of existing code in 1 area(s)', text)

    def test_with_the_map_on_a_misspelt_folder_is_refused_with_the_closest_one(self):
        code, text = check(['src/billng/**'], {'map': 'on'})
        self.assertEqual(code, 1, text)
        self.assertIn('"src/billng/**" matches no file', text)
        self.assertIn('src/billing', text)

    def test_a_file_the_task_creates_passes_says_where_and_nobody_is_asked_who_uses_it(self):
        made = {'paths': ['src/web/export.py', 'jobs/nightly.py'], 'creates': ['src/web/export.py', 'jobs/nightly.py']}
        code, text = check(['src/billing/rates.py'], {'map': 'on'}, extra=made)
        self.assertEqual(code, 0, text)  # also in a folder that does not exist yet: a task may make one
        self.assertIn('"src/web/export.py" matches nothing yet (it will be created inside src/web)', text)
        self.assertIn(
            '"jobs/nightly.py" matches nothing yet (it will be created inside the top folder; makes new', text
        )
        self.assertNotIn('cannot tell who uses', text)
        code, text = check(['src/billing/rates.py'], {'map': 'on'}, extra={'paths': ['src/web/export.py']})
        self.assertEqual(code, 1, text)
        self.assertIn('If the task creates it, list it under "creates" too', text)

    def test_on_an_adopted_project_auto_holds_a_plan_too_and_passes_a_good_one(self):
        self.assertEqual(check(['src/billing/'], {'map': 'auto'})[0], 0)
        self.assertEqual(check(['src/billng/**'], {'map': 'auto'})[0], 1)

    def test_the_default_limit_refuses_a_task_that_names_more_than_twenty_thousand_lines_of_code(self):
        big = dict(CODE, **{'src/big/module.py': 'x = 1\n' * 21000})
        code, text = pm.run_check(['src/big/'], {'map': 'on'}, reader='real', code=big)
        self.assertEqual(code, 1, text)
        self.assertIn('may change 21,000 lines of existing code', text)
        self.assertEqual(pm.run_check(['src/billing/'], {'map': 'on'}, reader='real', code=big)[0], 0)

    def test_a_task_that_names_a_copy_of_a_big_file_is_held_to_the_limit_as_the_file_itself_would_be(self):
        twin = dict(
            CODE, **{'aaa/big.py': 'x = 1\n' * 24000, 'src/core/big.py': 'x = 1\n' * 24000}
        )  # the same bytes twice
        code, text = pm.run_check(['src/core/big.py'], {'map': 'on'}, reader='real', code=twin)  # the copy is named
        self.assertEqual(code, 1, text)
        self.assertIn('may change 24,000 lines of existing code', text)
        code, text = pm.run_check(['aaa/big.py', 'src/core/big.py'], {'map': 'on'}, reader='real', code=twin)
        self.assertIn('may change 24,000 lines of existing code', text)  # both named: the one content, once

    def test_a_listed_path_in_a_mistyped_folder_is_refused_with_both_names(self):
        paths = ['src/biling/invoice_pdf.py']
        code, text = pm.run_check(paths, {'map': 'on'}, reader='real', code=CODE, creates=paths)
        self.assertEqual(code, 1, text)
        self.assertIn('the new folder biling looks like billing', text)
        self.assertIn('list src/biling/ itself under "creates"', text)

    def test_a_meant_new_folder_is_accepted_and_the_note_names_the_folder_that_exists_and_the_new_ones(self):
        paths = ['src/billing/pdf/render/page.py', 'src/reports/summary.py']
        code, text = pm.run_check(paths, {'map': 'on'}, reader='real', code=CODE, creates=paths)
        self.assertEqual(code, 0, text)
        made = 'matches nothing yet (it will be created inside'
        self.assertIn('"src/billing/pdf/render/page.py" %s src/billing; makes new folder pdf/render)' % made, text)
        self.assertIn('"src/reports/summary.py" %s src; makes new folder reports)' % made, text)

    def test_a_look_alike_of_a_folder_with_a_space_in_its_name_is_found(self):
        code = dict(CODE, **{'lib/my billing/rates.py': 'RATE = 1\n'})
        paths = ['lib/my biling/new.py']
        out = pm.run_check(paths, {'map': 'on'}, reader='real', code=code, creates=paths)
        self.assertEqual(out[0], 1, out[1])
        self.assertIn('the new folder my biling looks like my billing', out[1])

    def test_real_pairs_like_import_beside_export_and_app_beside_api_are_refused_and_listing_the_folder_passes(self):
        code = dict(CODE, **{'src/export/a.py': 'A = 1\n', 'lib/api/x.py': 'X = 1\n'})
        for folder, beside in (('src/import', 'export'), ('lib/app', 'api')):
            paths = [folder + '/new.py']
            out = pm.run_check(paths, {'map': 'on'}, reader='real', code=code, creates=paths)
            self.assertEqual(out[0], 1, out[1])
            self.assertIn('looks like %s' % beside, out[1])
            self.assertIn('list %s/ itself under "creates"' % folder, out[1])  # the way through, said plainly
            listed = [folder + '/', folder + '/new.py']
            self.assertEqual(pm.run_check(listed, {'map': 'on'}, reader='real', code=code, creates=listed)[0], 0)

    def test_a_file_a_later_commit_removed_is_refused_naming_the_commit_that_took_it_away(self):
        code, text = pm.run_check(
            ['src/billing/rates.py'], {'map': 'on'}, reader='real', code=CODE, gone=['src/billing/rates.py']
        )
        self.assertEqual(code, 1, text)
        self.assertIn('"src/billing/rates.py" matches no file', text)
        self.assertIn('the last commit to touch it was ', text)
        self.assertIn('Remove src/billing/rates.py', text)

    def test_listing_the_look_alike_folder_itself_says_it_is_meant(self):
        paths = ['src/biling/', 'src/biling/invoice_pdf.py']
        self.assertEqual(pm.run_check(paths, {'map': 'on'}, reader='real', code=CODE, creates=paths)[0], 0)

    def test_on_a_new_project_auto_is_off_until_main_holds_source_and_on_after(self):
        from helpers import repo_with_origin
        from repo_helpers import git_
        from sfk import codemap
        from sfk.common import DEFAULTS

        tmp, root = repo_with_origin()
        git_(root, 'rm', '-q', 'app.py')
        (root / 'README.md').write_text('hello\n')
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'only a readme')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        cfg = dict(DEFAULTS, project='new', map='auto')
        self.assertFalse(codemap.on(cfg, root))  # a new project whose main holds no source: no map
        (root / 'src').mkdir()
        (root / 'src/a.py').write_text('x = 1\n')
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'first landing')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertTrue(codemap.on(cfg, root))
        self.assertFalse(codemap.on(dict(cfg, map='off'), root))

    def test_files_the_reader_only_counts_do_not_switch_auto_on_and_a_pass_asks_git_once(self):
        from unittest import mock

        from helpers import repo_with_origin
        from repo_helpers import git_
        from sfk import codemap, common
        from sfk.common import DEFAULTS

        tmp, root = repo_with_origin()
        git_(root, 'rm', '-q', 'app.py')
        for name in ('Dockerfile', 'Makefile', 'run.sh', 'bill.lua'):
            (root / name).write_text('x\n')
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'scripts only')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        cfg = dict(DEFAULTS, project='new', map='auto')
        calls = []
        real = common.run

        def counting(cmd, *a, **k):
            calls.append(cmd)
            return real(cmd, *a, **k)

        @common.one_pass
        def a_pass():
            return [codemap.on(cfg, root) for _ in range(5)]

        with mock.patch.object(common, 'run', counting):
            self.assertEqual(a_pass(), [False] * 5)  # counted languages only: the map stays off
        self.assertEqual(len([c for c in calls if 'ls-tree' in c]), 1)  # five asks, one `git ls-tree`
        (root / 'tool.py').write_text('x = 1\n')
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'a python file')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertTrue(codemap.on(cfg, root))

    def test_on_a_new_project_a_later_wave_is_held_against_what_an_earlier_wave_built(self):
        """Wave 1 has landed code on main; wave 2, in the same plan, names a folder that is not there."""
        import json

        import test_plan as tp

        later = tp.wave([tp.task('C', ['R-2'], paths=['src/billng/**'])])
        more = dict(CODE, **{'docs/plan/wave-2.json': later})
        code, text = pm.run_check(['src/billing/'], {'map': 'auto', 'project': 'new'}, reader='real', code=more)
        self.assertEqual(code, 1, text)
        self.assertIn('"src/billng/**" matches no file', text)
        self.assertIn('task A covers', text)  # wave 1's own tasks are held too
        self.assertTrue(json.loads(later)['tasks'])


if __name__ == '__main__':
    unittest.main()
