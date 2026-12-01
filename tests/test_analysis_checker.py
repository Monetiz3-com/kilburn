"""The checker (the analysis, N3) with stand-ins: a "no" drops the paragraph, all "yes" keeps it, anything that is
not a plain yes or no for every statement drops it (it fails closed), it runs on the other family's tool, it is never
shown the writer's prompt, and with one family the paragraph is kept marked as checked by the same family."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import checker, store, writer
from test_analysis_store import Project, sh
from test_analysis_writer import LINE, answer, para

from fake import CFG
from sfk.common import FactoryError


def said(*answers):
    return lambda prompt: json.dumps({'answers': list(answers)})


class TheCheckerCanOnlyRemove(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.p.areas()
        self.ref = sh(self.p.root, 'rev-parse', 'HEAD')
        two = 'The api area answers requests. It keeps no state.'
        self.written = writer.write_area(self.p.root, self.ref, 'api', answer(para(text=two)))
        self.assertEqual(self.written['kept'], 1)

    def check(self, ask, **kw):
        return checker.check_area(self.p.root, self.ref, 'api', ask, **kw)

    def kept(self):
        return store.read(self.p.root, 'api')

    def test_all_yes_keeps_the_paragraph_marked_checked(self):
        self.assertEqual(self.check(said('yes', 'yes')), {'kept': 1, 'dropped': 0})
        self.assertEqual(self.kept()['paragraphs'][0]['verdict'], 'checked')

    def test_one_no_drops_the_paragraph_and_keeps_its_text_and_the_reason_for_the_report(self):
        self.assertEqual(self.check(said('yes', 'no')), {'kept': 0, 'dropped': 1})
        got = self.kept()
        self.assertEqual(got['paragraphs'], [])
        self.assertIn('The api area answers requests.', got['dropped'][0]['text'])
        self.assertEqual(got['dropped'][0]['reason'], 'the checker said no to statement 2')

    def test_anything_that_is_not_a_plain_yes_or_no_for_every_statement_drops_it(self):
        for text in (
            'I think so',
            '',
            '{"answers": ["yes"]}',  # one answer for two statements
            '{"answers": ["yes", "maybe"]}',
            '{"answers": ["Yes", "yes"]}',
            '{"answers": "yes"}',
            '[1]',
        ):
            setUp = self.setUp
            setUp()
            self.assertEqual(self.check(lambda prompt, t=text: t)['dropped'], 1, text)
            self.assertEqual(self.kept()['paragraphs'], [], text)

    def test_a_checker_that_crashes_drops_nothing_it_cannot_say_yes_to_and_the_error_is_not_swallowed_silently(self):
        def boom(prompt):
            raise FactoryError('the checker tool did not start')

        with self.assertRaises(FactoryError):
            self.check(boom)
        self.assertEqual(
            self.kept()['paragraphs'][0]['verdict'], 'unchecked'
        )  # nothing was decided: it stays unchecked

    def test_the_checker_is_never_shown_the_writers_prompt_and_gets_the_paragraph_its_quotes_and_files(self):
        seen = []
        self.check(lambda prompt: seen.append(prompt) or said('yes', 'yes')(prompt))
        text = seen[0]
        self.assertIn('1. The api area answers requests.', text)
        data = json.loads(text.split('````json\n', 1)[1].rsplit('\n````', 1)[0])
        self.assertEqual(data['quotes'], [{'path': 'api/src/m.py', 'quote': LINE}])
        self.assertIn('api/src/m.py', data['files'])
        for part in ('You describe one area', 'Write at most', 'MUST list the files it describes'):
            self.assertNotIn(part, text)  # the writer's own words are not given to the checker

    def test_with_one_family_a_paragraph_is_kept_marked_as_checked_by_the_same_family(self):
        self.check(said('yes', 'yes'), same_family=True)
        got = self.kept()['paragraphs'][0]
        self.assertEqual((got['verdict'], got['checker']), ('same family', {'same_family': True}))

    def test_a_paragraph_already_checked_is_not_asked_again(self):
        self.check(said('yes', 'yes'))
        self.assertEqual(self.check(lambda prompt: self.fail('asked again'))['kept'], 1)

    def test_the_checker_runs_on_the_other_family_and_says_so_when_there_is_none(self):
        from sfk import agents

        side = agents.side_of(CFG, 'spec_writer')
        used, same = checker.family(CFG, 'spec_writer')
        self.assertFalse(same)
        self.assertEqual(used['models'][side], CFG['models'][CFG['other_family'][side]])  # the other side's tool
        self.assertNotEqual(used['models'][side], CFG['models'][side])
        used, same = checker.family(dict(CFG, other_family={}), 'spec_writer')
        self.assertTrue(same)
        self.assertEqual(used['models'], CFG['models'])


if __name__ == '__main__':
    unittest.main()
