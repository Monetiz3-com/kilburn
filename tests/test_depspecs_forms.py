"""The reader of a `pyproject.toml` reads every place a package is named, or says it cannot: a form it does not know
is never read as "no packages", so the package limit is never silent for it."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from depspecs.pyproject import CannotRead

from sfk import limits

READ = {
    'project dependencies': ('[project]\ndependencies = ["rich>=1"]\n', {'rich'}),
    'optional dependencies': ('[project.optional-dependencies]\ndev = ["pytest>=7", "black"]\n', {'pytest', 'black'}),
    'a dependency group': ('[dependency-groups]\ntest = [\n  "pytest",\n  "coverage",\n]\n', {'pytest', 'coverage'}),
    'the build system': ('[build-system]\nrequires = ["setuptools>=61", "wheel"]\nbuild-backend = "x"\n',
                         {'setuptools', 'wheel'}),
    'a uv dev list': ('[tool.uv]\npackage = false\ndev-dependencies = ["ruff"]\n', {'ruff'}),
    'a pdm dev group': ('[tool.pdm.dev-dependencies]\nlint = ["flake8"]\n', {'flake8'}),
    'poetry dependencies': ('[tool.poetry.dependencies]\npython = "^3.9"\nrequests = "^2"\n'
                            'httpx = { version = "1", extras = ["http2"] }\n', {'requests', 'httpx'}),
    'poetry dev dependencies': ('[tool.poetry.dev-dependencies]\npytest = "^7"\n', {'pytest'}),
    'a poetry group': ('[tool.poetry.group.dev.dependencies]\n"zope.interface" = "*"\n', {'zope.interface'}),
    'a poetry table of one package': ('[tool.poetry.dependencies.rich]\nversion = "1"\n', {'rich'}),
    'a quoted key': ('[project]\n"dependencies" = ["rich"]\n', {'rich'}),
}  # fmt: skip
REFUSED = {
    'poetry dependencies as an inline table': '[tool.poetry]\ndependencies = { rich = "1" }\n',
    'poetry as an inline table': '[tool]\npoetry = { dependencies = { rich = "1" } }\n',
    'a dotted poetry key': '[tool.poetry]\ndependencies.rich = "1"\n',
    'a dotted key at the top': 'tool.poetry.dependencies.rich = "1"\n',
    'a poetry group with an inline table': '[tool.poetry.group.dev]\ndependencies = { rich = "1" }\n',
    'a group that includes another': '[dependency-groups]\nall = [{ include-group = "test" }]\n',
    'the groups as an inline table': 'dependency-groups = { test = ["rich"] }\n',
    'the build system as an inline table': 'build-system = { requires = ["rich"] }\n',
    'a dotted uv list': '[tool.uv]\ndev-dependencies.extra = ["rich"]\n',
    'uv as an inline table': '[tool]\nuv = { dev-dependencies = ["rich"] }\n',
    'a pdm list as an inline table': '[tool.pdm]\ndev-dependencies = { lint = ["flake8"] }\n',
}


class EveryPlaceAPackageIsNamed(unittest.TestCase):
    def test_each_form_the_reader_knows_gives_its_packages(self):
        for name, (text, want) in READ.items():
            with self.subTest(name):
                self.assertEqual(limits.names_in('pyproject.toml', text), want)

    def test_each_form_it_does_not_know_is_cannot_read_never_none(self):
        for name, text in REFUSED.items():
            with self.subTest(name), self.assertRaises(CannotRead):
                limits.names_in('pyproject.toml', text)

    def test_a_file_with_none_of_these_tables_names_no_package(self):
        self.assertEqual(limits.names_in('pyproject.toml', '[tool.ruff]\nline-length = 120\n'), set())


if __name__ == '__main__':
    unittest.main()
