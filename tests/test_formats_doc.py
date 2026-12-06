"""docs/FORMATS.md is held to the code: the field, label, status, record and mark names it gives are the code's, and
every example is run through the code's own checker (or compared with what a real run makes)."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from onboarding import publish
from reporting import heartbeat, summary
from test_w14_adopt import project

from sfk import approvals, common, flow, page, plan, queue, tasks

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'FORMATS.md').read_text()
SRC = {p.stem: p.read_text() for d in _paths.CODE_FOLDERS for p in (ROOT / 'scripts' / d).glob('*.py')}
ALL_SRC = '\n'.join(SRC.values()) + (ROOT / 'cloud' / 'approve_handler.py').read_text()


def section(title):
    """The text under the heading whose title starts with `title`, to the next heading of the same or a higher level."""
    m = re.search(r'^(#{2,3}) %s.*?$' % re.escape(title), TEXT, re.M)
    body = TEXT[m.end() :]
    end = re.search(r'^#{2,%d} ' % len(m[1]), body, re.M)
    return body[: end.start()] if end else body


def table(text, after=''):
    """{first cell without backticks: [other cells]} of the first table after `after` in `text`."""
    text = text.split(after, 1)[1] if after else text
    rows = {}
    started = False
    for line in text.splitlines():
        if line.startswith('|'):
            started = True
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if set(cells[0]) <= set('-: ') or cells[0] in ('Field', 'Key', 'Label', 'Context', 'Mark', 'Thing'):
                continue
            rows[cells[0].strip('`')] = cells[1:]
        elif started:
            break
    return rows


def example(text, kind='json'):
    return re.search(r'```%s\n(.*?)```' % kind, text, re.S)[1]


class Manifest(unittest.TestCase):
    S = section('The task manifest')

    def test_the_fields_and_the_required_ones_are_the_codes(self):
        rows = table(self.S, '| Field')
        self.assertEqual(sorted(rows), sorted(tasks.FIELDS))
        self.assertEqual(sorted(k for k, v in rows.items() if v[1] == 'yes'), sorted(tasks.REQUIRED))

    def test_the_kinds_the_reserved_endings_and_the_risky_sections_are_the_codes(self):
        for kind in tasks.KINDS:
            self.assertIn('`%s`' % kind, self.S)
        for ending in tasks.RESERVED:
            self.assertIn('`%s`' % ending, self.S)
        for name in tasks.RISKY_SECTIONS:
            self.assertIn('**%s**' % name, self.S)

    def test_the_example_is_a_valid_manifest(self):
        m = json.loads(example(self.S))
        self.assertEqual(tasks.manifest_problems(m, Path('docs/tasks') / m['id']), [])

    def test_the_task_line_and_the_revert_line_are_read_as_the_page_says(self):
        self.assertEqual(tasks.TASK_LINE.findall('msg\n\nTask: 12\n'), ['12'])
        self.assertEqual(tasks.REVERT_LINE.findall('Reverts: 12\n'), ['12'])


class PlanFiles(unittest.TestCase):
    S = section('The plan files')
    WAVE = json.loads(example(S))

    def problems(self, wave):
        path, text = 'docs/plan/wave-1.json', json.dumps(wave)
        out = plan.wave_problems(path, text, wave, {'R-1'}, set(), 5)
        found = queue.validate({path: text}, {'risk_labels': common.DEFAULTS['risk_labels']}, 'docs/plan/')[1]
        return out + found

    def test_the_example_wave_file_passes_the_plan_check_and_the_queue(self):
        self.assertEqual(self.problems(self.WAVE), [])

    def test_every_key_the_page_calls_required_is_refused_when_it_is_left_out(self):
        tasks_rows = table(self.S, '| Key | Kind | Required | Meaning |\n|---|---|---|---|\n| `id`')
        wave_rows = table(self.S, '| Key')
        for key, cells in wave_rows.items():
            if cells[1] == 'yes':
                wave = {k: v for k, v in self.WAVE.items() if k != key}
                self.assertTrue(self.problems(wave), 'leaving out the wave key %s is not refused' % key)
        for key, cells in tasks_rows.items():
            if cells[1] == 'yes':
                one = {k: v for k, v in self.WAVE['tasks'][0].items() if k != key}
                self.assertTrue(self.problems(dict(self.WAVE, tasks=[one])), 'leaving out %s is not refused' % key)

    def test_every_key_the_page_names_is_one_the_code_reads(self):
        code = SRC['plan'] + SRC['queue'] + SRC['report_wave'] + SRC['codemap'] + SRC['goals'] + SRC['goalread']
        rows = table(self.S, '| Key')
        rows.update(table(self.S, '| Key | Kind | Required | Meaning |\n|---|---|---|---|\n| `id`'))
        for key in rows:
            self.assertTrue(re.search(r'[\'"]%s[\'"]' % key, code), key)

    def test_the_paths_of_the_plan_files_are_the_codes(self):
        self.assertIn('`%s`' % plan.REQUIREMENT, self.S)
        self.assertIn('`%s`' % plan.PRD, self.S)
        self.assertEqual(plan.MAX_ACCEPT, 7)
        self.assertIn('One to seven', self.S)


class Card(unittest.TestCase):
    S = section('The card')

    def test_the_labels_are_the_codes(self):
        label_table = self.S.split('| Label', 1)[1].split('**The body.**', 1)[0]
        for name, _, _ in publish.LABELS:
            self.assertIn(name, label_table)
        for label in common.DEFAULTS['risk_labels']:
            self.assertIn('`%s`' % label, label_table)
        self.assertIn('`%s`' % flow.PLAN_LABEL, label_table)
        self.assertIn('`lessons`', label_table)
        self.assertEqual(sorted(re.findall(r'`stage/(\w+)`', label_table)), sorted(common.STAGES))

    def test_the_required_sections_and_the_counters_are_the_codes(self):
        for name in flow.REQUIRED_SECTIONS:
            self.assertIn('`## %s`' % name, self.S)
        for counter in flow.COUNTERS:
            self.assertIn('`%s`' % counter, self.S)

    def test_every_state_key_the_page_names_is_one_the_runner_keeps(self):
        keep = self.S.split('The keys the runner keeps', 1)[1].split('**Who is believed.**', 1)[0]
        for key in re.findall(r'`([a-z_]+)`', keep):
            self.assertTrue(re.search(r'[\'"]%s[\'"]' % key, SRC['flow'] + SRC['runner'] + SRC['decisions']), key)

    def test_the_state_comment_example_is_read_as_the_runner_reads_it(self):
        body = re.search(r'```\n(Factory state.*?)```', self.S, re.S)[1]
        _, state = flow.read_state([{'id': 1, 'user': {'login': 'runner'}, 'body': body}], 'runner')
        self.assertEqual(state['spec_fails'], 1)
        self.assertEqual(state['parked'], 'spec')
        _, other = flow.read_state([{'id': 1, 'user': {'login': 'someone'}, 'body': body}], 'runner')
        self.assertEqual(other, {})  # a comment by anyone else is ignored

    def test_every_mark_the_page_lists_is_in_the_code(self):
        rows = table(self.S, '| Mark')
        for mark in rows:
            word = re.sub(r'<!-- | .*| -->.*', '', mark).split(' <')[0]
            text = word.split(':')[0] if ':' in word else word
            self.assertIn(text, ALL_SRC, mark)

    def test_each_mark_is_in_the_module_the_page_says_writes_it(self):
        writer = {
            'factory-state': 'runner',
            'factory-opened': 'openchange',
            'factory-choice': 'decisions',
            'factory-refused': 'decisions',
            'factory-machine-card': 'selfreport',
            'Opened by the machine': 'selfreport',
            'Part of #': 'build',
            'RECUT: right as written': 'build',
            'FACTORY TRUST': 'flow',
            'Factory count:': 'runner',
            'Unproven': 'mergejob',
            'factory-code-notes': 'mergejob',
            'factory-plan-notes': 'mergejob',
            'factory-heartbeat-': 'heartbeat',
            'factory-summary': 'summary',
            'factory-cutover': 'cutover',
            'factory-findings': 'adopt',
        }
        for mark, module in writer.items():
            self.assertIn(mark, SRC[module], '%s is not in %s.py' % (mark, module))
            self.assertIn(mark.split(' <')[0].strip('`'), TEXT, mark)

    def test_the_wave_task_line_is_the_queues(self):
        self.assertTrue(queue.MARK.search('Wave task: wave-1/greeting\n'))
        self.assertIn('Wave task: ', queue.card_body({'goal': 'g', 'acceptance': ['a'], 'paths': ['p'], 'key': 'k'}))


class CreatesAndTheMap(unittest.TestCase):
    """The formats page and the settings page say the same about when a path that names no file is refused, and the
    code does what they say (run here against real repositories, not read from a sentence)."""

    PHRASE = 'a README, a Dockerfile or shell scripts alone do not count'
    SETTINGS = (ROOT / 'docs' / 'SETTINGS.md').read_text()

    def repo(self, files):
        from helpers import repo_with_origin, sh

        tmp, root = repo_with_origin()
        for f in list(root.iterdir()):
            if f.name != '.git':
                sh('git', '-C', str(root), 'rm', '-rqf', f.name)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '--allow-empty', '-m', 'files')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(root), 'fetch', '-q', 'origin')
        return root

    def test_the_formats_page_has_one_creates_row(self):
        self.assertEqual(len(re.findall(r'^\| `creates` \|', TEXT, re.M)), 1)

    def test_both_pages_say_what_counts_as_code_and_the_code_agrees(self):
        from sfk import codemap

        self.assertIn(self.PHRASE, TEXT)
        self.assertIn(self.PHRASE, self.SETTINGS)
        for plain in ('README.md', 'Dockerfile', 'run.sh'):
            self.assertFalse(codemap.reads_code(plain), plain)
        self.assertTrue(codemap.reads_code('src/app.py'))

    def test_a_new_project_is_held_to_the_map_only_once_main_holds_source(self):
        from sfk import codemap

        cfg = dict(common.DEFAULTS, project='new')
        bare = self.repo({'README.md': 'x\n', 'Dockerfile': 'FROM x\n', 'run.sh': 'true\n'})
        self.assertFalse(codemap.on(cfg, bare))  # so a path that names no file is accepted
        coded = self.repo({'README.md': 'x\n', 'src/app.py': 'x = 1\n'})
        self.assertTrue(codemap.on(cfg, coded))  # so every file the first wave adds is listed under creates
        self.assertTrue(codemap.on(dict(cfg, project='existing'), bare))
        self.assertFalse(codemap.on(dict(cfg, map='off'), coded))
        self.assertTrue(codemap.on(dict(cfg, map='on'), bare))
        for word in ('adopted project', 'a new one', 'once `main` holds source code'):
            self.assertIn(word, re.search(r'^\| `creates` \|.*$', TEXT, re.M)[0])
        self.assertIn('until then a path that names no file is accepted', TEXT)
        self.assertIn('a path that names no file is accepted', self.SETTINGS)


class Notes(unittest.TestCase):
    S = section('The notes about the code')

    def test_the_example_line_is_in_the_form_the_code_reads(self):
        from sfk import notes

        line = re.search(r'```\n(- .*?)\n```', self.S, re.S)[1]
        m = notes.LINE.match(line)
        self.assertTrue(m, line)
        self.assertLessEqual(len(m[1]), 160)
        self.assertEqual(notes.files_of(m[3]), ['src/retry.py', 'src/queue.py'])
        self.assertTrue(notes.BODY.search('Notes: %s (files %s; commit %s)' % (m[1], m[3], m[4])))
        self.assertTrue(notes.BATCH.search('Notes batch: 3'))

    def test_the_limits_the_page_gives_are_the_codes(self):
        from sfk import notes

        self.assertEqual((notes.MOST, notes.PER_PREFIX, notes.PER_PR), (200, 20, 3))
        text = ' '.join(self.S.lower().split())
        for said in ('at most `160` characters', 'at most `20` notes', '`200` lines in all', '(at most `3`)'):
            self.assertIn(said, text)
        self.assertIn(common.NOTES_FILE, self.S)


class Statuses(unittest.TestCase):
    S = section('Statuses')

    def test_the_contexts_are_exactly_the_ones_the_code_makes(self):
        rows = table(self.S, '| Context')
        code = set(re.findall(r"'factory/([a-z]+)'", ALL_SRC)) - {'setup'}  # setup is a branch, not a context
        self.assertEqual(sorted(k.replace('factory/', '') for k in rows), sorted(code))

    def test_who_makes_the_gates_is_who_the_code_says(self):
        self.assertEqual(flow.RUNNER_CONTEXTS, ('factory/scan', 'factory/test'))
        self.assertEqual(flow.GRADER, 'factory/grader')
        self.assertEqual(flow.UNSTABLE, 'factory/unstable')
        self.assertEqual(flow.OBSERVE, 'factory/observe')
        self.assertIn('need=', self.S)
        self.assertTrue(flow.NEED_CODE.match('need=one,two '))


class Records(unittest.TestCase):
    S = section('Approval and decision records')
    REC = json.loads(example(S))

    def test_the_fields_are_the_codes(self):
        rows = table(self.S, '| Field')
        self.assertEqual(sorted(rows), sorted(approvals.FIELDS + approvals.OPTIONAL))

    def test_the_values_and_the_kinds_of_item_are_the_codes(self):
        for value in common.RECORD_VALUES:
            self.assertIn('`%s`' % value, self.S)
        for kind in approvals.ITEM_KINDS:
            self.assertRegex(self.S, r'`%s/' % kind)
        self.assertIn(str(approvals.MAX_BYTES), self.S)

    def test_the_ways_a_record_is_made_are_in_the_code(self):
        for via in re.findall(r'`(page|local|practice)`', table(self.S, '| Field')['via'][1]):
            self.assertIn("'%s'" % via, ALL_SRC)

    def test_the_example_is_a_well_formed_record_with_a_hash_name(self):
        self.assertEqual(approvals.problems(self.REC), [])
        self.assertRegex(approvals.name_of(self.REC), r'^[0-9a-f]{64}\.json$')
        self.assertEqual(
            approvals.signed_text(self.REC),
            json.dumps({k: self.REC[k] for k in approvals.SIGNED}, sort_keys=True, separators=(',', ':')),
        )
        self.assertEqual(sorted(approvals.SIGNED), ['at', 'item', 'value', 'version', 'who'])

    def test_a_record_the_page_would_refuse_is_refused_by_the_code(self):
        self.assertTrue(approvals.problems(dict(self.REC, value='maybe')))
        self.assertTrue(approvals.problems(dict(self.REC, extra='x')))
        self.assertTrue(approvals.problems(dict(self.REC, at='yesterday')))


class PageData(unittest.TestCase):
    S = section('The page: `page.json`')

    def setUp(self):
        p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': tempfile.mkdtemp(),
            }
        )
        p.gh.add_issue(11, '## Goal\nx\n\n## Acceptance\ny\n', labels=('factory', 'stage/spec'))
        _, self.data = page.compute(p.root, dict(p.cfg(), repo='acme/widgets'), p.gh)

    def test_the_top_level_keys_are_the_ones_the_page_writes(self):
        rows = table(self.S, '| Key')
        self.assertEqual(sorted(rows), sorted(self.data))

    def test_the_keys_of_a_card_row_are_the_ones_the_page_writes(self):
        text = self.S.split('A row of `cards` has', 1)[1].split('```json', 1)[0]
        listed = set(re.findall(r'`([a-z_]+)`', text.split('A card waiting on a decision', 1)[0]))
        self.assertEqual(listed - {'cards'}, set(self.data['cards'][0]) - {'n'} | {'n'})

    def test_the_example_holds_only_keys_the_page_writes(self):
        shown = json.loads(example(self.S))
        self.assertTrue(set(shown) <= set(self.data))
        self.assertTrue(set(shown['cards'][0]) <= set(self.data['cards'][0]))


class AsIs(unittest.TestCase):
    def test_the_keys_are_the_ones_adopt_writes(self):
        p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': tempfile.mkdtemp(),
            }
        )
        facts = adopt.as_is(p.root, dict(p.cfg(), repo='acme/widgets'), p.gh)
        rows = table(section('The as-is record'), '| Key')
        self.assertEqual(sorted(rows), sorted(facts))
        self.assertEqual(adopt.AS_IS, '.factory/as-is.json')
        self.assertIn('`%s`' % adopt.AS_IS, section('The as-is record'))


class Heartbeat(unittest.TestCase):
    S = section('The heartbeat')

    def test_the_marks_are_the_codes(self):
        names = {m.strip('`') for m in table(self.S, '| Mark')}
        want = {heartbeat.MARK % w for w in heartbeat.WHO} | {summary.MARK, adopt.FINDINGS}
        for mark in want:
            self.assertIn(re.sub(r'^<!-- | $', '', mark), names)
        self.assertIn('factory-cutover', names)
        self.assertIn(page.MARK, self.S)

    def test_the_example_is_read_as_the_heartbeat_reads_it(self):
        body = re.search(r'```\n(<!-- factory-heartbeat-runner.*?)```', self.S, re.S)[1]
        marker = heartbeat.MARK % 'runner'
        self.assertTrue(body.startswith(marker))
        state = json.loads(body[len(marker) :].split(' -->')[0])
        self.assertEqual(state, {'at': '2026-11-26T00:00:00Z'})
        self.assertGreater(heartbeat._time(state['at']).year, 2000)


class FunctionalSpecificationUnits(unittest.TestCase):
    """What the pages say a functional specification is split into, run through `factory plan ids` and `plan check` on a
    real repository (the same helpers the command's own tests use)."""

    def setUp(self):
        from test_w17_limits import project_with

        self.root = project_with({})
        self.spec = Path(self.root) / 'given' / 'pricing.md'
        self.spec.parent.mkdir()

    def run_plan(self, *args):
        from test_w17_limits import run

        return run(self.root, 'plan', *args)

    def test_a_table_is_a_unit_for_each_row_a_fence_belongs_to_its_sentence_and_a_lost_part_is_refused_until_said(
        self,
    ):
        text = (
            '# Pricing\n\n## Tiers\n\nThe price depends on the tier.\n\n- A gold customer pays less.\n'
            '\n| Tier | Discount |\n|---|---|\n| Gold | 5% |\n| Silver | 2% |\n'
            '\n```\nprice = base * (1 - discount)\n```\n'
        )
        self.spec.write_text(text)
        said = self.run_plan('ids', str(self.spec))[1]
        # the paragraph, the list item and the two rows of the table: four; the fence is part of the unit before it
        self.assertIn('plan ids: 4 requirement(s)', said)
        lost = '```\nx = 1\n```\n\n' + text  # a fenced block with nothing before it
        self.spec.write_text(lost)
        said = self.run_plan('ids', str(self.spec))[1]
        self.assertIn('plan check refuses this document until it is said', said)
        self.assertIn('not-requirements.json', said)
        code, checked = self.run_plan('check')
        self.assertNotEqual(code, 0)
        self.assertIn('not-requirements.json', ' '.join(checked.split()))
        page = ' '.join((ROOT / 'docs' / 'FORMATS.md').read_text().split())
        commands = ' '.join((ROOT / 'docs' / 'COMMANDS.md').read_text().split())
        for said_in_page in (
            'one list item, one paragraph, or one row of a table',
            'a fenced block belongs to the unit before it',
            '`<name>.not-requirements.json` beside it says, with a reason, that the part is not a requirement',
        ):
            self.assertIn(said_in_page, page)
        for said_in_commands in (
            'A table is one requirement with its rows kept, a fenced block belongs to the sentence before it',
            '`plan check` refuses the document until `<name>.not-requirements.json` beside it says why it is not a '
            'requirement',
        ):
            self.assertIn(said_in_commands, commands)


class ASpecIsHeldToItsPlanTasksPaths(unittest.TestCase):
    def test_the_refusal_the_kinds_and_the_design_lists_are_the_merge_jobs(self):
        import inspect

        from sfk import codemap, mergejob

        source = inspect.getsource(mergejob.beyond_plan)
        said = "the owner approved only the plan task's paths: change the plan to widen it"
        self.assertIn(said, source)
        self.assertIn(said, ' '.join(TEXT.split()))
        self.assertIn("rules['kind'] in ('spec', 'recut', 'behaviour', 'fix')", inspect.getsource(mergejob.in_scope))
        self.assertIn("for part in ('Changes', 'Adds')", inspect.getsource(mergejob.spec_code_problems))
        self.assertEqual(mergejob.wider(['src/a/x.py'], ['src/a/**'], 'x'), [])  # inside: fine
        self.assertEqual(len(mergejob.wider(['src/b/**'], ['src/a/**'], 'x')), 1)  # outside: one sentence
        self.assertEqual(mergejob.beyond_plan(None, '', {}, {'paths': ['a']}), [])  # a card with no plan task
        text = ' '.join(TEXT.split())
        self.assertIn("must name only files under the manifest's `paths` (**Follows** may name any file)", text)
        self.assertIn('import these', inspect.getsource(codemap.reach_problems))  # the plan check's note on reach
        self.assertIn("the plan check's note names those areas, beside the task's own claim", text)


class HandOver(unittest.TestCase):
    S = section('The hand-over of a conversation')

    def test_the_example_is_what_the_program_writes_and_the_places_are_the_codes(self):
        from management import handover

        found = {
            'commit': '0123456789abcdef0123456789abcdef01234567',
            'docs': [],
            'questions': [],
            'decisions': [],
            'approvals': [],
            'waiting': [],
        }
        made = handover.render('launch.1', 'planning', 'claude-code', '', found)
        shown = TEXT.split('The file on `main`, as the program writes it:', 1)[1].split('```\n', 2)[1]
        self.assertEqual(shown.strip(), made.strip())  # (its own headings end the section, so read it from the page)
        self.assertIn('`%s/<project>.<name>.<n>.md`' % handover.FOLDER, self.S)
        self.assertIn('`%s/<name>.local.md`' % handover.LOCAL, self.S)
        self.assertIn('`main commit:` line', self.S)
        self.assertTrue(handover.HEAD.search(made))  # the line `handover start` compares with where main is


if __name__ == '__main__':
    unittest.main()
