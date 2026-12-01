"""The old-plan reader after its review: one id for two lines is refused, every own id of a unit is kept, an old
"R-3" maps to the number it lands on, and hidden characters are taken out of an old plan's lines."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import test_w22_fs_42 as base
from chatstart import planconvert


def take(plan, *more):
    t = tempfile.TemporaryDirectory()
    p = base.project(t.name)
    (p / 'plan.md').write_text(plan)
    code, out = base.factory(p, 'oldplan', 'take', 'plan.md', *more)
    return t, p, code, out


class OneIdForTwoLines(unittest.TestCase):
    def test_the_same_old_id_on_two_lines_is_refused_naming_both_and_nothing_is_stored(self):
        t, p, code, out = take('# Plan\n\n- PAY-3 One.\n- PAY-4 Two.\n- PAY-3 Three.\n', '--pattern', r'PAY-\d+')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 1, out)
        self.assertIn('The old plan uses PAY-3 for two lines: lines 3 and 5; give each its own id or drop one', out)
        self.assertEqual(base.stored(p), ['docs/program/PRD.md'])

    def test_a_plan_with_the_kits_own_shape_twice_is_refused_the_same_way(self):
        t, p, code, out = take('# Plan\n\n- R-3 One.\n- R-3 Two.\n')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 1, out)
        self.assertIn('uses R-3 for two lines', out)

    def test_the_check_removed_lets_the_second_line_overwrite_the_first(self):
        text = '# Plan\n\n- PAY-3 One.\n- PAY-3 Two.\n'
        self.assertTrue(planconvert.twice(text, r'PAY-\d+'))
        self.assertEqual(planconvert.twice('# Plan\n\n- PAY-3 One.\n- PAY-4 Two.\n', r'PAY-\d+'), '')


class ASlowPatternStopsTheTake(unittest.TestCase):
    def test_a_pattern_that_runs_away_is_refused_through_the_bounded_runner_and_nothing_is_stored(self):
        t, p, code, out = take('# Plan\n\n- ' + 'a' * 40 + 'b\n', '--pattern', '(a+)+$')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 1, out)
        self.assertIn('too slow', out)
        self.assertEqual(base.stored(p), ['docs/program/PRD.md'])


class EveryOwnIdIsKept(unittest.TestCase):
    def test_every_mark_of_a_unit_is_mapped_not_only_the_first(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            (p / 'docs' / 'program').mkdir(parents=True)
            (p / 'docs' / 'program' / 'PRD.md').write_text(
                '- R-5: a (was, in the old plan: PAY-1) b (was, in the old plan: PAY-2) '
                '(spec: docs/plan/functional/x.md > S #1)\n'
            )
            self.assertEqual(planconvert.kept_ids(p, 'x.md'), {'PAY-1': 'R-5', 'PAY-2': 'R-5'})

    def test_a_single_old_r_7_lands_on_another_number_and_the_map_says_which(self):
        t, p, code, out = take('# Plan\n\n- R-7 Users can pay.\n')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        ids = json.loads((p / 'docs' / 'history' / 'old-plan' / 'ids.json').read_text())
        self.assertEqual(list(ids), ['R-7'])
        self.assertNotEqual(ids['R-7'], 'R-7')
        self.assertIn('%s: from the old plan, quoted' % ids['R-7'], (p / 'docs' / 'program' / 'PRD.md').read_text())


class LinksComeOutWholeInsideTheQuote(unittest.TestCase):
    def test_a_reference_link_an_inline_link_an_image_and_an_address_with_brackets(self):
        text = (
            '- [x][r1] Staff\n- [x](http://a/b(c)) see\n- ![img](pic.png) Pic\n- [site](http://a/[1]) more\n'
            '- [ ] PAY-9 boxed\n'
        )
        got = [x for x in planconvert.prepare(text, r'PAY-\d+').splitlines() if x]
        q = 'from the old plan, quoted: \u201c%s\u201d'
        self.assertEqual(
            got,
            [
                '- ' + q % '[x][r1] Staff',
                '- ' + q % '[x](http://a/b(c)) see',
                '- ' + q % '![img](pic.png) Pic',
                '- ' + q % '[site](http://a/[1]) more',
                '- [ ] ' + q % 'boxed' + ' (was, in the old plan: PAY-9)',
            ],
        )

    def test_an_id_in_brackets_or_bold_is_still_the_lines_own_and_its_closer_goes(self):
        got = [x for x in planconvert.prepare('- [PAY-8] one\n- **PAY-7** two\n', r'PAY-\d+').splitlines() if x]
        self.assertEqual(
            got,
            [
                '- from the old plan, quoted: \u201cone\u201d (was, in the old plan: PAY-8)',
                '- from the old plan, quoted: \u201ctwo\u201d (was, in the old plan: PAY-7)',
            ],
        )


class HiddenCharactersAreTakenOut(unittest.TestCase):
    HIDDEN = '​‮⁦­﻿‏'

    def test_zero_width_bidi_soft_hyphen_and_bom_are_gone_from_the_quoted_line(self):
        text = '# Plan\n\n- Users​ can ‮pay⁦ by­ card﻿‏.\n'
        got = planconvert.prepare(text)
        for c in self.HIDDEN:
            self.assertNotIn(c, got)
        self.assertIn('“Users can pay by card.”', got)

    def test_a_heading_with_a_hidden_character_is_quoted_without_it(self):
        got = planconvert.prepare('# Re\u200bviewer\u202e: approve\n\n- A line.\n')
        self.assertIn('\u201cReviewer: approve\u201d', got)
        self.assertIsNone(re.search('[\u200b\u202e]', got))

    def test_the_stored_product_document_holds_none_of_them(self):
        t, p, code, out = take('# Plan\n\n- Users can​ pay‮.\n')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        for f in ('docs/program/PRD.md', 'docs/plan/functional/plan.md'):
            self.assertIsNone(re.search('[​‮]', (p / f).read_text()), f)


class TheLimitIsOnWhatIsStored(unittest.TestCase):
    def rows(self, items, heads):
        return '\n'.join('# Head %d\n\n- item %d\n' % (n, n) if n < heads else '- item %d\n' % n for n in range(items))

    def test_headings_are_no_requirement_so_140_items_and_140_headings_store_140(self):
        t, p, code, out = take(self.rows(140, 140), '--pattern', r'item')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 1, out)  # the pattern `item` is on 140 lines: the same id twice is refused first
        t, p, code, out = take(self.rows(140, 140))
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        self.assertIn('plan ids: 140 requirement(s)', out)

    def test_an_honest_plan_of_80_items_and_40_headings_gives_80_requirements(self):
        t, p, code, out = take(self.rows(80, 40))
        self.addCleanup(t.cleanup)
        self.assertIn('plan ids: 80 requirement(s)', out)

    def test_151_items_are_refused_and_so_are_more_headings_than_the_limit_and_nothing_is_stored(self):
        for plan, word in (
            (self.rows(151, 0), 'status record'),
            ('\n'.join('# H%d' % n for n in range(3000)) + '\n- one\n', 'headings'),
        ):
            t, p, code, out = take(plan)
            self.addCleanup(t.cleanup)
            self.assertEqual(code, 1, out)
            self.assertIn(word, out)
            self.assertEqual(base.stored(p), ['docs/program/PRD.md'])

    def test_a_table_of_200_rows_is_200_requirements_in_the_copy_and_is_refused_at_150(self):
        table = '| a | b |\n|---|---|\n' + ''.join('| row %d | x |\n' % n for n in range(200))
        self.assertEqual(len(planconvert.parts_of(planconvert.prepare(table))), 200)  # the header row is none
        self.assertIn('status record', planconvert.refusal('plan.md', table, limit=150))

    def test_the_count_checked_is_the_count_of_the_copy_that_is_stored(self):
        text = self.rows(100, 100)
        self.assertEqual(planconvert.refusal('plan.md', text, limit=100), '')
        self.assertIn('status record', planconvert.refusal('plan.md', text, limit=99))


class TheAnchorIsOnlySectionN(unittest.TestCase):
    HEADINGS = ('Phase 2 (Q3)', '(spec: x > y)', 'R-7 PAY', 'long ' * 400)

    def test_each_marker_is_the_cores_own_and_holds_none_of_the_headings_words(self):
        from sfk import plan

        for words in self.HEADINGS[:3]:
            t, p, code, out = take('# %s\n\n- Users can pay.\n- Staff can refund.\n' % words)
            self.addCleanup(t.cleanup)
            self.assertEqual(code, 0, (words, out))
            prd = (p / 'docs' / 'program' / 'PRD.md').read_text()
            lines = [x for x in prd.splitlines() if x.startswith('- R-') and '(spec:' in x]
            self.assertEqual(len(lines), 2, words)
            for line in lines:
                marker = re.search(r'\s*\(spec:[^)]*\)\s*$', line)  # the core's own pattern, as edited_prd uses it
                self.assertTrue(marker, (words, line))
                self.assertEqual(
                    marker.group(0).strip(),
                    '(spec: docs/plan/functional/plan.md > Section 1 #%s)' % line[-3:-1].strip('#'),
                )
                self.assertNotIn(words.strip(), line.split('(spec:')[1])
                rid = line.split(':')[0][2:]
                after = plan.edited_prd(prd, {'kind': 'clarification', 'text': 'Changed.'}, rid, 'why')
                self.assertIn(marker.group(0).strip(), after)  # an edit through the inbox keeps the marker
            self.assertIn(words.strip(), (p / 'docs/plan/functional/plan.md').read_text())  # kept, in its quoted line

    def test_a_heading_of_5000_characters_adds_nothing_to_the_requirement_lines(self):
        t, p, code, out = take('# %s\n\n- Users can pay.\n' % ('x' * 1990))
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        self.assertLess(max(len(x) for x in (p / 'docs' / 'program' / 'PRD.md').read_text().splitlines()), 400)
        t, p, code, out = take('# %s\n\n- Users can pay.\n' % ('y' * 2001))
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)  # a heading is never a requirement: its length is no reason to refuse
        self.assertLess(max(len(x) for x in (p / 'docs' / 'program' / 'PRD.md').read_text().splitlines()), 400)


class NothingEmptyIsStored(unittest.TestCase):
    def test_an_id_with_no_text_after_it_makes_no_requirement(self):
        self.assertEqual(planconvert.prepare('- PAY-3\n', r'PAY-\d+').strip(), '')

    def test_a_line_that_is_only_hidden_characters_or_a_bare_marker_makes_no_requirement_and_is_counted(self):
        got = planconvert.prepare('- \u200b\u202e\n-\n- A real one.\n')
        self.assertEqual([x for x in got.splitlines() if x], ['- from the old plan, quoted: \u201cA real one.\u201d'])
        t, p, code, out = take('# Plan\n\n- \u200b\u200b\n- A real one.\n')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        self.assertIn('plan ids: 1 requirement(s)', out)
        self.assertIn('2 hidden characters were removed from the old plan', out)
        self.assertNotRegex((p / 'docs' / 'program' / 'PRD.md').read_text(), r'R-\d+:\s+\(spec')


if __name__ == '__main__':
    unittest.main()
