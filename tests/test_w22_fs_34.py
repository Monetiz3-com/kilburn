"""The owner's private names: asked in plain words, kept in the untracked list the privacy scan reads, and the names and
links a document repeats shown before anything is posted. Through the real command and the scan that reads the list."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import names

from helpers import precheck_online
from sfk import leaks

ROOT = Path(__file__).resolve().parent.parent
PLAN = (
    'Goals\nAcme Widgets will ship a billing page. Acme Widgets pays for the hosting.\n'
    'The owner of Acme Widgets signs off. Old tracker: https://acme.atlassian.net/browse/PAY-1\n'
    'Old code: https://github.com/acme-old/billing\n'
)


def run(folder, *args):
    r = subprocess.run(
        precheck_online(*args),
        env=dict(os.environ, HOME=str(folder), FACTORY_SCAN_NO_LOCAL='1'),
        cwd=str(folder),
        capture_output=True,
        text=True,
        check=False,
    )
    return r.returncode, r.stdout + r.stderr


class Asked(unittest.TestCase):
    def test_the_question_names_people_companies_and_clients_and_assumes_nothing(self):
        for word in ('a person', 'a company', 'a client', 'in your own words', 'Nothing is assumed'):
            self.assertIn(word, names.ASK)

    def test_the_answer_is_split_and_none_is_no_name(self):
        self.assertEqual(
            names.parse('Acme Widgets, Jo Smith\nProject Falcon'), ['Acme Widgets', 'Jo Smith', 'Project Falcon']
        )
        self.assertEqual(names.parse('none'), [])
        self.assertEqual(names.parse(''), [])


class Kept(unittest.TestCase):
    def test_the_names_go_to_the_untracked_list_the_scan_reads_and_none_is_kept_twice(self):
        with tempfile.TemporaryDirectory() as t:
            code, out = run(t, '--private-names', 'Acme Widgets, Jo Smith')
            self.assertEqual(code, 0)
            self.assertIn('Kept 2 new private name(s)', out)
            self.assertEqual(leaks.listed_terms(t), ['Acme Widgets', 'Jo Smith'])
            self.assertIn('Kept 1 new', run(t, '--private-names', 'acme widgets, Falcon')[1])
            self.assertEqual(leaks.listed_terms(t), ['Acme Widgets', 'Jo Smith', 'Falcon'])
            self.assertIn('Kept 0 new', run(t, '--private-names', 'none')[1])

    def test_a_kept_name_is_found_by_the_privacy_scan_itself(self):
        with tempfile.TemporaryDirectory() as t:
            run(t, '--private-names', 'Acme Widgets')
            hits = leaks.scan_text('the Acme Widgets plan', leaks.listed_terms(t), 'builtin')
            self.assertTrue(hits)

    def test_the_list_is_one_the_project_does_not_track(self):
        self.assertIn(leaks.TERMS_FILE, (ROOT / '.gitignore').read_text())


class TheListIsTheOwnersAlone(unittest.TestCase):
    def mode(self, root):
        return (Path(root) / leaks.TERMS_FILE).stat().st_mode & 0o777

    def test_a_new_list_and_an_older_wider_one_are_readable_by_the_owner_only(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            names.store(t, ['Acme Widgets'])
            self.assertEqual(self.mode(t), 0o600)
            os.chmod(Path(t) / leaks.TERMS_FILE, 0o644)  # a file an older set-up made
            names.store(t, ['Jo Smith'])
            self.assertEqual(self.mode(t), 0o600)
            self.assertEqual(leaks.listed_terms(t), ['Acme Widgets', 'Jo Smith'])

    def test_the_guard_refuses_an_agents_read_of_the_list(self):
        from sfk import hook

        with tempfile.TemporaryDirectory() as t:
            ctx = hook.context({'FACTORY_ROLE': 'builder', 'FACTORY_WORKTREE': t, 'FACTORY_ROOT': t, 'HOME': t})
            for call in (
                {'tool_name': 'Read', 'tool_input': {'file_path': str(Path(t) / leaks.TERMS_FILE)}},
                {'tool_name': 'Bash', 'tool_input': {'command': 'cat ' + leaks.TERMS_FILE}},
            ):
                self.assertEqual(hook.check(call, ctx)['decision'], 'block', call)


class TheNamesAreFoundInEveryForm(unittest.TestCase):
    def hits(self, text, *listed):
        return [n for _, n in leaks.scan_text(text, list(listed), 'none')]

    def test_a_listed_name_is_found_in_a_longer_word_and_in_its_folded_forms(self):
        for form in (
            'AcmeCorp',
            'ProjectAcme',
            '\uff21\uff43\uff4d\uff45',
            'Ac\u00adme',
            'acme\u0301',
            'ACME',
            'A\u0301cme',
        ):
            self.assertEqual(self.hits('we pay %s' % form, 'Acme'), ['Acme'], form)
        self.assertEqual(self.hits('we pay someone else', 'Acme'), [])

    def test_a_short_name_keeps_the_word_boundary(self):
        self.assertEqual(self.hits('the annual plan', 'Ann'), [])
        self.assertEqual(self.hits('Ann Lee signs', 'Ann'), ['Ann'])

    def test_a_name_is_taken_as_written_and_not_as_a_pattern(self):
        self.assertEqual(self.hits('we ship C++ Corp and a.b today', 'C++ Corp', 'a.b'), ['C++ Corp', 'a.b'])
        self.assertEqual(self.hits('aXb and CCC Corp', 'a.b', 'C++ Corp'), [])

    def test_ten_thousand_names_over_thirty_kilobytes_are_one_quick_scan(self):
        import time

        listed = ['Name%dzz' % i for i in range(10000)]
        text = ('lorem ipsum dolor sit amet ' * 1200) + 'and Name77zz'
        start = time.monotonic()
        self.assertEqual(self.hits(text, *listed), ['Name77zz'])
        self.assertLess(time.monotonic() - start, 2.0)  # it took 8.8 s when each name had a pattern of its own

    def test_a_name_too_short_to_keep_is_told_what_to_do(self):
        _, said = names.prepare(['Jo'])
        self.assertIn('Write it with the word it always comes with', said[0])


class Shown(unittest.TestCase):
    def test_a_document_that_repeats_a_company_shows_it_and_its_old_links_and_posts_nothing_until_yes(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'plan.md').write_text(PLAN)
            code, out = run(t, '--repeated', str(Path(t) / 'plan.md'))
        self.assertEqual(code, 0)
        self.assertIn('Acme Widgets', out)
        self.assertIn('https://acme.atlassian.net/browse/PAY-1', out)
        self.assertIn('https://github.com/acme-old/billing', out)
        self.assertIn('Nothing is posted until you say yes', out)

    def test_a_name_on_the_owners_list_is_refused_outright(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'plan.md').write_text(PLAN)
            run(t, '--private-names', 'acme widgets')
            code, out = run(t, '--repeated', str(Path(t) / 'plan.md'))
        self.assertEqual(code, 1)
        self.assertIn('REFUSED: acme widgets is on your list', out)
        self.assertNotIn('Nothing is posted until you say yes', out)

    def test_an_empty_list_still_shows_the_repeated_names(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'plan.md').write_text(PLAN)
            self.assertEqual(leaks.listed_terms(t), [])
            self.assertIn('Acme Widgets', run(t, '--repeated', str(Path(t) / 'plan.md'))[1])


class Pages(unittest.TestCase):
    def test_the_set_up_and_plan_skills_ask_and_show(self):
        setup = ' '.join((ROOT / 'skills' / 'flow' / 'setup.md').read_text().split())
        intake = ' '.join((ROOT / 'skills' / 'flow' / 'plan-intake.md').read_text().split())
        self.assertIn('factory precheck --private-names', setup)
        self.assertIn('factory precheck --repeated', intake)
        self.assertIn('nothing is posted until the owner says yes', intake)


if __name__ == '__main__':
    unittest.main()
