"""No model name is written into the kit as a fact that ages: names come from the owner's settings or the tool's own
answer. The one exception is the data beside modelchoice (each tool's own short level names, "starting guess, not
measured"), which only the probe reads and which is used only after the tool answered `works` (test_w22_probe)."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

KIT = Path(__file__).resolve().parent.parent
NAME = re.compile(
    r'(?i)\b(sonnet|opus|haiku|fable)\b|\b(gpt|gemini)-?\d|(?-i:\bo[34](-mini)?\b)|\bclaude-(opus|sonnet|haiku|fable)'
)
DATA = KIT / 'scripts' / 'modelchoice' / 'levels'
FOLDERS = ('scripts', 'docs', 'templates', 'profiles', 'tools')
# titles of published sources the research records cite, not a name the kit uses
CITED = {'docs/DESIGN.md', 'docs/program/RESEARCH-long-running-agents.md'}
KINDS = {'.py', '.md', '.json', '.yml', '.yaml', '.txt', '.toml', '.sh'}


def files():
    for top in FOLDERS:
        for p in sorted((KIT / top).rglob('*') if (KIT / top).is_dir() else []):
            if p.is_file() and p.suffix in KINDS and '__pycache__' not in p.parts:
                yield p


class NoModelNameTest(unittest.TestCase):
    def test_no_model_name_outside_the_one_data_folder(self):
        found = {}
        for p in files():
            if DATA in p.parents or str(p.relative_to(KIT)) in CITED:
                continue
            hit = NAME.search(p.read_text(errors='replace'))
            if hit:
                found[str(p.relative_to(KIT))] = hit.group(0)
        self.assertEqual(found, {}, 'a model name is written into the kit: take it from settings or the probe')

    def test_the_data_files_are_marked_and_the_tool_default_row_is_empty(self):
        import json

        for p in DATA.glob('*.json'):
            spec = json.loads(p.read_text())
            for rows in spec['tiers'].values():
                self.assertTrue(rows and all(r['note'] == 'starting guess, not measured' for r in rows), p.name)
            self.assertTrue(spec['source'].strip(), p.name)
        self.assertEqual(json.loads((DATA / 'codex.json').read_text())['tiers'], {})  # no stable selector found

    def test_only_the_probe_reads_the_data(self):
        """Nothing but probe.py opens the levels folder or calls its loader: any other path to the names is a way to
        use one the probe has not answered for."""
        readers = []
        for p in files():
            text = p.read_text(errors='replace')
            if p.suffix == '.py' and p.name != 'probe.py' and 'tests' not in p.parts:
                if re.search(r'(?<!\w)_spec\(|modelchoice/levels', text):
                    readers.append(str(p.relative_to(KIT)))
        self.assertEqual(readers, [])
        self.assertEqual((KIT / 'scripts/modelchoice/probe.py').read_text().count("'levels'"), 1)


if __name__ == '__main__':
    unittest.main()
