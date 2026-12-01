"""`plan open` posts nothing while a name on the owner's private list is in the text, or while the owner's own mark of a
yes is not on record against the set of repeated names shown; and an owner's id pattern that matches nothing is refused
and nothing is stored. Through `plan open` and `plan ids` on scratch projects."""

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import factory
import test_change_path as cp
from freshstart import namecheck
from planning import requirement_ids

from fake import FakeGitHub
from repo_helpers import write
from sfk import answers, approvals, common, leaks, plan
from sfk.common import FactoryError

REPEATS = 'R-1: Acme Widgets pays for it. Acme Widgets signs. Acme Widgets hosts. a user can export a report as CSV'


def main(argv, root, terminal):
    out = io.StringIO()
    with (
        _paths.real_owner_checks(),
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: terminal)),
        mock.patch('builtins.input', lambda prompt='': 'yes'),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(out),
    ):
        return factory.main(argv), out.getvalue()


class Posting(cp.Repo):
    def setUp(self):
        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
            mock.patch.object(answers, 'unanswered', _paths.real_unanswered),
        ):
            p.start()
            self.addCleanup(p.stop)

    def opened(self, text=REPEATS, terms=()):
        self.repo()
        self.cfg.update(approval_store=str(self.root / '.factory' / 'approvals'), owners=['olive'])
        self.land(**{'.factory/config.json': json.dumps(self.cfg)})
        approvals.make_key(self.root / '.factory' / 'approvals')
        self.edit_prd('R-1: a user can export a report as CSV', text)
        if terms:
            write(self.root, {leaks.TERMS_FILE: '\n'.join(terms) + '\n'})
        self.gh = FakeGitHub()
        return lambda: plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)

    def test_a_name_on_the_owners_list_refuses_outright_and_posts_nothing(self):
        go = self.opened(terms=['Acme Widgets'])
        with self.assertRaises(FactoryError) as e:
            go()
        self.assertIn('REFUSED: Acme Widgets is on your list', str(e.exception))
        self.assertEqual(self.gh.issues_, {})

    def test_the_names_are_shown_with_the_line_that_says_yes_and_nothing_is_posted_until_then(self):
        go = self.opened()
        with self.assertRaises(FactoryError) as e:
            go()
        said = str(e.exception)
        self.assertIn('Acme', said)
        self.assertIn('look like names', said)  # what the check is, in words
        line = re.search(r'factory names --yes (\w+)', said)
        self.assertTrue(line, said)
        self.assertEqual(self.gh.issues_, {})
        code, out = main(['names', '--yes', line.group(1)], self.root, terminal=False)  # the chat has no terminal
        self.assertNotEqual(code, 0)
        self.assertIn(common.CHAT_SAYS, out)
        with self.assertRaises(FactoryError):
            go()
        code, out = main(['names', '--yes', line.group(1)], self.root, terminal=True)
        self.assertEqual(code, 0, out)
        go()
        self.assertTrue(self.gh.issues_)

    def test_a_wrong_digest_and_a_later_version_with_the_same_names_and_one_more(self):
        go = self.opened()
        code, out = main(['names', '--yes', 'deadbeef'], self.root, terminal=True)
        self.assertNotEqual(code, 0)
        code, out = main(
            [
                'names',
                '--yes',
                answers.set_digest(answers.unanswered(self.cfg, self.root, plan.pending_text(self.root))),
            ],
            self.root,
            terminal=True,
        )
        self.assertEqual(code, 0, out)
        go()  # said yes once: the same name is not asked again
        self.edit_prd(
            'R-2: an export of 10,000 rows', 'R-2: Globex Corp bills. Globex Corp pays. Globex Corp ships 10,000 rows'
        )
        self.gh.issues_.clear()
        said = plan.names_unconfirmed(self.root, self.cfg, None)
        self.assertIn('Globex', said)
        self.assertNotIn('Acme', said)

    def test_a_listed_name_in_any_form_refuses_a_plan_outright_and_posts_nothing(self):
        for form in ('AcmeCorp', 'ProjectAcme', '\uff21\uff43\uff4d\uff45', 'Ac\u00admeX', 'acme\u0301', 'A\u0301cme'):
            with self.subTest(form=form):
                go = self.opened('R-1: we pay %s monthly. a user can export a report as CSV' % form, terms=['Acme'])
                with self.assertRaises(FactoryError) as e:
                    go()
                self.assertIn('REFUSED: Acme is on your list', str(e.exception))
                self.assertEqual(self.gh.issues_, {})

    def test_a_character_that_does_not_show_is_refused_outright(self):
        go = self.opened('R-1: Acme\u200bWidgets pays. a user can export a report as CSV')
        with self.assertRaises(FactoryError) as e:
            go()
        self.assertIn('U+200B', str(e.exception))
        self.assertEqual(self.gh.issues_, {})


class Candidates(unittest.TestCase):
    TEXT = (
        'The plan. José pays; ACME bills; AcmePay ships; Project7 hosts; Ольга signs; a link '
        'https://acme.example/x and mail '
        + 'owner'
        + '@'
        + 'acme.example. Zoë once. A report is a report; Reports are '
        'reports. R-12 and T3 are numbers.'
    )

    def test_every_word_that_looks_like_a_name_is_shown_whatever_its_script_and_no_ordinary_word_is(self):
        got = namecheck.candidates(self.TEXT)
        for name in (
            'José',
            'ACME',
            'AcmePay',
            'Project7',
            'Ольга',
            'Zoë',
            'https://acme.example/x',
            'owner' + '@' + 'acme.example',
        ):
            self.assertIn(name, got)
        for ordinary in ('A', 'R-12', 'T3', 'Goals'):
            self.assertNotIn(ordinary, got)

    def test_a_run_of_capitalised_words_is_one_entry_and_the_texts_own_lower_case_hides_nothing(self):
        self.assertEqual(namecheck.candidates('We pay Acme Corp. acme was late.'), ['Acme Corp'])
        self.assertEqual(namecheck.candidates('Client: Factory Holdings'), ['Factory Holdings'])
        self.assertEqual(namecheck.candidates('Goals: Plan done. Factory is here.'), [])  # a kit word alone is hidden
        self.assertEqual(namecheck.candidates('Dr Smith met The Acme Corp today.'), ['Acme Corp', 'Smith'])

    def test_five_thousand_distinct_words_are_read_in_one_pass(self):
        import time

        text = ' '.join('Word%dx' % i for i in range(5000)).replace(' ', ', ')
        start = time.monotonic()
        self.assertEqual(len(namecheck.candidates(text)), 5000)
        self.assertLess(time.monotonic() - start, 1.0)  # it took 5.7 s when each word was looked for in the whole text

    def test_nothing_is_cut_at_eight(self):
        text = ', '.join('Name%dx' % i for i in range(30))
        self.assertEqual(len(namecheck.candidates(text)), 30)


class EmptyPattern(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, plan, 'REQ_LINE', plan.REQ_LINE)

    def ids(self, pattern):
        root = Path(tempfile.mkdtemp())
        doc = root / 'old.md'
        doc.write_text('# Needs\n\n- REQ-1 users export a report\n- REQ-2 users sign in\n')
        plan.use_id_pattern(pattern)
        prd = root / plan.PRD
        prd.parent.mkdir(parents=True)
        prd.write_text((Path(__file__).resolve().parent.parent / 'templates' / 'plan' / 'prd.md').read_text())
        return root, doc

    def test_a_pattern_that_matches_nothing_is_refused_and_nothing_is_stored(self):
        root, doc = self.ids(r'ZZ-\d+')
        with self.assertRaises(FactoryError) as e:
            requirement_ids.make_ids(root, str(doc), out=lambda x: None)
        self.assertIn('your pattern matched no requirement: I keep nothing and say so', str(e.exception))
        self.assertFalse((root / 'docs' / 'plan').exists())

    def test_a_pattern_that_matches_everything_is_refused_with_the_same_sentence_form(self):
        root, doc = self.ids('.*')
        doc.write_text('\n'.join('- line %d of a status record' % i for i in range(200)))
        with self.assertRaises(FactoryError) as e:
            requirement_ids.make_ids(root, str(doc), out=lambda x: None)
        self.assertIn('I keep nothing and say so', str(e.exception))
        self.assertIn('more than', str(e.exception))
        self.assertFalse((root / 'docs' / 'plan').exists())

    def test_the_limit_is_the_projects_own_setting(self):
        root, doc = self.ids(r'REQ-\d+')
        doc.write_text('\n'.join('- REQ-%d x' % i for i in range(10)))
        with self.assertRaises(FactoryError) as e:
            requirement_ids.make_ids(root, str(doc), out=lambda x: None, most=5)
        self.assertIn('10 lines, more than the 5', str(e.exception))
        requirement_ids.make_ids(root, str(doc), out=lambda x: None, most=50)

    def test_a_pattern_that_matches_is_kept(self):
        root, doc = self.ids(r'REQ-\d+')
        requirement_ids.make_ids(root, str(doc), out=lambda x: None)
        self.assertTrue((root / 'docs' / 'plan' / 'functional' / 'old.md').exists())


if __name__ == '__main__':
    unittest.main()
