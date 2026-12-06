"""Adopting a half-built project without one hand edit: the items AD1 to AD8,
each through the real entry (the command line, set-up, install, the plan check, `doctor`) and each with a test that
fails when the guarded line is taken out."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_wizard import NINE, NineQuestions

from fake import REQ_MIN
from helpers import repo_with_origin, trusted
from sfk.common import config_problems, load_config

FACTORY = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
RULES = '# Our rules\nAuthoring is closed: do not add files here.\n'


class AD1InstallNeverTouchesAnExistingInstructionFile(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        (self.root / 'CLAUDE.md').write_text(RULES)
        mock.patch.dict(os.environ, {'HOME': str(self.home), 'FACTORY_ROOT': str(self.root)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def settings(self, **body):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text(
            json.dumps(trusted(self.root, dict(body)))
        )  # a file set-up wrote

    def install(self):
        r = subprocess.run(
            [sys.executable, str(FACTORY), 'install', '--tool', 'claude-code', '--before-set-up'],
            cwd=self.root,
            env=dict(os.environ),
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_an_old_settings_file_does_not_open_the_instruction_file(self):
        self.settings(repo='acme/widgets', max_failures=3)  # the older kit's file: no word about the project kind
        self.install()
        self.assertEqual((self.root / 'CLAUDE.md').read_text(), RULES)
        self.assertFalse((self.root / '.claude' / 'skills').exists())  # the project's own folders are left alone

    def test_a_settings_file_that_says_existing_does_not_either(self):
        self.settings(repo='acme/widgets', project='existing')
        self.install()
        self.assertEqual((self.root / 'CLAUDE.md').read_text(), RULES)

    def test_with_no_settings_file_the_instruction_file_is_left_alone_too(self):
        self.install()
        self.assertEqual((self.root / 'CLAUDE.md').read_text(), RULES)

    def test_a_new_project_that_set_up_wrote_gets_its_map(self):
        self.settings(repo='acme/widgets', project='new')
        self.install()
        self.assertIn('factory-kit:begin', (self.root / 'CLAUDE.md').read_text())


class AD3EveryFileThroughTheProjectsFormatter(unittest.TestCase):
    setUp = NineQuestions.setUp

    def formatter(self):
        """A formatter that marks every markdown file it is given and records what it was given."""
        log = self.root / 'format.log'
        script = Path(self.tmp) / 'fmt.sh'
        script.write_text(
            '#!/bin/sh\nfor f in "$@"; do\n  echo "$f" >> %s\n'
            '  case "$f" in *.md) echo "<!-- formatted -->" >> "$f";; esac\ndone\n' % log
        )
        script.chmod(0o755)
        return str(script), log

    def run_set_up(self, **answers):
        from onboarding import wizard

        from fake import FakeGitHub

        builder = FakeGitHub()
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, checks_on='computer', mode='practice', project='new', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), builder),
        )
        return builder, '\n'.join(lines)

    def test_every_file_set_up_writes_goes_through_the_formatter_before_it_is_committed(self):
        cmd, log = self.formatter()
        builder, _ = self.run_set_up(format_cmd=cmd)
        given = log.read_text().split()
        self.assertTrue(any(x.endswith('lessons.md') for x in given), given)
        self.assertTrue(any(x.endswith('config.json') for x in given), given)
        for rel, text in builder.pushed['factory/setup'].items():  # what the settings pull request carries
            if rel.endswith('.md'):
                self.assertTrue(text.rstrip().endswith('<!-- formatted -->'), rel)

    def test_a_formatter_that_cannot_run_never_stops_set_up_and_is_said(self):
        builder, said = self.run_set_up(format_cmd='definitely-not-a-formatter --write')
        self.assertIn('did not handle', said)  # said to the owner, through set-up's own output
        self.assertTrue(builder.pushed['factory/setup'])

    def test_with_no_formatter_nothing_is_run(self):
        builder, _ = self.run_set_up()
        self.assertFalse((self.root / 'format.log').exists())
        self.assertTrue(builder.pushed['factory/setup'])

    def test_the_formatter_is_found_in_the_projects_own_files(self):
        from onboarding import wizard

        (self.root / 'package.json').write_text(json.dumps({'devDependencies': {'prettier': '^3'}}))
        self.assertIn('prettier', wizard.find_formatter(self.root))
        (self.root / 'package.json').unlink()
        (self.root / 'pyproject.toml').write_text('[tool.ruff]\nline-length = 100\n')
        self.assertIn('ruff format', wizard.find_formatter(self.root))
        (self.root / 'pyproject.toml').unlink()
        self.assertEqual(wizard.find_formatter(self.root), '')

    def test_the_agents_finishing_instructions_run_it_before_every_push(self):
        from fake import CFG
        from sfk import agents

        for role in ('builder', 'spec_writer'):
            text = agents.prompt(
                role, dict(CFG, format_cmd='npx prettier --write {files}'), {'number': 3, 'title': 't', 'body': 'b'}, {}
            )
            self.assertIn('npx prettier --write', text, role)
            self.assertIn('Before you push', text, role)
            self.assertNotIn(
                'prettier', agents.prompt(role, dict(CFG, format_cmd=''), {'number': 3, 'title': 't', 'body': 'b'}, {})
            )


WORKFLOW = """name: merge-queue
on:
  pull_request:
    types: [labeled]
jobs:
  land:
    if: contains(github.event.pull_request.labels.*.name, 'ready-to-land')
    runs-on: ubuntu-latest
    steps:
      - run: echo land
"""


class AD4NothingAsksTheOwnerToEditAFile(unittest.TestCase):
    setUp = NineQuestions.setUp

    def project(self):
        (self.root / 'package.json').write_text(json.dumps({'scripts': {'test': 'vitest run', 'build': 'tsc'}}))
        wf = self.root / '.github' / 'workflows'
        wf.mkdir(parents=True)
        (wf / 'merge-queue.yml').write_text(WORKFLOW)

    def run_set_up(self, **answers):
        from onboarding import wizard

        from fake import FakeGitHub

        base = {k: v for k, v in NINE.items() if k not in ('test_cmd', 'project')}
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(base, **dict(dict(checks_on='computer', mode='practice', project='existing'), **answers)),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return json.loads((self.root / '.factory' / 'config.json').read_text()), '\n'.join(lines)

    def test_the_test_command_and_the_old_queues_label_and_workflow_are_found_and_written(self):
        self.project()
        cfg, said = self.run_set_up()
        self.assertEqual(cfg['test_cmd'], 'npm test')
        self.assertEqual(cfg['old_queue_label'], 'ready-to-land')
        self.assertEqual(cfg['old_queue_workflow'], 'merge-queue.yml')
        self.assertIn('ready-to-land', said)  # shown, so the owner can say no

    def test_what_cannot_be_found_is_asked_and_the_answer_is_written(self):
        cfg, _ = self.run_set_up(old_queue_label='land-me', old_queue_workflow='queue.yml', test_cmd='make check')
        self.assertEqual(
            (cfg['old_queue_label'], cfg['old_queue_workflow'], cfg['test_cmd']), ('land-me', 'queue.yml', 'make check')
        )

    def test_the_old_status_documents_are_asked_for_and_none_is_the_default(self):
        self.project()
        cfg, _ = self.run_set_up()
        self.assertEqual(cfg['status_docs'], [])
        cfg, _ = self.run_set_up(status_docs='docs/STATUS.md, docs/OLD.md')
        self.assertEqual(cfg['status_docs'], ['docs/STATUS.md', 'docs/OLD.md'])

    def test_a_new_project_is_not_asked_about_an_old_queue(self):
        cfg, _ = self.run_set_up(project='new')
        self.assertEqual(cfg.get('old_queue_label', ''), '')

    def test_no_message_tells_the_owner_to_edit_the_settings_file(self):
        import re

        scripts = Path(__file__).resolve().parent.parent / 'scripts'
        found = []
        for f in sorted(p for d in _paths.CODE_FOLDERS for p in (scripts / d).glob('*.py')):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if re.search(r"(Fix it|[Ss]et [a-z_]+|[Ee]dit)[^'\"]* in [^'\"]*config\.json", line):
                    found.append('%s:%d: %s' % (f.name, n, line.strip()[:100]))
        self.assertEqual(found, [])


class AD5PointerLinesOnlyWhereTheOwnerNamesThem(unittest.TestCase):
    def setUp(self):
        import test_plan_card

        self.t = test_plan_card.PlanOpen('test_a_new_project_gets_no_pointer_line')

    def open(self, **cfg):
        from helpers import sh  # noqa: F401
        from repo_helpers import write
        from sfk import plan

        self.t.project(project='existing', page_issue=7, **cfg)
        write(self.t.root, {'docs/plan/requirement.md': REQ_MIN})
        lines = []
        plan.open_change(self.t.root, self.t.cfg, self.t.gh, 'plan', out=lines.append)
        sh('git', '-C', str(self.t.root), 'fetch', '-q', 'origin')
        return lines

    def shown(self, name):
        from helpers import sh

        return sh('git', '-C', str(self.t.root), 'show', 'origin/task/1.p:' + name)

    def test_by_default_no_document_gets_a_pointer_line(self):
        from sfk import plan

        self.open()
        for name in ('README.md', 'docs/old.md'):
            self.assertFalse(self.shown(name).startswith(plan.POINTER), name)

    def test_only_the_documents_the_owner_names_get_one_and_the_owner_sees_the_list_first(self):
        from sfk import plan

        lines = self.open(status_docs=['docs/old.md'])
        self.assertTrue(self.shown('docs/old.md').startswith(plan.POINTER))
        self.assertFalse(self.shown('README.md').startswith(plan.POINTER))
        said = '\n'.join(lines)
        self.assertIn('docs/old.md', said)
        self.assertLess(said.index('docs/old.md'), said.index('opened') if 'opened' in said else len(said))

    def test_a_document_the_projects_own_check_protects_never_gets_one(self):
        from sfk import plan

        self.open(status_docs=['docs/*.md'], frozen_docs=['docs/old.md'])
        self.assertFalse(self.shown('docs/old.md').startswith(plan.POINTER))

    def test_the_merge_job_allows_a_pointer_only_in_a_named_document(self):
        from test_mergejob import FEATURE, README_TEXT, PlanAndLessonsPRs

        from repo_helpers import Project
        from sfk import plan
        from sfk.common import DEFAULTS

        old = '# Status\n\nAll green.\n'
        pointed = plan.POINTER + '.\n\n' + old

        def grade(status_docs):
            p = Project(
                {
                    'risk_policy': DEFAULTS['risk_policy'],
                    'owner_approval': 'every',
                    'owners': ['the-owner'],
                    'project': 'existing',
                    'status_docs': status_docs,
                },
                files=dict(FEATURE, **{'README.md': README_TEXT, 'docs/status.md': old}),
            )
            p.pr('1.p', dict(PlanAndLessonsPRs.PLAN, **{'docs/status.md': pointed}))
            return p.run()[0][0]

        self.assertIn('waiting for approvals', grade(['docs/status.md']))
        self.assertIn('outside the paths', grade([]))


class AD6TheKitsIdsAreCardNumbersAndTheProjectsAreNames(unittest.TestCase):
    PRD = (
        '# Master PRD\n\n## Requirements\n<!-- factory-requirements:begin -->\n'
        '- PRJ-12: a user can export a report\n<!-- factory-requirements:end -->\n\n'
        '## Our own list of risks\n1. R-9: the project numbers its risks like this\n- PRJ-99: not a requirement\n\n'
        '## Architecture\nOne command.\n\n## Outside services\nNone.\n\n## Later\nNone.\n\n'
        '## Open questions\nNone.\n'
    )

    def test_requirements_are_read_only_inside_the_factorys_marked_section(self):
        from sfk import plan

        plan.use_id_pattern(r'PRJ-\d+|R-\d+')
        self.addCleanup(plan.use_id_pattern, '')
        ids = [r for r, _, _ in plan.requirement_lines(self.PRD)]
        self.assertEqual(ids, ['PRJ-12'])  # the numbered list of risks and the stray PRJ-99 are not requirements

    def test_a_prd_with_no_marked_section_is_refused_in_words_with_the_fix(self):
        import shutil
        import tempfile

        from sfk import plan

        scratch = tempfile.mkdtemp()  # its own root: the answer must not depend on the folder the tests run from
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        unmarked = self.PRD.replace('<!-- factory-requirements:begin -->', '').replace(
            '<!-- factory-requirements:end -->', ''
        )
        (Path(scratch) / 'docs' / 'program').mkdir(parents=True)  # the project's own master document, with no marks
        (Path(scratch) / 'docs' / 'program' / 'PRD.md').write_text(unmarked)
        problems = plan.prd_problems(scratch, unmarked, None)
        self.assertEqual(len(problems), 1)
        self.assertIn('factory-requirements:begin', problems[0])

    def test_the_projects_id_pattern_changes_the_ids_of_the_plan_and_never_the_kits_task_ids(self):
        from repo_helpers import Project
        from sfk import mergejob, plan, tasks

        p = Project({'id_pattern': r'PRJ-\d+'})
        self.addCleanup(plan.use_id_pattern, '')
        mergejob.rules_config(p.root, 'refs/remotes/origin/main', p.cfg())
        manifest_ok = {'id': '3', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true'}
        self.assertEqual(tasks.manifest_problems(manifest_ok, None), [])  # the kit's id is the card number
        self.assertTrue(plan.REQ_LINE.match('- PRJ-12: x'))

    def test_the_page_shows_the_projects_own_id_and_the_card_number_as_the_detail(self):
        import test_page
        from test_page import CARD

        t = test_page.Page('test_cards_by_state_percent_done_and_a_blocker')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.gh.add_issue(
            12, CARD + '\nWave task: wave-1/PRJ-12\n', labels=('factory', 'stage/spec'), title='Export a report'
        )
        body = t.body()
        line = [x for x in body.splitlines() if 'Export a report' in x][0]
        self.assertTrue(
            line.startswith('- PRJ-12 #12 Export a report'), line
        )  # the project's id, the card number beside


class AD7OnlyWaveFilesAreWaveFiles(unittest.TestCase):
    AS_IS = json.dumps({'facts': ['a list of what the repository holds, not a wave'], 'documents': []})

    def test_the_plan_check_ignores_a_json_file_in_the_plan_folder_that_is_not_a_wave_file(self):
        from test_plan import plan_dir

        from sfk import plan

        root = plan_dir()
        (root / 'docs' / 'plan' / 'as-is.json').write_text(self.AS_IS)
        (root / 'docs' / 'plan' / 'notes.json').write_text('[]')
        self.assertEqual(plan.check(root), [])

    def test_a_file_named_as_a_wave_is_still_checked(self):
        from test_plan import plan_dir

        from sfk import plan

        root = plan_dir()
        (root / 'docs' / 'plan' / 'wave-2.json').write_text('[]')
        self.assertTrue([x for x in plan.check(root) if 'wave-2.json' in x])

    def test_the_queue_reads_no_card_from_a_file_that_is_not_a_wave_file(self):

        from sfk import queue

        self.assertTrue(queue.is_wave_file('docs/plan/wave-3.json'))
        self.assertFalse(queue.is_wave_file('docs/plan/as-is.json'))
        self.assertFalse(queue.is_wave_file('docs/plan/wave-3.json.bak'))
        self.assertFalse(queue.is_wave_file('docs/plan/waves.json'))


class AD8DoctorSeesTheOlderKitsSkillsEverywhere(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def old_skill(self, folder):
        from onboarding import install

        d = folder / 'factory-flow-build'
        d.mkdir(parents=True)
        body = '---\nname: factory-flow-build\ndescription: older\n---\n\n# Build, the old way\n'
        (d / 'SKILL.md').write_text('%s\n<!-- factory-kit 0.0.1 sha256:%s -->\n' % (body, install.digest(body)))

    def doctor(self, cfg):
        from onboarding import install

        lines = []
        install.doctor(self.root, cfg, lines.append)
        return lines

    def test_an_older_set_in_the_projects_own_skill_folder_is_seen_when_the_kit_installs_elsewhere(self):
        (self.root / 'CLAUDE.md').write_text('# Our rules\n')  # existing: the kit installs to the user folder
        self.old_skill(self.root / '.claude' / 'skills')
        lines = '\n'.join(self.doctor({'project': 'existing'}))
        self.assertIn('.claude/skills', lines)
        self.assertTrue([x for x in lines.splitlines() if 'older' in x and 'factory-flow-build' in x], lines)

    def test_an_older_set_in_the_user_folder_is_seen_when_the_kit_installs_in_the_project(self):
        self.old_skill(self.home / '.claude' / 'skills')
        lines = '\n'.join(self.doctor({'project': 'new'}))
        self.assertTrue([x for x in lines.splitlines() if 'older' in x and 'factory-flow-build' in x], lines)

    def test_a_clean_machine_has_nothing_to_say(self):
        self.assertFalse([x for x in self.doctor({'project': 'new'}) if 'older' in x])

    def test_the_closing_list_holds_no_empty_name(self):
        from onboarding import publish

        body = {'accounts': {'builder': 'b', 'reviewer': 'r', 'runner': 'n'}}
        tokens = {'builder': 'FACTORY_BUILDER_TOKEN', 'runner': '', 'reviewer': 'FACTORY_REVIEWER_TOKEN'}
        steps = publish.closing_steps(body, {}, {}, False, None, tokens)
        text = ' '.join(steps)
        self.assertNotIn(', ,', text)
        self.assertNotIn('(, ', text)
        self.assertNotIn(', )', text)
        self.assertIn('FACTORY_BUILDER_TOKEN', text)


class AD2EveryRefusalSaysWhatToDoNext(unittest.TestCase):
    setUp, written = NineQuestions.setUp, NineQuestions.written

    def refusal(self, **answers):
        from onboarding import wizard

        from fake import FakeGitHub
        from sfk.common import FactoryError

        try:
            wizard.run(
                self.root,
                out=lambda *_: None,
                answers=dict(NINE, checks_on='computer', mode='practice', project='new', **answers),
                env={},
                prove=lambda *a: [],
                gh=(FakeGitHub(), FakeGitHub()),
            )
        except FactoryError as e:
            return str(e)
        self.fail('not refused: %r' % answers)

    def test_each_refusal_names_what_to_give_or_do(self):
        cases = {
            'builder': '',
            'reviewer': 'acme-builder',
            'runner': '',
            'merger': '',
            'owners': '-',
            'parallel': 'many',
        }
        for key, value in cases.items():
            text = self.refusal(**{key: value}).lower()
            self.assertTrue(
                any(w in text for w in ('give', 'type', 'answer', 'use ', 'choose')),
                '%s: %s' % (key, text),
            )


class TheWordsSaySetUpFirst(unittest.TestCase):
    def test_the_readme_and_the_set_up_skill_say_set_up_first_then_install(self):
        root = Path(__file__).resolve().parent.parent
        self.assertIn('after set-up, never before', (root / 'README.md').read_text())
        self.assertIn('Set-up first, then install', (root / 'skills' / 'flow' / 'setup.md').read_text())


class AD2TheOwnerIsWhoeverSignsInToApprove(unittest.TestCase):
    setUp, written = NineQuestions.setUp, NineQuestions.written

    def go(self, **answers):
        from onboarding import wizard

        from fake import FakeGitHub

        lines = []
        code = wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, checks_on='computer', mode='practice', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return code, '\n'.join(lines)

    def test_a_name_that_is_an_account_the_ais_use_is_refused_with_the_sentence_and_a_name_to_give(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go(project='new', owners='acme-builder, acme-owner')
        text = str(e.exception)
        self.assertIn('acme-builder is an account the AIs use', text)
        self.assertIn('the name you approve under must be another', text)
        self.assertIn('"owner"', text)

    def test_a_name_that_is_not_an_account_is_accepted_with_approval_by_records(self):
        code, _ = self.go(project='new', owners='acme-owner')
        self.assertEqual(code, 0)
        cfg = self.written()
        self.assertEqual((cfg['owners'], cfg['approval_source']), (['acme-owner'], 'records'))
        self.assertEqual(config_problems(load_config(self.root), self.root), [])

    def test_no_name_is_made_up_for_the_owner_who_gives_none(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go(project='new', owners=None)  # the owner just presses Enter, and no login is known here
        self.assertIn('someone has to approve', str(e.exception))

    def test_a_settings_file_whose_owner_is_an_agent_account_gets_the_sentence_and_the_question_not_a_dead_end(self):
        import json as _json

        cfgfile = self.root / '.factory' / 'config.json'
        cfgfile.parent.mkdir(exist_ok=True)
        cfgfile.write_text(_json.dumps(trusted(self.root, {'repo': 'acme/widgets', 'owners': ['acme-builder']})))
        code, said = self.go(project='new', owners='acme-owner')
        self.assertEqual(code, 0, said)
        self.assertIn('acme-builder is an account the AIs use', said)
        self.assertEqual(self.written()['owners'], ['acme-owner'])

    def test_an_empty_list_of_owners_is_refused_and_says_what_to_do(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go(project='new', owners='-')
        text = str(e.exception)
        self.assertIn('approve', text)
        self.assertIn('give', text.lower())
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_refusal_of_a_name_says_what_to_give_in_words(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go(project='new', owners='someone with spaces')
        self.assertNotIn('logins only', str(e.exception))
        self.assertIn('signs in', str(e.exception))

    def test_a_second_run_with_the_same_answers_changes_nothing_and_is_not_refused(self):
        self.go(project='existing', owners='acme-owner')
        before = (self.root / '.factory' / 'config.json').read_text()
        code, said = self.go(project='existing', owners='acme-owner')
        self.assertEqual(code, 0, said)
        self.assertEqual((self.root / '.factory' / 'config.json').read_text(), before)

    def test_a_record_by_an_agent_account_is_refused_under_records_as_under_reviews(self):
        from sfk import approvals

        base = {'accounts': {'builder': 'acme-builder', 'reviewer': 'r'}, 'tokens': {}, 'owners': ['acme-builder']}
        for source in ('records', 'review'):
            self.assertIn('agent account', approvals.who_problem('acme-builder', dict(base, approval_source=source)))


class AD18ASettingsPullRequestAfterAMergedOne(unittest.TestCase):
    """Adopt after set-up: the first settings pull request is merged and its branch is still there."""

    def test_a_second_settings_pull_request_takes_a_new_branch_when_the_first_was_merged(self):
        from onboarding import publish

        from fake import FakeGitHub

        builder = FakeGitHub()
        builder.create_branch('main', 'x')
        first = publish.open_settings_pr(builder, 'main', [('.factory/config.json', '{}\n')], lambda *_: None)
        next(p for p in builder.prs if p['number'] == first)['state'] = 'closed'  # merged: the branch stays
        second = publish.open_settings_pr(builder, 'main', [('.factory/config.json', '{"a": 1}\n')], lambda *_: None)
        self.assertNotEqual(first, second)
        self.assertIn('factory/setup-2', builder.pushed)
        self.assertEqual(builder.pushed['factory/setup-2']['.factory/config.json'], '{"a": 1}\n')


if __name__ == '__main__':
    unittest.main()
