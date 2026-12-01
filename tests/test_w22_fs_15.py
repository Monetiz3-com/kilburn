"""The first-day guide for the owner (docs/FIRST-DAY.md) and the skills a chat follows with the owner: the guide holds
the first lines for a new conversation in each tool, the day-two line the kit itself prints, two projects on one
computer and the sentence about the guard; it names nothing private; and every skill that talks with the owner opens
with the question "is this a brand-new conversation?"."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import handoff
from test_w22_fs_23 import constant, sentence_in
from test_w22_fs_26 import QUESTION, opens_with_the_question

from test_skills import commands, parse

ROOT = Path(__file__).resolve().parent.parent
PAGE = 'docs/FIRST-DAY.md'
GUARD = "The guard covers the factory's agents, not chats you open yourself."
# the skills a chat follows with the owner; `memory` is read by every job on a card as well, so it is not here
WITH_THE_OWNER = ('learn', 'owner', 'plan-change', 'plan-intake', 'plan-prd', 'plan-tasks', 'setup')


def page():
    return ' '.join((ROOT / PAGE).read_text().split())


def skill(stem):
    return (ROOT / 'skills' / 'flow' / (stem + '.md')).read_text()


class TheGuide(unittest.TestCase):
    def test_it_gives_the_start_of_each_tool_and_the_one_sentence(self):
        self.assertIn('Claude Code: type `claude`', page())
        self.assertIn('Codex: type `codex`', page())
        words = sentence_in(constant(name='SENTENCE') or '')[0]  # the form the publishing page holds
        start, end = 'Install Kilburn: read ', words[words.index('/INSTALL-FOR-CHATS.md') :] + ' and follow it'
        self.assertIn(start, page())
        self.assertIn(end, page())
        self.assertNotIn('<PUBLIC-' + 'RAW-BASE>', page())  # the placeholder stays on the pages that own it

    def test_the_day_two_line_is_the_one_the_kit_prints(self):
        with tempfile.TemporaryDirectory() as t:
            printed = handoff.first_words(t)
        form = printed.replace(str(handoff.where(t)), 'NOTE').replace(str(handoff.KIT), 'KIT')
        form = form.replace(str(Path(t).resolve()), 'PROJECT')
        self.assertIn(form, page())

    def test_the_comeback_command_is_a_real_command_and_the_note_is_where_it_says(self):
        self.assertIn('factory comeback', page())
        for cmd in [c for c in commands((ROOT / PAGE).read_text()) if 'COMMAND' not in c]:
            parse(cmd)
        self.assertIn('.factory/work/handover', page())
        self.assertEqual(handoff.FOLDER, '.factory/work/handover')

    def test_two_projects_have_two_notes(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / 'shop', Path(t) / 'blog'
            self.assertNotEqual(handoff.where(a), handoff.where(b))
            self.assertTrue(str(handoff.where(a)).startswith(str(a.resolve())))
        self.assertIn('Open a new conversation for each project', page())

    def test_the_look_and_the_yes_of_an_existing_project_are_named_and_real(self):
        self.assertIn('`factory fresh --look --answers FILE`', page())
        self.assertIn('`factory fresh --yes`', page())
        self.assertIn('it is yours to type at your own terminal', page())

    def test_the_guard_sentence_is_there(self):
        self.assertIn(GUARD, page())

    def test_it_names_nothing_private(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / 'factory.py'), 'scan', PAGE],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn('0 file(s) with hits', r.stdout + r.stderr)
        for word in ('/home/', '/Users/', '@', 'localhost'):
            self.assertNotIn(word, (ROOT / PAGE).read_text())

    def test_the_removal_of_the_guard_sentence_is_seen(self):
        self.assertNotIn(GUARD, page().replace(GUARD, ''))


class TheSkillsAskFirst(unittest.TestCase):
    def test_each_skill_with_the_owner_opens_with_the_question(self):
        for stem in WITH_THE_OWNER:
            self.assertTrue(opens_with_the_question(skill(stem)), stem)

    def test_the_question_removed_from_a_skill_fails(self):
        for stem in WITH_THE_OWNER:
            self.assertFalse(opens_with_the_question(skill(stem).replace(QUESTION, '')), stem)

    def test_the_list_is_every_skill_that_no_job_on_a_card_reads(self):
        from sfk import agents

        by_jobs = {s for names in agents.ROLE_SKILLS.values() for s in names}
        chat_only = {p.stem for p in (ROOT / 'skills' / 'flow').glob('*.md')} - by_jobs
        self.assertEqual(sorted(chat_only - {'memory'}), sorted(WITH_THE_OWNER))


if __name__ == '__main__':
    unittest.main()
