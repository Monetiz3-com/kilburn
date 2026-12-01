"""docs/SKILLS.md is held to skills/flow/: every skill file is listed and every listed skill exists; each entry gives
the step the skill serves (from test_flow_skills), the side and roles that read it (from agents.ROLE_SKILLS and
common.ROLES), and its description, what it must produce ("Done when") and what it must never do ("Never") word for
word as the skill says them."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_flow_skills import SKILLS as STEPS

from sfk import agents, common

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'SKILLS.md').read_text()
FILES = {p.stem: p.read_text() for p in sorted((ROOT / 'skills' / 'flow').glob('*.md'))}


def bullets(text, heading):
    """The bullets under `## heading` of a skill, each wrapped line joined into one line."""
    body = text.split('## %s\n' % heading, 1)[1].split('\n## ', 1)[0]
    out = []
    for line in body.splitlines():
        if line.startswith('- '):
            out.append(line[2:].strip())
        elif line.strip() and out:
            out[-1] += ' ' + line.strip()
    return out


def description(text):
    return re.search(r'^description: (.*)$', text, re.M)[1].strip()


def chat_side(stem):
    """The side of a skill no role carries: the planning tool is the primary side's."""
    return 'primary' if 'You are the primary side' in FILES[stem] else 'primary (the planning tool)'


def readers(stem):
    """The roles whose prompt carries the skill, and the sides those roles are on."""
    roles = sorted(r for r, skills in agents.ROLE_SKILLS.items() if stem in skills)
    return roles, sorted({common.ROLES[r][0] for r in roles})


def entries():
    """{stem: the entry's lines}: each `### `stem`` heading to the next heading."""
    out, name = {}, None
    for line in TEXT.splitlines():
        m = re.match(r'### `([a-z-]+)`', line)
        if m:
            name = m[1]
            out[name] = []
        elif re.match(r'#{1,3} ', line):
            name = None
        elif name:
            out[name].append(line)
    return out


def field(lines, label):
    for line in lines:
        if line.startswith('- **%s:**' % label):
            return line.split(':**', 1)[1].strip()
    raise AssertionError('no %s' % label)


def listed(lines, label):
    """The bullets nested under `- **label:**` (indented two spaces)."""
    i = next(n for n, x in enumerate(lines) if x.startswith('- **%s:**' % label))
    out = []
    for x in lines[i + 1 :]:
        if x.startswith('  - '):
            out.append(x[4:].strip())
        elif not x.startswith('- ') and x.strip() == '':
            continue
        else:
            break
    return out


class EverySkillIsHere(unittest.TestCase):
    def test_every_skill_file_has_an_entry_and_every_entry_is_a_skill(self):
        self.assertEqual(sorted(entries()), sorted(FILES))

    def test_the_table_at_the_top_lists_each_skill_once(self):
        top = TEXT.split('## The skills', 1)[0]
        names = re.findall(r'^\| \[`([a-z-]+)`\]', top, re.M)
        self.assertEqual(sorted(names), sorted(FILES))

    def test_each_entry_names_the_step_the_skill_serves(self):
        for stem, lines in entries().items():
            self.assertEqual(field(lines, 'Step'), STEPS[stem], stem)

    def test_each_entry_names_the_roles_and_side_that_read_it(self):
        for stem, lines in entries().items():
            roles, sides = readers(stem)
            said = field(lines, 'Read by')
            if roles:
                self.assertEqual(re.findall(r'`([a-z0-9_]+)`', said), roles, stem)
                self.assertEqual(field(lines, 'Side'), ' and '.join(sides), stem)
            else:  # not in an agent's prompt: installed for the planning tool, which reads it by name
                self.assertNotIn('`', said, stem)
                self.assertIn('planning tool', said, stem)
                self.assertEqual(field(lines, 'Side'), chat_side(stem), stem)

    def test_the_plan_check_serves_steps_1b_and_c_and_the_page_no_longer_calls_it_an_error(self):
        self.assertEqual(STEPS['plan-check'], '1b and C')
        self.assertNotIn('known error', TEXT)

    def test_the_table_at_the_top_says_what_each_section_and_the_code_say(self):
        top = TEXT.split('## The skills', 1)[0]
        seen = 0
        for m in re.finditer(r'^\| \[`([a-z-]+)`\]\(#[a-z-]+\) \| ([^|]*) \| ([^|]*) \| ([^|]*) \|$', top, re.M):
            stem, step, side, by = m[1], m[2].strip(), m[3].strip(), m[4].strip()
            roles, sides = readers(stem)
            self.assertEqual(step, STEPS[stem], stem)
            self.assertEqual(side, ' and '.join(sides) if roles else chat_side(stem), stem)
            self.assertEqual(re.findall(r'`([a-z0-9_]+)`', by) if roles else by, roles or 'the planning tool', stem)
            seen += 1
        self.assertEqual(seen, len(FILES))

    def test_a_skill_no_role_carries_says_so_and_is_installed_for_the_planning_tool(self):
        from onboarding import install

        self.assertEqual(sorted(install.kit_skills()), sorted('factory-flow-%s' % s for s in FILES))

    def test_the_description_what_it_must_produce_and_what_it_must_never_do_are_the_skills_own_words(self):
        for stem, lines in entries().items():
            self.assertEqual(field(lines, 'Description'), description(FILES[stem]), stem)
            self.assertEqual(listed(lines, 'It must produce'), bullets(FILES[stem], 'Done when'), stem)
            self.assertEqual(listed(lines, 'It must never'), bullets(FILES[stem], 'Never'), stem)


if __name__ == '__main__':
    unittest.main()
