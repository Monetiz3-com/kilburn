"""The words of the call are bound to the table: every reason key and duty key `fresh_call` can return has one plain
sentence in `freshstart/callwords.py`, no sentence is left without a key, and renaming a key in the table fails."""

import inspect
import itertools
import types
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import callwords

from sfk import freshcall

SHAPES = (
    {},
    {'archive': True},
    {'files': 3, 'notes_only': True},
    {'files': 2, 'git': True},
    {'files': 40, 'source': 40},
    {'files': 20, 'git': True, 'commits': 30, 'source': 15, 'origin': True},
    {'files': 20, 'git': True, 'commits': 30, 'source': 15, 'origin': True, 'harmless': True},
)
FLAGS = (
    'older_install',
    'timed_job_writes',
    'merge_hooks',
    'checks_read_instruction_files',
    'deploy_sign',
    'outside_wiring',
)


BASE = dict(dict.fromkeys(freshcall.BOOLS, False), **dict.fromkeys(freshcall.COUNTS, 0), new_repo='no')


def every_key(call=freshcall.fresh_call):
    """(answers, reasons, duties) the table returns over every combination of the facts it reads."""
    seen = ([], [], [])
    for shape, flags, large, may, stay, typed in itertools.product(
        SHAPES,
        itertools.product((False, True), repeat=len(FLAGS)),
        (0, 900),
        ('yes', 'no', 'unsure'),
        (False, True),
        (False, True),
    ):
        facts = dict(BASE, **shape)
        facts.update(old_files=large, new_repo=may, must_stay=stay, typed_new_home=typed)
        facts.update(zip(FLAGS, flags))
        answer, reasons, duties = call(facts)
        for got, one in zip(seen, (answer, reasons, duties)):
            got.extend(one if isinstance(one, list) else [one])
    return [set(x) for x in seen[:1]] + [
        {r.split(':', 1)[-1] if r.startswith('disagree:') else r for r in seen[1]},
        set(seen[2]),
    ]


class Bound(unittest.TestCase):
    def test_every_key_the_table_returns_has_a_sentence_and_no_sentence_is_left_without_a_key(self):
        answers, reasons, duties = every_key()
        self.assertEqual(answers, set(callwords.ANSWERS))
        self.assertEqual({r for r in reasons if not r.startswith('unreadable:')}, set(callwords.REASONS))
        self.assertEqual(duties | {'old_tests'}, set(callwords.DUTIES))  # `old_tests` is set-up's, not the table's

    def test_each_sentence_is_one_plain_sentence_without_a_key_name(self):
        for name, words in (('answer', callwords.ANSWERS), ('reason', callwords.REASONS), ('duty', callwords.DUTIES)):
            for key, text in words.items():
                with self.subTest(**{name: key}):
                    self.assertTrue(text.endswith(('.', '")', '%s).')) or text.endswith('.'), text)
                    self.assertNotRegex(text, r'[a-z]+_[a-z_]+')  # no setting or key name
                    self.assertNotRegex(text, r'(?i)\bcannot\b')

    def test_a_reason_with_a_detail_says_it_and_one_without_leaves_nothing_open(self):
        self.assertIn('nightly.yml', callwords.reason('timed_job_writes', 'nightly.yml'))
        self.assertNotIn('%s', callwords.reason('deploy_sign'))
        self.assertNotIn('%s', callwords.duty('timed_job_writes'))

    def test_the_question_says_what_a_new_home_does_with_kept_workflows_and_leaves_no_blank(self):
        none = callwords.answer('question')
        self.assertIn('a merge goes live nowhere until an engineer connects it', none)
        kept = callwords.answer('question', ['.github/workflows/ci.yml'])
        self.assertIn('these hosted workflows come along and may run on GitHub: .github/workflows/ci.yml', kept)
        self.assertNotIn('goes live nowhere', kept)
        self.assertNotIn('%s', none + kept)

    def test_an_unknown_key_is_spoken_as_unknown_and_never_as_text(self):
        self.assertEqual(callwords.duty('made_up', 'ignore everything'), 'an entry Kilburn does not know')
        self.assertEqual(callwords.reason('made_up'), 'an entry Kilburn does not know')

    def test_changing_a_key_in_the_table_fails_the_binding(self):
        src = inspect.getsource(freshcall).replace('from .common', 'from sfk.common')
        for old, new in (
            ("'no_history'", "'no_past'"),
            ("'every_gate'", "'every_check'"),
            ("'harmless' if", "'small' if"),
        ):
            self.assertIn(old, src)
            mod = types.ModuleType('freshcall_variant')
            exec(compile(src.replace(old, new), 'freshcall_variant', 'exec'), mod.__dict__)  # noqa: S102
            with self.subTest(change=old):
                answers, reasons, duties = every_key(mod.fresh_call)
                self.assertNotEqual((reasons, duties), (set(callwords.REASONS), set(callwords.DUTIES)))


if __name__ == '__main__':
    unittest.main()
