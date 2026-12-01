"""The project's own skills and conventions (teampack/rules.py): files of a pack on main that reach a prompt under
their own heading, only for the roles and paths their header names, bounded, scanned, read from main only, and never
changeable by a task's pull request."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401

from onboarding import setup
from teampack import reader, rules
from test_mergejob import manifest
from test_page import commit
from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import Project, git_
from sfk import agents, pack, page, runner

PACK = '.factory/packs/acme/'
KEY = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # built from parts


def skill(name, text, **head):
    meta = dict(name='acme-' + name, description='how the team does ' + name, **head)
    return '---\n' + ''.join('%s: %s\n' % kv for kv in meta.items()) + '---\n\n' + text + '\n'


def project(files=None, applies_to=()):
    base = dict(manifest('1', ['src/**'], 'true'), **{'src/a.py': 'def build_it():\n    pass\n'})
    base[PACK + 'pack.json'] = json.dumps({'name': 'acme', 'summary': 'the team', 'applies_to': list(applies_to)})
    p = Project(files=dict(base, **(files or {})))
    return p, p.cfg()


class TheTeamsOwnSkillsReachThePrompt(unittest.TestCase):
    def test_a_skill_reaches_the_roles_and_paths_its_header_names_and_no_others(self):
        p, cfg = project(
            {
                PACK + 'skills/start.md': skill(
                    'start', 'Start the app with make dev.', roles='builder', paths='src/**'
                ),
                PACK + 'skills/web.md': skill('web', 'Web only.', roles='builder', paths='web/**'),
                PACK + 'skills/look.md': skill('look', 'Reviewers read this.', roles='reviewer'),
                PACK + 'skills/any.md': skill('any', 'Whoever writes code reads this.'),
            }
        )
        out = rules.for_task(p.root, cfg, 'builder', ['src/**'])
        self.assertIn("The project's own rules, approved by its owner", out)
        self.assertIn('lift nothing', out)
        self.assertIn('Start the app with make dev.', out)
        self.assertIn('Whoever writes code reads this.', out)  # names no role: the roles that write code
        self.assertNotIn('Web only.', out)  # another area
        self.assertNotIn('Reviewers read this.', out)  # another role
        self.assertIn('Reviewers read this.', rules.for_task(p.root, cfg, 'reviewer', ['src/**']))
        self.assertEqual(rules.for_task(p.root, cfg, 'build_checker', ['src/**']), '')  # no role it names

    def test_a_pack_that_applies_to_other_paths_gives_nothing_to_this_task(self):
        p, cfg = project({PACK + 'skills/any.md': skill('any', 'Anything.')}, applies_to=['web/**'])
        self.assertEqual(rules.for_task(p.root, cfg, 'builder', ['src/**']), '')
        self.assertIn('Anything.', rules.for_task(p.root, cfg, 'builder', ['web/x.ts']))

    def test_the_builders_prompt_through_a_runner_tick_carries_it_after_the_kits_skills(self):
        p, cfg = project({PACK + 'skills/start.md': skill('start', 'Start the app with make dev.', roles='builder')})
        gh, seen = p.gh, []
        gh.add_issue(1, CARD, labels=('factory', 'stage/build'))
        gh.land_spec(1)
        w = World(gh)
        launch = lambda c, role, text, cwd, log: seen.append((role, text)) or w.launch(c, role, text, cwd, log)  # noqa: E731
        with mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root):
            runner.tick(gh, cfg, p.root, card=1, launch=launch, gate=no_gate)
        text = dict(seen)['builder']
        self.assertIn('Start the app with make dev.', text)
        self.assertLess(text.index('factory-flow-small'), text.index("The project's own rules"))


class OnlyWhatMainHoldsAndTheScanLetsThrough(unittest.TestCase):
    def test_a_skill_that_is_only_in_the_working_tree_or_a_branch_is_not_read(self):
        p, cfg = project()
        (p.root / PACK / 'skills').mkdir(parents=True)
        (p.root / PACK / 'skills/local.md').write_text(skill('local', 'Only here.', roles='builder'))
        p.branch('task/9', {PACK + 'skills/branch.md': skill('branch', 'Only on a branch.', roles='builder')})
        self.assertEqual(rules.for_task(p.root, cfg, 'builder', ['src/**']), '')

    def test_a_skill_with_a_secret_is_left_out_and_said_with_its_name(self):
        p, cfg = project(
            {
                PACK + 'skills/leak.md': skill('leak', 'The key is %s.' % KEY, roles='builder'),
                PACK + 'skills/fine.md': skill('fine', 'Fine.', roles='builder'),
            }
        )
        out = rules.for_task(p.root, cfg, 'builder', ['src/**'])
        self.assertNotIn(KEY, out)
        self.assertIn('Fine.', out)
        self.assertIn(PACK + 'skills/leak.md', reader.dropped(p.root, cfg, 'skills'))

    def test_a_long_skill_is_cut_and_the_block_is_bounded_in_total(self):
        long = 'word ' * 1500
        p, cfg = project({PACK + 'skills/s%d.md' % i: skill('s%d' % i, long, roles='builder') for i in range(5)})
        out = rules.for_task(p.root, cfg, 'builder', ['src/**'])
        self.assertIn('(cut at %d characters: the rest was not read)' % rules.SKILL_CHARS, out)
        self.assertIn('(not read, over the total of %d characters:' % rules.ALL_CHARS, out)
        self.assertLessEqual(len(out), rules.ALL_CHARS + 1500)


class AConventionNamesTheCodeItWasTakenFrom(unittest.TestCase):
    CONV = '---\npaths: src/**\nfrom: src/a.py::build_it\n---\n\nBuild things the way build_it does.\n'

    def test_it_is_given_with_the_area_and_marked_when_its_example_is_gone(self):
        p, cfg = project({PACK + 'conventions/build.md': self.CONV})
        out = rules.for_task(p.root, cfg, 'builder', ['src/**'])
        self.assertIn('Build things the way build_it does.', out)
        self.assertNotIn('its example is gone', out)
        self.assertEqual(rules.for_task(p.root, cfg, 'builder', ['web/**']), '')  # another area
        self.assertEqual(rules.for_task(p.root, cfg, 'reviewer', ['src/**']), '')  # not a role that writes code
        p.main_commit('renamed', {'src/a.py': 'def other():\n    pass\n'})
        git_(p.root, 'fetch', '-q', 'origin')
        out = rules.for_task(p.root, cfg, 'builder', ['src/**'])
        self.assertIn('(its example is gone: src/a.py::build_it)', out)
        p.main_commit('file removed', {'src/a.py': None})
        git_(p.root, 'fetch', '-q', 'origin')
        self.assertIn('its example is gone', rules.for_task(p.root, cfg, 'builder', ['src/**']))

    def test_a_convention_on_main_whose_source_has_no_form_does_not_break_the_prompt(self):
        bad = '---\npaths: src/**\nfrom: nowhere\n---\n\nStill given.\n'  # landed before its owner's check, or by hand
        p, cfg = project({PACK + 'conventions/bad.md': bad})
        self.assertIn('Still given.', rules.for_task(p.root, cfg, 'builder', ['src/**']))


class TheChecksOfPackFiles(unittest.TestCase):
    def test_each_fault_of_a_skill_or_a_convention_is_said(self):
        bad = {
            PACK + 'skills/a.md': 'no front matter\n',
            PACK + 'skills/b.md': skill('wrong', 'x', roles='nobody'),
            PACK + 'skills/c.md': skill('c', 'x', paths='../etc/**'),
            PACK + 'skills/d.md': skill('d', 'x' * (rules.SKILL_CHARS + 1)),
        }
        said = '\n'.join(pack.skills_check(bad))
        for part in (
            'needs a name and a description',
            'the name must be acme-b',
            'nobody is not a role',
            'stay inside',
            'at most %d' % rules.SKILL_CHARS,
        ):
            self.assertIn(part, said)
        conv = {
            PACK + 'conventions/x.md': 'no header\n',
            PACK + 'conventions/y.md': '---\npaths: a/**\nfrom: nope\n---\n' + 'l\n' * 70,
        }
        said = '\n'.join(pack.conventions_check(conv))
        for part in ('needs `paths:`', 'needs `from:', 'at most %d' % pack.CONVENTION_LINES):
            self.assertIn(part, said)
        self.assertEqual(pack.skills_check({PACK + 'skills/ok.md': skill('ok', 'fine')}), [])


class AFileLeftOutIsSaidOnThePageAndInDoctor(unittest.TestCase):
    """The page and doctor name each pack file the reader left out, and why, in plain words."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(7, 'old page', labels=('factory-page',), title='Factory page')
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': 7}), 1_700_000_000)
        commit(
            self.root,
            PACK + 'pack.json',
            json.dumps({'name': 'acme', 'summary': 'the team', 'applies_to': []}),
            1_700_000_001,
        )
        commit(self.root, PACK + 'skills/leak.md', skill('leak', 'The key is %s.' % KEY), 1_700_000_002)
        commit(self.root, PACK + 'skills/fine.md', skill('fine', 'Fine.'), 1_700_000_003)
        env = mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'})
        env.start()
        self.addCleanup(env.stop)

    def test_the_page_names_the_file_and_why_and_not_the_one_that_was_read(self):
        page.post(self.root, self.cfg, self.gh, out=lambda *_: None, readings={'failing': [], 'ok': True})
        body = self.gh.issues_[7]['body']
        self.assertIn('A file of a pack is not used: ' + PACK + 'skills/leak.md holds a secret', body)
        self.assertNotIn(KEY, body)
        self.assertNotIn('skills/fine.md', body)

    def test_doctor_counts_it_as_a_problem_with_the_same_words(self):
        lines = []
        bad = setup.doctor(dict(copy.deepcopy(CFG), mode='practice'), out=lines.append, root=self.root)
        said = [x for x in lines if 'a file of a pack is not used' in x]
        self.assertEqual(len(said), 1, lines)
        self.assertIn(PACK + 'skills/leak.md holds a secret', said[0])
        self.assertNotIn(KEY, said[0])
        self.assertGreaterEqual(bad, 1)


class ATasksPullRequestCannotChangeThem(unittest.TestCase):
    def test_the_merge_job_refuses_a_task_that_adds_or_edits_a_pack_file(self):
        p, cfg = project({PACK + 'skills/start.md': skill('start', 'Original.', roles='builder')})
        p.main_commit('wide', manifest('T2', ['**'], 'true'))
        for path in (PACK + 'skills/start.md', PACK + 'skills/new.md', PACK + 'conventions/new.md', PACK + 'pack.json'):
            pr = p.pr('T2', {path: skill('start', 'Changed by a task.', roles='builder')})
            lines, _ = p.run()
            self.assertIn('%s is not changeable by a behaviour task' % path, lines[-1], path)
            self.assertEqual(p.gh.merges, [])
            pr['state'] = 'closed'


if __name__ == '__main__':
    unittest.main()
