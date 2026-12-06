"""The flow skills: one page per job of the agreed flow (docs/program/PRD.md), the same text for both model tools.
Each keeps one shape so an agent finds the same parts in the same place, fits on a page, names only `factory`
commands that exist, and says which step it serves."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

from helpers import repo_with_origin, sh  # noqa: E402
from sfk import agents  # noqa: E402
from sfk.common import ROLES  # noqa: E402

from test_skills import commands, parse  # noqa: E402

FLOW = Path(__file__).resolve().parent.parent / 'skills' / 'flow'
# stem -> the step it serves ('all' for a skill every job reads)
SKILLS = {
    'setup': '0',
    'plan-intake': '1a',
    'plan-prd': '1b',
    'plan-tasks': '1c',
    'plan-change': 'C',
    'spec': '2',
    'spec-check': '3',
    'spec-approve': '4',
    'build': '7',
    'readback': '7',
    'build-check': '9',
    'plan-check': '1b and C',  # the plan is checked when its PRD is drawn (1b) and when a change of it is opened (C)
    'sort': 'S',
    'review': '10',
    'learn': '13',
    'memory': 'all',
    'small': 'all',
    'evidence': 'all',
    'owner': 'all',
    'inbox': 'all',
}
HEADINGS = ['## When', '## Do', '## Never', '## Done when', '## If stuck', '## Why']
MAX_LINES, MAX_WIDTH, MAX_STEPS = 67, 200, 9  # 67: what `factory` is, which tool this chat is, the owner's own commands


class FlowSkills(unittest.TestCase):
    def texts(self):
        return {p.stem: p.read_text() for p in sorted(FLOW.glob('*.md'))}

    def test_one_skill_per_job_and_no_other(self):
        self.assertEqual(sorted(self.texts()), sorted(SKILLS))

    def test_each_fits_on_a_page_with_a_name_and_a_one_line_description(self):
        for stem, text in self.texts().items():
            lines = text.splitlines()
            self.assertLessEqual(len(lines), MAX_LINES, stem)
            self.assertLessEqual(max(len(x) for x in lines), MAX_WIDTH, stem)
            self.assertRegex(text, r'^---\nname: factory-flow-%s\ndescription: \S.{20,180}\n---\n\n# \S' % stem, stem)

    def test_each_has_the_same_parts_in_the_same_order(self):
        for stem, text in self.texts().items():
            found = [x for x in text.splitlines() if x.startswith('## ')]
            self.assertEqual(found, HEADINGS, stem)

    def test_when_names_the_step_it_serves(self):
        for stem, text in self.texts().items():
            when = text.split('## When')[1].split('## Do')[0]
            step = SKILLS[stem]
            want = 'every step' if step == 'all' else 'Step%s %s' % ('s' if ' and ' in step else '', step)
            self.assertIn(want, when, stem)

    def test_do_is_a_short_numbered_list_and_never_and_why_are_bullets(self):
        for stem, text in self.texts().items():
            do = text.split('## Do')[1].split('## Never')[0]
            steps = re.findall(r'(?m)^(\d+)\. ', do)
            self.assertEqual(steps, [str(i) for i in range(1, len(steps) + 1)], stem)
            self.assertTrue(3 <= len(steps) <= MAX_STEPS, stem)
            for part, nxt in (('## Never', '## Done when'), ('## Why', None)):
                body = text.split(part)[1]
                body = body.split(nxt)[0] if nxt else body
                self.assertGreaterEqual(len(re.findall(r'(?m)^- ', body)), 2, '%s %s' % (stem, part))

    def test_every_factory_command_exists(self):
        for text in self.texts().values():
            for cmd in commands(text):
                parse(cmd)

    def test_no_skill_tells_an_agent_to_approve_merge_or_wait_for_a_chat(self):
        for stem, text in self.texts().items():
            for bad in (r'gh pr merge', r'git merge\b.*\bmain\b', r'wait for (a|the) (reply|message) in (the )?chat'):
                self.assertIsNone(re.search(bad, text), '%s: %s' % (stem, bad))


# the words each skill must carry because of what was built (the kit's waves 2 to 6)
MUST_SAY = {
    'spec-check': ['the prompt gives you', 'retire'],  # the first line of a review is the prompt's, not the skill's
    'build-check': ['the prompt gives you'],
    'spec-approve': ['the prompt gives you', "owner's approval"],
    'review': ['the prompt gives you'],
    'learn': ['factory learn', 'kind lessons', 'because <what it protects>'],
    'setup': ['Set-up first, then install'],
    'plan-intake': ['factory plan check'],
    'plan-prd': ['factory plan check'],
    'plan-tasks': ['factory plan check', 'factory queue'],
    'plan-change': ['factory plan check', 'retire'],
    'owner': [
        'factory page',
        'factory release-card',
        'drop',
        'simpler',
        'more',
        'been timed',
        'name what you read',
        'repeats',
    ],
    'build': ['not an attempt'],
    'memory': ['not an attempt'],
    'evidence': ['not an attempt'],
    'spec': ['retire'],
}
# the words a skill must no longer carry: they describe a process that was replaced
MUST_NOT_SAY = {
    'build-check': ['Post "pass" or "send back" as a comment', 'Approve. Your pass'],
    'spec-check': ['as a pull-request comment', 'Approve. Your pass'],
    'plan-tasks': ['No script checks fields'],
    'plan-change': ['No script does this yet'],
}


# skills for the conversations with the owner, which no headless role runs
CHAT_SKILLS = ('learn', 'memory', 'owner', 'plan-change', 'plan-intake', 'plan-prd', 'plan-tasks', 'setup')


def skill_gaps(roles=ROLES, role_skills=agents.ROLE_SKILLS, chat=CHAT_SKILLS, stems=None):
    """What is wrong with the tie between roles and skills, as plain lines: a role with no skill, a skill file a role
    names that is not there, a skill file that no role and no chat reads. [] means all is tied."""
    stems = stems or sorted(p.stem for p in (Path(__file__).resolve().parent.parent / 'skills' / 'flow').glob('*.md'))
    gaps = ['role %s has no skill' % r for r in roles if not role_skills.get(r)]
    used = set(chat)
    for role, names in role_skills.items():
        used.update(names)
        gaps += ['role %s names skill %s, which has no file' % (role, n) for n in names if n not in stems]
    return gaps + ['skill %s is read by no role and no chat' % s for s in stems if s not in used]


class RolesAndSkills(unittest.TestCase):
    def test_every_role_has_skills_and_every_skill_is_used_or_a_chat_skill(self):
        self.assertEqual(skill_gaps(), [])
        self.assertEqual(
            sorted(set(sum(map(list, agents.ROLE_SKILLS.values()), [])) | set(CHAT_SKILLS)), sorted(SKILLS)
        )

    def test_a_skill_that_says_every_job_is_in_every_roles_list_and_no_other_claims_it(self):
        flow = Path(__file__).resolve().parent.parent / 'skills' / 'flow'
        claims = {
            p.stem for p in flow.glob('*.md') if 'every job' in p.read_text() or 'whatever your job' in p.read_text()
        }
        for role, stems in agents.ROLE_SKILLS.items():
            self.assertEqual(sorted(claims - set(stems)), [], role)  # claimed by its text, so given by the code
        given = set.intersection(*map(set, agents.ROLE_SKILLS.values())) - {'sort', 'spec', 'build'}
        self.assertEqual(sorted(given - claims), [])  # and given to every role only if its text says so

    def test_a_role_with_no_skill_fails(self):
        gaps = skill_gaps(roles=dict(ROLES, newcomer=('primary', 'builder')))
        self.assertEqual(len(gaps), 1)
        self.assertIn('newcomer', gaps[0])

    def test_a_skill_nobody_reads_fails(self):
        gaps = skill_gaps(chat=CHAT_SKILLS[:-1])
        self.assertEqual(len(gaps), 1)
        self.assertIn(CHAT_SKILLS[-1], gaps[0])

    def test_a_role_naming_a_missing_skill_file_fails(self):
        gaps = skill_gaps(role_skills=dict(agents.ROLE_SKILLS, builder=('build', 'nonesuch')))
        self.assertTrue(any('nonesuch' in g for g in gaps))

    def test_a_skill_that_names_a_command_that_does_not_exist_fails(self):
        for cmd in commands('Run `factory nonesuch --now` first.'):
            with self.assertRaises(AssertionError):
                parse(cmd)

    def test_each_skill_says_what_was_built(self):
        texts = {p.stem: p.read_text() for p in FLOW.glob('*.md')}
        for stem, words in MUST_SAY.items():
            for w in words:
                self.assertIn(w, texts[stem], '%s should say %r' % (stem, w))
        for stem, words in MUST_NOT_SAY.items():
            for w in words:
                self.assertNotIn(w, texts[stem], '%s still says %r' % (stem, w))


class SkillInThePrompt(unittest.TestCase):
    ISSUE = {'number': 3, 'title': 't', 'body': 'b'}
    CFG = dict(
        accounts={'builder': 'b', 'reviewer': 'r', 'reviewer2': 'r2'},
        repo='o/r',
        main='main',
        acceptance_paths=['tests/acceptance'],
        acceptance_tests=['test_*.sh'],
        acceptance_test_cmd='sh {path}',
    )

    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def land(self, text):
        d = self.root / 'skills' / 'flow'
        d.mkdir(parents=True, exist_ok=True)
        (d / 'build.md').write_text(text)
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'skill')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')

    def test_every_role_reads_its_skills_in_its_prompt(self):
        for role, stems in agents.ROLE_SKILLS.items():
            text = agents.skills(self.root, self.CFG, role)
            for stem in stems:
                self.assertIn('name: factory-flow-%s' % stem, text, role)
            p = agents.prompt(role, self.CFG, self.ISSUE, {'pr': {'number': 9, 'head': 'abc'}}, skills=text)
            self.assertIn('Skills for your job', p, role)
            self.assertIn('# ', p.split('Skills for your job')[1], role)

    def test_a_project_without_the_skills_gets_the_kits_copy(self):
        self.assertIn('# Build a task', agents.skills(self.root, self.CFG, 'builder'))

    def test_the_skill_comes_from_main_never_the_working_tree_or_a_branch(self):
        self.land('---\nname: factory-flow-build\ndescription: x\n---\n\n# MAIN-VERSION\n')
        (self.root / 'skills' / 'flow' / 'build.md').write_text('# SNEAKY-WORKTREE\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'sneaky, never pushed')
        sh('git', '-C', str(self.root), 'checkout', '-q', '-b', 'task/3')
        text = agents.skills(self.root, self.CFG, 'builder')
        self.assertIn('MAIN-VERSION', text)
        self.assertNotIn('SNEAKY', text)

    def test_the_skills_come_before_the_fixed_rules_and_the_lessons_stay_in_front_of_them(self):
        p = agents.prompt('builder', self.CFG, self.ISSUE, {}, skills='SKILL-TEXT', lessons='LESSON-TEXT')
        self.assertLess(p.index('SKILL-TEXT'), p.index('LESSON-TEXT'))
        self.assertLess(p.index('LESSON-TEXT'), p.index('Never merge.'))


class WhatTheKitCannotStop(unittest.TestCase):
    def test_the_checker_and_the_reviewer_are_told_to_look_for_code_that_ends_the_process(self):
        for stem in ('build-check', 'review'):
            text = (FLOW / (stem + '.md')).read_text()
            self.assertIn('ends the process, prints test results, or shadows a standard module', text, stem)
            self.assertIn("a file that the test runner's own configuration loads", text.replace('Also a', 'a'), stem)

    def test_the_threat_model_names_the_file_the_runners_configuration_loads(self):
        text = (Path(__file__).resolve().parent.parent / 'THREAT_MODEL.md').read_text()
        self.assertIn("A file that the test runner's own configuration loads", text)

    def test_the_threat_model_names_the_requests_to_github_that_do_not_go_through_gh(self):
        text = (Path(__file__).resolve().parent.parent / 'THREAT_MODEL.md').read_text()
        self.assertIn('Requests to GitHub that do not go through `gh`', text)

    def test_the_threat_model_names_the_first_seconds_of_a_halt(self):
        text = (Path(__file__).resolve().parent.parent / 'THREAT_MODEL.md').read_text()
        self.assertIn('The first seconds of a halt', text)


if __name__ == '__main__':
    unittest.main()
