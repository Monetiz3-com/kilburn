"""The stand-ins of the infrastructure modules (tests/infra_stand_in.py) put back only the module-table entries
they set: a module imported for the first time while they were on stays imported, and is the one object the package
holds, so no test meets two copies of a module by which files ran before it."""

import importlib
import sys
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import infra
from infra_stand_in import start


class TheStandInsPutBackOnlyTheirOwn(unittest.TestCase):
    def test_a_module_first_imported_while_a_stand_in_is_on_is_one_object_after_it(self):
        saved = {n: sys.modules.pop(n) for n in ('infra.lint',) if n in sys.modules}
        had = infra.__dict__.pop('lint', None)

        def put_back():
            sys.modules.pop('infra.lint', None)
            infra.__dict__.pop('lint', None)
            sys.modules.update(saved)
            if had is not None:
                infra.lint = had

        self.addCleanup(put_back)
        self.addCleanup(mock.patch.stopall)
        start({'infra.plan': object()})  # the plan reader stood in; the lint is imported for real meanwhile
        real = importlib.import_module('infra.lint')
        mock.patch.stopall()
        self.assertIs(infra.lint, real)
        self.assertIs(sys.modules['infra.lint'], real)
        self.assertIs(importlib.import_module('infra.lint'), real)

    def test_the_entries_it_set_are_gone_or_what_they_were(self):
        before = sys.modules.get('infra.plan')
        self.addCleanup(mock.patch.stopall)
        stand_in = object()
        start({'infra.plan': stand_in})
        self.assertIs(sys.modules['infra.plan'], stand_in)
        mock.patch.stopall()
        self.assertIs(sys.modules.get('infra.plan'), before)


if __name__ == '__main__':
    unittest.main()
