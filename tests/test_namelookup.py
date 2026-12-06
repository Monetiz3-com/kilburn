"""`plandecide.namelookup.resolve`: an honestly defined Python name is never called absent; a name only in a comment, a
docstring or a string, or nowhere, is. Written for KI-30's review: every shape of binding the map does not record."""

import ast
import unittest
from pathlib import Path

import _paths  # noqa: F401

from plandecide import namelookup

PY = {'lang': 'Python', 'how': 'parser', 'symbols': []}
HONEST = '''\
"""A module: docstring_only is only said here."""
import json as js
import os.path
from m import name_in, other as aliased
from pkg import (
    first,
    second,
)

a1, b1 = 1, 2
(c1, d1) = 3, 4
x1 = y1 = 5
e1: int
CONST = 3


class DC:
    f1: int
    f2 = 'x'

    def method(self):
        self.attr_set = 1
        global g1
        g1 = 2


DC.f3 = 'y'
for i1 in range(3):
    pass
with open('f') as fh1:
    pass
if (w1 := 4):
    pass
try:
    pass
except ValueError as err1:
    pass
# comment_only is only said here
s1 = 'string_only is only said here'
'''


def look(sym, text=HONEST, path='pkg/m.py', rec=PY):
    return namelookup.resolve(rec, lambda p: text, sym, path)


class EveryShapeOfABindingIsFound(unittest.TestCase):
    def test_each_name_the_map_does_not_record_is_found(self):
        names = (
            'js os name_in aliased first second a1 b1 c1 d1 x1 y1 e1 CONST DC.f1 DC.f2 DC.f3 DC.method '
            'attr_set g1 i1 fh1 w1 err1 json os.path'
        ).split()
        for n in names:
            with self.subTest(name=n):
                self.assertEqual(look(n)[0], 'found', n)

    def test_a_name_with_its_package_in_front_is_found(self):
        self.assertEqual(look('pkg.m.CONST')[0], 'found')
        self.assertEqual(look('m.CONST')[0], 'found')

    def test_a_stub_with_annotation_only_names_is_found(self):
        self.assertEqual(look('limit', 'limit: int\nname: str\n', 'pkg/m.pyi')[0], 'found')


SCOPED = """\
def helper(method, timeout):
    pass


class Other:
    def __init__(self):
        self.timeout = 1


class Base:
    inherited = 1


class Foo(Base):
    pass


class Plain:
    field: int = 0
    kept = 1

    def method(self):
        self.stored = 2

    class Inner:
        deep = 1


Plain.outside = 3
real = 1
"""


class ADottedNameIsLookedForInItsClass(unittest.TestCase):
    def test_what_the_class_holds_is_found(self):
        for n in (
            'Plain.field',
            'Plain.kept',
            'Plain.method',
            'Plain.stored',
            'Plain.Inner',
            'Plain.Inner.deep',
            'Plain.outside',
        ):
            with self.subTest(name=n):
                self.assertEqual(look(n, SCOPED)[0], 'found', n)

    def test_a_name_the_class_does_not_hold_is_absent_even_when_the_class_exists(self):
        self.assertEqual(look('Plain.nothing', SCOPED), ('absent', 'map'))

    def test_a_name_that_is_only_an_argument_or_another_classs_attribute_is_absent(self):
        self.assertEqual(look('Plain.timeout', SCOPED)[0], 'absent')  # `self.timeout` of Other
        self.assertEqual(look('Plain.helper', SCOPED)[0], 'absent')  # a function of the file, not of Plain
        self.assertEqual(look('Plain.Inner.field', SCOPED)[0], 'absent')  # `field` is Plain's, not Inner's

    def test_a_class_with_bases_may_hold_the_name_so_the_whole_file_answers(self):
        self.assertEqual(look('Foo.inherited', SCOPED)[0], 'found')

    def test_a_first_word_that_is_not_a_class_is_looked_for_in_the_whole_file(self):
        self.assertEqual(look('real.method', SCOPED)[0], 'found')  # documented: no class `real`, so file-wide
        self.assertEqual(look('real.nothing_at_all', SCOPED)[0], 'absent')


class AClassMayInheritFromAnotherFile(unittest.TestCase):
    def test_a_member_a_base_from_another_file_may_hold_is_never_absent(self):
        for base in ('Base', 'base.Base', 'make()', 'Mixin[int]'):
            text = 'from base import Base\n\n\nclass Foo(%s):\n    own = 1\n' % base
            with self.subTest(base=base):
                self.assertEqual(look('Foo.method', text), ('found', 'bases'))
                self.assertEqual(look('Foo.own', text), ('found', 'map'))  # its own member is still the map's

    def test_a_metaclass_may_add_members_so_it_is_an_outside_base(self):
        text = 'class Foo(metaclass=Meta):\n    own = 1\n'
        self.assertEqual(look('Foo.made_by_the_metaclass', text), ('found', 'bases'))
        self.assertEqual(look('Foo.own', text), ('found', 'map'))

    def test_a_base_in_this_file_is_followed_and_answers_for_certain(self):
        text = 'class A:\n    m = 1\n\n\nclass B(A):\n    x = 1\n\n\nclass C(B, object):\n    pass\n'
        self.assertEqual(look('B.m', text), ('found', 'map'))
        self.assertEqual(look('C.m', text), ('found', 'map'))  # through B to A
        self.assertEqual(look('C.zzz', text), ('absent', 'map'))

    def test_a_class_with_no_bases_but_object_is_closed(self):
        self.assertEqual(look('Foo.nothing', 'class Foo(object):\n    own = 1\n'), ('absent', 'map'))

    def test_a_top_level_function_the_map_holds_is_not_a_member_of_a_class(self):
        rec = dict(PY, symbols=[{'name': 'Foo'}, {'name': 'helper'}])
        text = 'class Foo:\n    pass\n\n\ndef helper():\n    pass\n'
        self.assertEqual(namelookup.resolve(rec, lambda p: text, 'Foo.helper', 'a.py'), ('absent', 'map'))
        self.assertEqual(
            namelookup.resolve(rec, lambda p: text, 'helper', 'a.py'), ('found', 'map')
        )  # one word: the map


class WhatIsOnlySaidIsAbsent(unittest.TestCase):
    def test_a_comment_a_docstring_a_string_and_nowhere_are_absent(self):
        for n in ('comment_only', 'docstring_only', 'string_only', 'nowhere_at_all'):
            with self.subTest(name=n):
                self.assertEqual(look(n), ('absent', 'map'))

    def test_a_text_that_does_not_parse_is_answered_by_the_words(self):
        broken = 'def (:\n    pass\nname_here = 1\n'
        self.assertEqual(look('name_here', broken), ('found', 'words'))
        self.assertEqual(look('missing_here', broken), ('absent', 'words'))

    def test_the_map_holding_the_name_answers_with_no_read(self):
        rec = dict(PY, symbols=[{'name': 'held'}])
        self.assertEqual(namelookup.resolve(rec, lambda p: 1 / 0, 'held', 'a.py'), ('found', 'map'))


class TheEdges(unittest.TestCase):
    def test_a_file_that_cannot_be_read_is_unread_never_absent(self):
        self.assertEqual(namelookup.resolve(PY, lambda p: None, 'x', 'a.py'), ('unread', 'words'))

    def test_a_file_over_the_cap_is_unread_never_absent(self):
        big = 'x = 1\n' * (namelookup.MOST // 6 + 1)
        self.assertGreater(len(big), namelookup.MOST)
        self.assertEqual(look('anything', big)[0], 'unread')

    def test_a_copy_is_read_where_it_came_from(self):
        asked = []

        def show(p):
            asked.append(p)
            return 'real_name = 1\n'

        rec = dict(PY, copy_of='src/original.py')
        self.assertEqual(namelookup.resolve(rec, show, 'real_name', 'src/copy.py'), ('found', 'map'))
        self.assertEqual(asked, ['src/original.py'])

    def test_the_files_own_module_and_brackets_are_not_part_of_the_name(self):
        self.assertEqual(namelookup.spelled('billing.post_entry()', 'src/billing.py'), 'post_entry')
        self.assertEqual(namelookup.spelled('post_entry', 'src/billing.py'), 'post_entry')
        self.assertEqual(namelookup.spelled('Ledger.post', 'src/billing.py'), 'Ledger.post')

    def test_another_language_is_read_by_its_words(self):
        rec = {'lang': 'Go', 'how': 'rules', 'symbols': []}
        self.assertEqual(look('stop', 'func stop() {}\n', 'a.go', rec), ('found', 'words'))
        self.assertEqual(look('gone', 'func stop() {}\n', 'a.go', rec), ('absent', 'words'))


class TheKitsOwnNamesAreNotRefused(unittest.TestCase):
    """The reviewer's proxy: every name the kit's own scripts bind, asked of the file that binds it."""

    def test_no_name_a_script_binds_is_called_absent(self):
        scripts = Path(__file__).resolve().parent.parent / 'scripts' / 'plandecide'
        asked = 0
        for f in sorted(scripts.glob('*.py')):
            text = f.read_text()
            for n in ast.walk(ast.parse(text)):
                stored = isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                name = getattr(n, 'id' if stored else 'name', None) if stored or hasattr(n, 'name') else None
                if isinstance(name, str):
                    asked += 1
                    self.assertNotEqual(namelookup.resolve(PY, {str(f): text}.get, name, str(f))[0], 'absent', name)
        self.assertGreater(asked, 10)


if __name__ == '__main__':
    unittest.main()
