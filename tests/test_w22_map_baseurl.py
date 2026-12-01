"""A bare import that a tsconfig `baseUrl` makes a file of the project is followed as that file, not filed as a library.
Each test builds a real git project and goes through the real command (`factory map show FILE`)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo

PAD = '// padding\n' * 40


class BaseUrl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        cls.r.commit(
            {
                'web/tsconfig.json': '{"compilerOptions": {"baseUrl": "src"}}',
                'web/src/app.ts': "import { Btn } from 'components/btn';\nimport React from 'react';\n"
                + 'export const A = 1;\n'
                + PAD,
                'web/src/components/btn.ts': 'export class Btn {}\n' + PAD,
                'web/nested/tsconfig.json': '{"compilerOptions": {"baseUrl": "lib"}}',
                'web/nested/use.ts': "import { Btn } from 'components/btn';\nexport const U = 1;\n" + PAD,
                'web/nested/lib/components/btn.ts': 'export class Btn {}\n' + PAD,
                'plain/tsconfig.json': '{"compilerOptions": {}}',
                'plain/src/app.ts': "import { Btn } from 'components/btn';\nexport const P = 1;\n" + PAD,
                'plain/src/components/btn.ts': 'export class Btn {}\n' + PAD,
            }
        )
        assert cls.r.run('build')[0] == 0

    def imports(self, path):
        code, out = self.r.run('show', path)
        return out

    def test_a_bare_import_under_the_base_url_is_the_file_and_a_library_name_stays_a_library(self):
        out = self.imports('web/src/app.ts')
        self.assertIn('Imports from this project: web/src/components/btn.ts.', out)
        self.assertNotIn('react', out.split('Imports from this project')[1])

    def test_the_nearest_config_decides_which_base_url_a_file_answers_to(self):
        self.assertIn('Imports from this project: web/nested/lib/components/btn.ts.', self.imports('web/nested/use.ts'))

    def test_without_a_base_url_the_same_import_is_not_a_file_of_the_project(self):
        self.assertNotIn('Imports from this project', self.imports('plain/src/app.ts'))


if __name__ == '__main__':
    unittest.main()
