"""The team's glossary through `factory pack check`: one `term: sentence` per line, bounded, no repeats."""

import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

import test_plan as tp

import fake  # noqa: F401  (puts scripts/ on the path)
from helpers import repo_with_origin, sh

META = '{"name": "team", "summary": "Our words.", "applies_to": []}'


def pack_check(glossary, more=None):
    """`factory pack check` in a project whose main holds a pack with this glossary: (exit code, output)."""
    import factory

    tmp, root = repo_with_origin()
    tp.write(
        root, dict({'.factory/packs/team/pack.json': META, '.factory/packs/team/glossary.md': glossary}, **(more or {}))
    )
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'pack')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    out, old = io.StringIO(), os.getcwd()
    try:
        os.chdir(str(root))
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(out):
            code = factory.main(['pack', 'check'])
    finally:
        os.chdir(old)
    return code, out.getvalue()


class TheGlossary(unittest.TestCase):
    def test_a_clean_glossary_passes(self):
        code, text = pack_check('# Our words\n\nledger: the book of entries\nrefund: money paid back\n')
        self.assertEqual(code, 0, text)

    def test_a_line_that_is_not_a_term_and_a_sentence_is_named(self):
        code, text = pack_check('ledger the book of entries\n')
        self.assertEqual(code, 1, text)
        self.assertIn('glossary.md line 1 is not "term: one plain sentence"', text)

    def test_a_repeated_term_is_named(self):
        code, text = pack_check('ledger: one\nLedger: two\n')
        self.assertEqual(code, 1, text)
        self.assertIn('line 2 repeats "Ledger" (first on line 1)', text)

    def test_a_glossary_over_two_hundred_lines_is_refused(self):
        code, text = pack_check(''.join('t%d: m\n' % i for i in range(201)))
        self.assertEqual(code, 1, text)
        self.assertIn('has 201 lines, and a glossary holds at most 200', text)

    def test_a_very_long_line_is_refused(self):
        code, text = pack_check('ledger: ' + 'x' * 300 + '\n')
        self.assertEqual(code, 1, text)
        self.assertIn('is longer than 300 characters', text)

    def test_a_word_the_kit_already_uses_is_named_and_the_kits_meaning_wins(self):
        code, text = pack_check('card: a playing card\n')
        self.assertEqual(code, 1, text)
        self.assertIn('"card" is a word the kit already uses, and the kit\'s meaning wins', text)

    def test_the_refusals_are_the_words_the_check_gave_before_it_moved_into_the_core(self):
        """Recorded from `teampack.glossary.pack_check` before the move: the same words, in the same order."""
        from sfk import pack

        gl = '.factory/packs/t/glossary.md'
        kit = '"%s" is a word the kit already uses, and the kit\'s meaning wins.'
        cases = [
            ({gl: '# Words\nwidget: a small part\n'}, []),
            ({gl: 'widget: a\nWidget: b\nother: c\n'}, [gl + ' line 2 repeats "Widget" (first on line 1).']),
            (
                {gl: 'Gate: g\nlanding account: x\nserver recipe: y\n'},
                [
                    '%s line %d: %s' % (gl, n, kit % t)
                    for n, t in ((1, 'Gate'), (2, 'landing account'), (3, 'server recipe'))
                ],
            ),
            ({'a/glossary.md': 'not an entry\n'}, ['a/glossary.md line 1 is not "term: one plain sentence".']),
            (
                {'a/glossary.md': 'term: ' + 'x' * 300 + '\n'},
                ['a/glossary.md line 1 is longer than 300 characters; one plain sentence is shorter.'],
            ),
            (
                {'a/glossary.md': ''.join('t%d: s\n' % i for i in range(201))},
                ['a/glossary.md has 201 lines, and a glossary holds at most 200.'],
            ),
            (
                {'b/glossary.md': 'x: 1\nx: 2\n', 'a/glossary.md': 'pack: p\nzed: z\n'},
                ['a/glossary.md line 1: ' + kit % 'pack', 'b/glossary.md line 2 repeats "x" (first on line 1).'],
            ),
            ({}, []),
        ]
        for files, said in cases:
            with self.subTest(list(files.values())):
                self.assertEqual(pack.glossary_check(files), said)

    def test_the_glossary_is_owned_by_the_core_and_the_reader_finds_it_there(self):
        from teampack import reader

        from sfk import pack

        self.assertIs(reader.owner_of('glossary').check, pack.glossary_check)
        self.assertEqual(reader.owner_of('glossary').commands({'a/glossary.md': 'x: y\n'}), [])  # it runs nothing

    def test_a_check_reached_through_the_owners_table_is_always_in_the_core(self):
        """Rule 5: what refuses is in the core. No part of OWNERS may name a module outside `sfk`."""
        from teampack import reader

        outside = {
            part: owner for part, owner in reader.OWNERS.items() if owner.partition(':')[0].split('.')[0] != 'sfk'
        }
        self.assertEqual(outside, {}, 'a check outside the core decides a pack change')

    def test_the_kits_own_terms_are_those_of_its_guide(self):
        from pathlib import Path

        from teampack import glossary

        guide = (Path(__file__).resolve().parents[1] / 'docs' / 'HOW-IT-WORKS.md').read_text()
        rows = guide.split('## Glossary', 1)[1].split('\n## ')[0].splitlines()
        cells = [r.split('|')[1] for r in rows if r.startswith('| ')][1:]  # past the header row
        self.assertEqual(glossary.KIT, {t.strip(' `').lower() for c in cells for t in c.split(',')})


if __name__ == '__main__':
    unittest.main()
