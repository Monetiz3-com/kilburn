"""The reach rule, with the real reader on real git repositories: the plan check asks for a claim when other
areas import the files a task changes, and the reviewer is given the computed list to check the claim against."""

import copy
import unittest
from unittest import mock

import test_evidence as te
import test_plan_map as pm
import test_queue as tq

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import runner

PKG = '[project]\nname = "x"\n'
PAD = ''.join('V%d = %d\n' % (i, i) for i in range(600))  # an area under 500 lines is folded into a small one
PAD_WEB = PAD.replace('V', 'W')  # and a file that is a byte-for-byte copy of another is counted once
CODE = {
    'billing/pyproject.toml': PKG,
    'billing/__init__.py': '',
    'billing/invoice.py': 'def post_entry(x):\n    return x\n',
    'billing/pad.py': PAD,
    'web/pyproject.toml': PKG,
    'web/__init__.py': '',
    'web/page.py': 'from billing import invoice\n\n\ndef show():\n    return invoice.post_entry(1)\n',
    'web/pad.py': PAD_WEB,
    'web/query.sql': 'select 1;\n',  # a language the reader only counts: it cannot tell who uses it
}
FILE = ['billing/invoice.py']


def check(claim=None, cfg=None, paths=FILE, creates=None):
    extra = {'paths': ['web/page.py']}  # the other task of the wave: nothing imports page.py
    kw = dict(reader='real', code=CODE, extra=extra, creates=creates)
    return pm.run_check(paths, cfg or {'map': 'on'}, claim=claim, **kw)


class ThePlanCheckAsksForAClaim(unittest.TestCase):
    def test_files_other_areas_import_need_a_claim_and_a_claim_with_a_reason_or_the_areas_passes(self):
        code, text = check()
        self.assertEqual(code, 1, text)
        self.assertIn('changes files that files in areas web import', text)
        self.assertEqual(check({'areas': ['web'], 'unchanged_because': ''})[0], 0)
        self.assertEqual(check({'areas': [], 'unchanged_because': 'it is only a comment'})[0], 0)
        self.assertEqual(check({'areas': [], 'unchanged_because': ''})[0], 1)  # neither: refused

    def test_a_claim_that_is_not_the_agreed_form_is_refused(self):
        for bad in ('nothing', {'areas': 'web'}, {'areas': [3]}, {'unchanged_because': 5}):
            code, text = check(bad)
            self.assertEqual(code, 1, (bad, text))
            self.assertIn('"reach" is {"areas"', text)

    def test_where_the_reader_cannot_tell_a_task_is_not_passed_as_having_no_importers(self):
        code, text = check(paths=['web/query.sql'])
        self.assertEqual(code, 1, text)
        self.assertIn('the reader cannot tell who uses', text)
        self.assertEqual(
            check({'areas': [], 'unchanged_because': 'a report query nobody calls'}, paths=['web/query.sql'])[0], 0
        )

    def test_a_file_the_task_will_create_is_not_a_file_the_reader_cannot_tell_about(self):
        code, text = check(paths=['web/new_module.py'], creates=['web/new_module.py'])
        self.assertEqual(code, 0, text)
        self.assertIn('matches nothing yet', text)

    def test_a_file_nothing_imports_needs_no_claim(self):
        self.assertEqual(check(paths=['web/page.py'])[0], 0)

    def test_with_the_map_off_no_claim_is_asked_for(self):
        self.assertEqual(check(cfg={'map': 'off'})[0], 0)


class TheReviewerIsGivenTheComputedList(unittest.TestCase):
    def setUp(self):
        tmp, self.root = repo_with_origin()
        te.sh(self.root, 'checkout', '-q', '-b', 'tmp')
        for name, text in CODE.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        te.sh(self.root, 'add', '-A')
        te.sh(self.root, 'commit', '-q', '-m', 'code')
        te.sh(self.root, 'checkout', '-q', 'main')
        te.sh(self.root, 'merge', '-q', 'tmp')
        te.sh(self.root, 'push', '-q', 'origin', 'main')
        te.sh(self.root, 'checkout', '-q', '-b', 'task/1')  # the builder renames a public name others import
        (self.root / 'billing/invoice.py').write_text('def post_line(x):\n    return x\n')
        te.sh(self.root, 'commit', '-qam', 'rename')
        te.sh(self.root, 'push', '-q', 'origin', 'task/1')
        self.head = te.subprocess.run(
            ['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        te.sh(self.root, 'checkout', '-q', 'main')
        te.sh(self.root, 'fetch', '-q', 'origin')

    def prompt(self, head=None, **cfg):
        head = head or self.head
        gh = FakeGitHub()
        gh.add_issue(1, te.CARD + '\n## Reach\n{"areas": [], "unchanged_because": "no one else uses it"}\n')
        gh.land_spec(1)
        gh.open_pr(1, head=head, body='Task: 1')
        gh.set_checks(head, name='unit-tests')
        seen = {}

        def launch(c, role, text, cwd, log_dir):
            seen[role] = text
            return True, None

        for p in (
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        c = dict(copy.deepcopy(CFG), **cfg)
        runner.tick(gh, c, self.root, launch=launch, gate=lambda *a: False)
        return seen['build_checker']

    def test_the_reviewer_sees_the_outside_importers_the_renamed_name_and_the_claim_beside_them(self):
        text = self.prompt(map='on')
        self.assertIn('=== Who else uses the changed files', text)
        self.assertIn('web/page.py (web)', text)
        self.assertIn('removed post_entry; added post_line', text)
        self.assertIn('no one else uses it', text)  # the claim, from the card: it decides nothing
        self.assertIn('static imports only', text)

    def test_when_the_heads_map_cannot_be_built_no_names_are_said_to_be_removed(self):
        from sfk import codemap

        real = codemap.ask

        def ask(root, ref, name, *args):  # the reader cannot build the map of the pull request's head
            return None if ref == self.head else real(root, ref, name, *args)

        with mock.patch.object(codemap, 'ask', ask):
            text = self.prompt(map='on')
        self.assertIn('=== Who else uses the changed files', text)
        self.assertNotIn('Public names in', text)

    def test_with_the_map_off_the_reviewer_gets_no_such_block(self):
        self.assertNotIn('=== Who else uses', self.prompt(map='off'))


class TheCardCarriesTheClaim(unittest.TestCase):
    setUp = tq.Queue.setUp
    wave = tq.Queue.wave
    run_queue = tq.Queue.run_queue

    def test_the_queue_puts_a_tasks_reach_claim_on_its_card_as_its_own_section(self):
        claim = {'areas': ['web'], 'unchanged_because': 'only a comment'}
        self.wave([dict(tq.task('q'), reach=claim)])
        self.run_queue()
        body = self.gh.issues_[1]['body']
        self.assertIn('## Reach\n{"areas": ["web"], "unchanged_because": "only a comment"}', body)
        self.assertLess(body.index('## Acceptance'), body.index('## Reach'))


if __name__ == '__main__':
    unittest.main()
