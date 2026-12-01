"""What an agent is told is built beside the core and decides nothing: no other module of the kit imports it,
`agents.prompt` is the one way in, and the refusal to show an agent the hidden checks folder is applied there."""

import ast
import copy
import unittest
from pathlib import Path

import _paths  # noqa: F401

from fake import CFG
from sfk import agents
from sfk.common import FactoryError

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'


def imports_prompting(path):
    out = []
    for node in ast.walk(ast.parse(path.read_text())):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
        if isinstance(node, ast.ImportFrom):
            names = [node.module or ''] + [a.name for a in node.names]
        if any(n == 'prompting' or n.startswith('prompting.') for n in names):
            out.append(node.lineno)
    return out


class PromptingIsBesideTheCore(unittest.TestCase):
    def test_no_module_imports_it_but_agents_in_exactly_two_functions_prompt_and_map_section(self):
        for path in sorted(SCRIPTS.rglob('*.py')):
            if path.parent.name == 'prompting':
                continue
            with self.subTest(module=str(path.relative_to(SCRIPTS))):
                lines = imports_prompting(path)
                if path.name == 'agents.py' and path.parent.name == 'sfk':
                    body = ast.parse(path.read_text()).body
                    inside = {}
                    for name in ('prompt', 'map_section'):
                        fn = next(n for n in body if getattr(n, 'name', '') == name)
                        inside[name] = [n for n in lines if fn.lineno <= n <= fn.end_lineno]
                    self.assertTrue(all(inside.values()), inside)  # each of the two has its import
                    self.assertEqual(sorted(sum(inside.values(), [])), sorted(lines), 'an import outside the two')
                else:
                    self.assertEqual(lines, [])

    def test_the_refusal_to_show_an_agent_the_hidden_checks_folder_is_applied_by_prompt(self):
        cfg = copy.deepcopy(CFG)
        cfg['hidden_checks_dir'] = '/secret/hidden-checks'
        issue = {'number': 1, 'title': 'T', 'body': '## Goal\nx\n\n## Acceptance\n- y\n'}
        agents.prompt('builder', copy.deepcopy(CFG), issue, {})  # without the folder in the text it is built
        with self.assertRaises(FactoryError) as caught:
            agents.prompt('builder', cfg, issue, {}, feedback='see /secret/hidden-checks/test_x.py')
        self.assertIn('hidden checks folder', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
