"""Every refusal a project's own checks may gate on, pinned: the exit code and the first line of what a command says,
through `factory.main` with real arguments on small projects. A table, one row for each way a command refuses (and a
control that passes beside it where one is useful), so a change to how the commands are wired cannot change a code or
a first line without this test saying which. Exit codes: 0 ok, 1 refused or problems found, 2 usage error."""

import contextlib
import io
import json
import os
import shutil
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from maintainers import demo

from helpers import repo_with_origin, sh
from sfk import leaks

GOOD = {'repo': 'o/n', 'accounts': {'builder': 'bld', 'reviewer': 'rev', 'reviewer2': 'rev2'}}
ANSWERS = {  # what set-up is told: every answer but a command that runs the tests
    'repo': 'acme/widgets',
    'chat_family': 'codex',
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'acme-builder',
    'reviewer': 'acme-reviewer',
    'reviewer2': '',
    'runner': 'acme-runner',
    'merger': 'acme-lander',
    'logins_in': 'config',
    'parallel': '3',
    'owners': 'acme-owner',
    'test_cmd': '-',
    'write': 'y',
    'doctor': 'n',
    'publish': 'n',
}
TOKEN = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
SETTINGS_OFF = r'refused: Something in your settings cannot be used \('
NO_SETTINGS = 'There are no settings in this folder yet'
CONFIG_PROBLEMS = r'refused: settings problems \(run doctor, it says what each one means'
OWNER = r"refused: This is the owner's command \(%s\), and it was started inside an agent's run"
USAGE = r'usage: factory\.py'

# how each small project is made: its files and its settings file (none when there is no 'config'); every project
# has a second commit after the one the template starts with
PROJECTS = {
    'plain': {},
    'badrepo': {'config': {'repo': 'bad'}},
    'badkind': {'config': {'repo': 'o/n', 'runner_interval_seconds': 'x'}},
    'nokey': {'config': {'nosuch_key': 1}},
    'badtask': {'files': {'docs/tasks/T1/task.json': '{}'}},
    'secret': {'files': {'secret.txt': 'token = %s\n' % TOKEN}},
    'changelog': {'files': {'CHANGELOG.md': 'x\n'}},
    'clean': {'files': {'src/a.py': 'x = 1\n'}},
    'goodsettings': {'config': GOOD},
    'brokenpack': {'config': GOOD, 'files': {'.factory/packs/team/pack.json': 'not json'}, 'push': True},
    'hiddendir': {'config': dict(GOOD, hidden_checks_dir='hid')},
    'rows': {'files': {'rows/a.md': 'name: one\nvalue: 1\n', 'rows/b.md': 'name: two\nvalue: 2\n'}},
    'answers_list': {'files': {'answers.json': '[]'}},
    'answers_no_test': {'files': {'answers.json': json.dumps(ANSWERS)}},
    'tablefile': {'files': {'table.md': 'not the table\n'}},
    'oldword': {'files': {'plan.docx': 'x', 'a.md': '- one\n', 'b.md': '- two\n'}},
}

# (label, project, argv, env, exit code, stream the first line is on, a pattern the first line matches)
ROWS = [
    # usage errors are 2 and say the usage
    ('an unknown command', 'plain', ['nosuchcommand'], {}, 2, 'err', USAGE),
    ('no command', 'plain', [], {}, 2, 'err', USAGE),
    ('scan with no path', 'plain', ['scan'], {}, 2, 'err', r'usage: factory\.py scan'),
    ('a bad option of plan check', 'plain', ['plan', 'check', '--nope'], {}, 2, 'err', r'usage: factory\.py \[-h\]'),
    ('records with no action', 'plain', ['records'], {}, 2, 'err', r'usage: factory\.py records'),
    ('change with no action', 'plain', ['change'], {}, 2, 'err', r'usage: factory\.py change'),
    (
        'oldplan take of a Word file',
        'oldword',
        ['oldplan', 'take', '{root}/plan.docx'],
        {},
        1,
        'err',
        r'refused: This is a Word',
    ),
    (
        'oldplan take of the same file twice',
        'oldword',
        ['oldplan', 'take', '{root}/a.md', '{root}/a.md'],
        {},
        1,
        'err',
        r'refused: Give me the plan files, each with a name of its own',
    ),
    (
        'comeback with a tool that is neither',
        'plain',
        ['comeback', '--tool', 'x'],
        {},
        1,
        'out',
        r'--tool takes claude',
    ),
    # no settings, or settings no command may act on
    ('status with no settings', 'plain', ['status'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('doctor with no settings', 'plain', ['doctor'], {}, 1, 'out', 'PROBLEM ' + NO_SETTINGS),
    ('plan check with no plan', 'plain', ['plan', 'check'], {}, 1, 'out', r'PROBLEM The plan has a problem: missing'),
    ('a repo that is not owner/name: status', 'badrepo', ['status'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: run', 'badrepo', ['run', '--once'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: protect', 'badrepo', ['protect'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: report', 'badrepo', ['report', '--wave', '1'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: cutover', 'badrepo', ['cutover'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: cutover back', 'badrepo', ['cutover', '--back'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: adopt', 'badrepo', ['adopt'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: learn', 'badrepo', ['learn'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: summary', 'badrepo', ['summary'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: plan open', 'badrepo', ['plan', 'open'], {}, 1, 'err', CONFIG_PROBLEMS),
    (
        'a repo that is not owner/name: plan open-lessons',
        'badrepo',
        ['plan', 'open-lessons'],
        {},
        1,
        'err',
        CONFIG_PROBLEMS,
    ),
    ('a repo that is not owner/name: roster', 'badrepo', ['roster'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: queue', 'badrepo', ['queue'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: page', 'badrepo', ['page'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: pace', 'badrepo', ['pace'], {}, 1, 'err', CONFIG_PROBLEMS),
    (
        'a repo that is not owner/name: page out',
        'badrepo',
        ['page', '--out', '{root}/x'],
        {},
        1,
        'err',
        CONFIG_PROBLEMS,
    ),
    ('a repo that is not owner/name: pack add', 'badrepo', ['pack', 'add', 'x'], {}, 1, 'err', CONFIG_PROBLEMS),
    ('a repo that is not owner/name: pack open', 'badrepo', ['pack', 'open', 'x'], {}, 1, 'err', CONFIG_PROBLEMS),
    (
        'a repo that is not owner/name: machine',
        'badrepo',
        ['machine', '--once'],
        {},
        1,
        'err',
        r'refused: the repository \(owner/name\) is not set',
    ),
    (
        'a repo that is not owner/name: health post',
        'badrepo',
        ['health', '--post'],
        {},
        1,
        'err',
        r'refused: health --post needs the repository',
    ),
    (
        'a repo that is not owner/name: doctor',
        'badrepo',
        ['doctor'],
        {},
        1,
        'out',
        r'PROBLEM Something in your settings cannot be used \(repo must be owner/name',
    ),
    (
        'a repo that is not owner/name: plan check still runs',
        'badrepo',
        ['plan', 'check'],
        {},
        1,
        'out',
        r'PROBLEM The plan has a problem: missing',
    ),
    (
        'a setting of the wrong kind: status',
        'badkind',
        ['status'],
        {},
        1,
        'err',
        SETTINGS_OFF + 'runner_interval_seconds',
    ),
    (
        'a setting of the wrong kind: plan check',
        'badkind',
        ['plan', 'check'],
        {},
        1,
        'err',
        SETTINGS_OFF + 'runner_interval_seconds',
    ),
    (
        'a setting of the wrong kind: inbox',
        'badkind',
        ['inbox', 'say this'],
        {},
        1,
        'err',
        SETTINGS_OFF + 'runner_interval_seconds',
    ),
    (
        'a setting of the wrong kind: protect',
        'badkind',
        ['protect'],
        {},
        1,
        'err',
        SETTINGS_OFF + 'runner_interval_seconds',
    ),
    (
        'a setting of the wrong kind: doctor says it',
        'badkind',
        ['doctor'],
        {},
        1,
        'out',
        r'PROBLEM Something in your settings cannot be used \(runner_interval_seconds',
    ),
    (
        'a setting the kit does not know: run',
        'nokey',
        ['run', '--once'],
        {},
        1,
        'err',
        SETTINGS_OFF + 'nosuch_key is not a setting',
    ),
    (
        'a setting the kit does not know: doctor says it',
        'nokey',
        ['doctor'],
        {},
        1,
        'out',
        r'PROBLEM Something in your settings cannot be used \(nosuch_key',
    ),
    # the owner's own commands refuse inside an agent's run
    ('resume inside an agent', 'plain', ['resume'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'resume'),
    ('takeover inside an agent', 'plain', ['takeover'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'takeover'),
    ('pace faster inside an agent', 'plain', ['pace', 'faster'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'pace'),
    ('pace slower inside an agent', 'plain', ['pace', 'slower'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'pace'),
    ('pace auto inside an agent', 'plain', ['pace', 'auto'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'pace'),
    ('pace 5 inside an agent', 'plain', ['pace', '5'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'pace'),
    ('pace shown inside an agent', 'badrepo', ['pace'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', CONFIG_PROBLEMS),
    (
        'choose inside an agent',
        'plain',
        ['choose', 'where', 'this-computer'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'choose',
    ),
    ('choose with no place', 'plain', ['choose', 'where'], {}, 2, 'err', r'usage: factory\.py choose'),
    (
        'choose with a place that is neither',
        'plain',
        ['choose', 'where', 'cloud'],
        {},
        2,
        'err',
        r'usage: factory\.py choose',
    ),
    (
        'choose on a project that is not real work',
        'plain',
        ['choose', 'where', 'this-computer'],
        {},
        1,
        'err',
        r'refused: This project is not marked as real work, so there is no place to choose',
    ),
    (
        'merge-job clear inside an agent',
        'plain',
        ['merge-job', '--clear'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'merge-job',
    ),
    (
        'approve-local inside an agent',
        'plain',
        ['approve-local', '--item', 'x', '--version', '1', '--value', 'y'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'approve-local',
    ),
    ('release-card inside an agent', 'plain', ['release-card', 'x', '1'], {'FACTORY_AGENT_RUN': '1'}, 2, 'err', USAGE),
    (
        'approve-local with nowhere to write',
        'plain',
        ['approve-local', '--item', 'x', '--version', '1', '--value', 'y'],
        {},
        1,
        'err',
        'refused: approval_store is not set',
    ),
    (
        'names inside an agent',
        'plain',
        ['names', '--yes', 'abc'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'names',
    ),
    (
        'handover start of a hand-over that is not there',
        'plain',
        ['handover', 'start', 'plain.x.1'],
        {},
        1,
        'err',
        'refused: There is no hand-over named plain.x.1',
    ),
    (
        'handover start of a name that is not a hand-over',
        'plain',
        ['handover', 'start', '../x'],
        {},
        1,
        'err',
        'refused: That is not the name of a hand-over',
    ),
    (
        'handover inside an agent',
        'plain',
        ['handover', 'start', 'x'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'handover',
    ),
    ('resume with no settings', 'plain', ['resume'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('resume with nothing halted', 'goodsettings', ['resume'], {}, 0, 'out', 'not halted'),
    ('pause with no settings', 'plain', ['pause'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('first with no settings', 'plain', ['first', '3'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('other with no settings', 'plain', ['other', '3'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('halt with no settings', 'plain', ['halt'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('halt inside an agent', 'plain', ['halt'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'halt'),
    (
        'precheck with nothing on the path',
        'plain',
        ['precheck'],
        {'PATH': '/nonexistent'},
        1,
        'out',
        'PROBLEM \\(missing\\): git is not installed',
    ),
    ('practice with no settings', 'plain', ['practice'], {}, 1, 'err', 'refused: ' + NO_SETTINGS),
    ('practice record outside a terminal', 'goodsettings', ['practice', '--record'], {}, 1, 'out', '--record asks you'),
    ('practice start', 'goodsettings', ['practice', '--start'], {}, 0, 'out', 'The walk starts now'),
    (
        'fresh with no state record',
        'plain',
        ['fresh', '--state', 'nowhere'],
        {},
        1,
        'out',
        'There is no take-over state record',
    ),
    ('drill on a project with no local state', 'plain', ['drill'], {}, 0, 'out', 'the team halt: not here'),
    # task lint
    (
        'task lint: a manifest with no id',
        'badtask',
        ['task-lint'],
        {},
        1,
        'out',
        r'PROBLEM .*task\.json: id is missing or empty',
    ),
    ('task lint: no manifests', 'plain', ['task-lint'], {}, 0, 'out', r'task-lint: 0 task\(s\), 0 problem\(s\)'),
    # scan and scan-diff
    ('scan: a secret', 'secret', ['scan', '{root}/secret.txt'], {}, 1, 'out', r'.*secret\.txt: secret:gh'),
    ('scan: nothing found', 'clean', ['scan', '{root}/src/a.py'], {}, 0, 'out', r'scan: 0 file\(s\) with hits'),
    (
        'scan: a path that is not there',
        'plain',
        ['scan', '{root}/nosuch'],
        {},
        1,
        'err',
        r'refused: .*nosuch does not exist: nothing was scanned',
    ),
    (
        'scan: settings the kit cannot use do not stop a scan the owner starts',
        'nokey',
        ['scan', '{root}/app.py'],
        {},
        0,
        'out',
        r'scan: 0 file\(s\) with hits',
    ),
    ('scan-diff: a secret in the change', 'secret', ['scan-diff', 'HEAD~1'], {}, 1, 'out', r'secret:gh'),
    ('scan-diff: nothing in the change', 'plain', ['scan-diff', 'HEAD'], {}, 0, 'out', r'scan-diff: empty, 0 hit\(s\)'),
    # fragments
    (
        'fragments: a shared file edited',
        'changelog',
        ['fragments', 'check', '--base', 'HEAD~1'],
        {},
        1,
        'out',
        r'PROBLEM CHANGELOG\.md is shared by every PR',
    ),
    (
        'fragments: nothing shared edited',
        'clean',
        ['fragments', 'check', '--base', 'HEAD~1'],
        {},
        0,
        'out',
        r'fragments: ok, no shared file edited',
    ),
    (
        'fragments: a table with no folder',
        'plain',
        ['fragments', 'table'],
        {},
        1,
        'err',
        'refused: fragments table needs a folder',
    ),
    # ceilings, publish-check, flow-table, deploy-check, prd-table, merge-job, health, map, install, setup
    (
        'ceilings: a file with no decision lines',
        'plain',
        ['ceilings', '--check'],
        {},
        1,
        'err',
        'refused: CONTRIBUTING.md has no block of decision lines',
    ),
    (
        'publish-check: a history of two commits',
        'plain',
        ['publish-check'],
        {},
        1,
        'out',
        r'FOUND The history holds 2 commits, not one',
    ),
    (
        'flow-table: no proof file',
        'plain',
        ['flow-table', '--check', '--no-run'],
        {},
        1,
        'err',
        r'refused: docs/flow-proof\.json cannot be read',
    ),
    (
        'deploy-check: a commit not on main',
        'plain',
        ['deploy-check', 'HEAD'],
        {},
        1,
        'err',
        r'refused: [0-9a-f]{12} is not on origin/main: deploy only from main',
    ),
    (
        'prd-table: a table file that is not there',
        'plain',
        ['prd-table', '--check', '{root}/nosuchtable.md'],
        {},
        1,
        'err',
        r'refused: .*nosuchtable\.md',
    ),
    ('merge-job without clear', 'plain', ['merge-job'], {}, 1, 'err', r'refused: the merge-job loop is gone'),
    ('merge-job clear when not halted', 'plain', ['merge-job', '--clear'], {}, 0, 'out', 'merge-job: was not halted'),
    ('health: not ok', 'plain', ['health'], {}, 1, 'out', r'\{'),
    ('setup inside an agent', 'plain', ['setup'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'setup'),
    ('model probe inside an agent', 'plain', ['model', 'probe'], {'FACTORY_AGENT_RUN': '1'}, 1, 'err', OWNER % 'model'),
    (
        'model set inside an agent',
        'plain',
        ['model', 'set', 'builder', 'quick'],
        {'FACTORY_AGENT_RUN': '1'},
        1,
        'err',
        OWNER % 'model',
    ),
    ('model alone inside an agent only shows', 'plain', ['model'], {'FACTORY_AGENT_RUN': '1'}, 0, 'out', r'^job '),
    ('model: words it does not know', 'plain', ['model', 'go'], {}, 2, 'out', r'factory model: no word shows each job'),
    ('map check: no map kept', 'plain', ['map', 'check'], {}, 1, 'out', r'No map is kept for commit [0-9a-f]{12}'),
    ('analysis status: no map built', 'plain', ['analysis', 'status'], {}, 1, 'out', r'No map is built for HEAD'),
    ('analysis: a word it does not know', 'plain', ['analysis', 'nonsense'], {}, 2, 'out', r'factory analysis: status'),
    (
        'install: an unknown tool',
        'plain',
        ['install', '--tool', 'nosuch'],
        {},
        1,
        'err',
        r"refused: unknown tool 'nosuch'",
    ),
    (
        'setup: answers that cannot be read',
        'plain',
        ['setup', '--answers', '/nonexistent'],
        {},
        1,
        'err',
        r'refused: setup: cannot read answers /nonexistent',
    ),
    ('init: says the repository first', 'plain', ['init'], {}, 0, 'out', r'settings are at'),
    ('records: an intact chain', 'plain', ['records', 'verify'], {}, 0, 'out', r'records: 0 entries, chain intact'),
    (
        'review-run: nothing to flag',
        'plain',
        ['review-run', 'r1'],
        {},
        0,
        'out',
        r'review-run r1: 0 record\(s\), 0 flag\(s\)',
    ),
    (
        'plan ids with no file',
        'plain',
        ['plan', 'ids'],
        {},
        1,
        'err',
        'refused: give the functional specification to read',
    ),
    (
        'hidden init with no folder set',
        'plain',
        ['hidden', 'init'],
        {},
        1,
        'err',
        'refused: hidden_checks_dir is not set',
    ),
    (
        'setup: answers that are not an object',
        'answers_list',
        ['setup', '--answers', '{root}/answers.json'],
        {},
        1,
        'err',
        'refused: setup: answers must be a JSON object',
    ),
    (
        'setup: answers that leave out the test command',
        'answers_no_test',
        ['setup', '--answers', '{root}/answers.json'],
        {},
        1,
        'out',
        'settings are at',
    ),
    (
        'pack check: a pack that is not valid',
        'brokenpack',
        ['pack', 'check'],
        {},
        1,
        'out',
        r'PROBLEM \.factory/packs/team/pack\.json must say "name"',
    ),
    (
        'pack check: no pack',
        'goodsettings',
        ['pack', 'check'],
        {},
        0,
        'out',
        r'pack check: 0 file\(s\) in 0 pack\(s\), clean',
    ),
    ('pack list: no pack', 'goodsettings', ['pack', 'list'], {}, 0, 'out', 'no pack is installed'),
    (
        'prd-table: a table that does not match',
        'tablefile',
        ['prd-table', '--check', '{root}/table.md'],
        {},
        1,
        'out',
        r'prd-table: .*table\.md does not match main',
    ),
    (
        'plan ids: a specification with no requirements',
        'plain',
        ['plan', 'ids', '{root}/app.py'],
        {},
        1,
        'err',
        r'refused: docs/program/PRD\.md has no requirements section',
    ),
    (
        'deploy-check: main is not protected',
        'plain',
        ['deploy-check', 'origin/main'],
        {},
        1,
        'err',
        'refused: main is not protected',
    ),
    (
        'hidden init with a folder',
        'hiddendir',
        ['hidden', 'init'],
        {},
        0,
        'out',
        r'hidden checks: hid is here and holds 0 check\(s\)',
    ),
    ('fragments table with rows', 'rows', ['fragments', 'table', '{root}/rows'], {}, 0, 'out', r'\| name \| value \|'),
    (
        'fragments render with nothing to render',
        'plain',
        ['fragments', 'render'],
        {},
        0,
        'out',
        'fragments: nothing to render',
    ),
    ('plan brief', 'plain', ['plan', 'brief'], {}, 0, 'out', 'PLANNER BRIEF'),
    (
        'choose where: a project not marked as real work',
        'plain',
        ['choose', 'where', 'container'],
        {},
        1,
        'err',
        r'refused: This project is not marked as real work',
    ),
    (
        'install: before set-up has been run',
        'plain',
        ['install', '--tool', 'codex'],
        {},
        1,
        'err',
        r'refused: Set-up has not been run in this folder',
    ),
    ('prd-table: the table of main', 'plain', ['prd-table'], {}, 0, 'out', r'\| Task \| Parent \| Kind'),
]


def make(name):
    spec = PROJECTS[name]
    tmp, root = repo_with_origin()
    for rel, text in (spec.get('files') or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    if 'config' in spec:
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text(json.dumps(spec['config']))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'the project', '--allow-empty')
    if spec.get('push'):
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    return root, tmp


def run(root, argv, env):
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.dict(os.environ, dict({'FACTORY_ROOT': str(root)}, **env)),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        try:
            code = factory.main([a.replace('{root}', str(root)) for a in argv])
        except SystemExit as e:
            code = e.code
    said = [
        x for x in out.getvalue().split('\n') if not x.startswith('info    kit:')
    ]  # doctor's line on which kit this is
    said = said[3:] if said[0].startswith('Doctor found ') else said  # doctor's three opening sentences
    return code, said[0], err.getvalue().split('\n')[0]


class EveryRefusalIsPinned(unittest.TestCase):
    def test_each_row_exits_as_pinned_and_says_what_is_pinned_first(self):
        for label, project, argv, env, code, stream, pattern in ROWS:
            with self.subTest(row=label):
                root, tmp = make(project)
                self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
                got, out, err = run(root, argv, env)
                first = out if stream == 'out' else err
                self.assertEqual(got, code, '%s: %s | %s' % (argv, out, err))
                self.assertRegex(first, '^' + pattern, '%s: %s | %s' % (argv, out, err))

    def test_the_commands_that_act_on_github_exit_zero_when_what_they_call_succeeds(self):
        """Each of these needs the repository and a token, so the leaf each calls is a stand-in that succeeds: what is
        pinned is that the command passes its arguments on and exits 0 with the settings usable and no refusal."""
        from commandline import dispatch

        d = dispatch
        calls = [
            (['protect'], [(d.setup, 'protect', None)]),
            (['run', '--once'], [(d.runner, 'loop', None)]),
            (['release-card', '3', '--choice', 'retry'], [(d.runner, 'release', 'released')]),
            (['status'], [(d.health, 'status', None), (d.slotlines, 'report', [])]),
            (['machine', '--once'], [(d.mergejob, 'machine_once', [])]),
            (['report', '--wave', '1'], [(d.report_wave, 'run', None)]),
            (
                ['approve-local', '--item', 'plan/3', '--version', 'v', '--value', 'approve'],
                [(d.approvals, 'write_local', 'f')],
            ),
            (['cutover'], [(d.cutover, 'run', None)]),
            (['cutover', '--back'], [(d.cutover, 'back', None)]),
            (['adopt'], [(d.adopt, 'run', None)]),
            (['learn'], [(d.learn, 'run', None)]),
            (['summary'], [(d.summary, 'run', None)]),
            (['plan', 'open'], [(d.plan, 'open_change', None)]),
            (['plan', 'open-lessons'], [(d.plan, 'open_change', None)]),
            (['change', 'impact'], [(d.plan, 'impact', None)]),
            (['queue'], [(d.queue, 'run', None)]),
            (['page'], [(d.page, 'post', None)]),
            (['page', '--out', '{root}/x'], [(d.pagerender, 'write_files', ['index.html'])]),
            (['hidden', 'sync', '--from', '{root}'], [(d.hidden, 'sync', None)]),
            (['deploy-check', 'HEAD'], [(d.mergejob, 'deploy_check', 'a' * 40)]),
            (['flow-table'], [(d.flowtable, 'flow_table', 'a table')]),
            (['flow-table', '--write'], [(d.flowtable, 'write', None)]),
            (['flow-table', '--check'], [(d.flowtable, 'check', [])]),
            (['pack', 'add', 'react'], [(d.packcmd, 'run', 0)]),
            (['plan', 'ids', '{root}/app.py'], [(d.planconvert, 'ids', None)]),
            (['install', '--tool', 'codex'], [(d.install, 'install', None)]),
            (['choose', 'where', 'container'], [(d.choose, 'run', 0)]),
        ]
        for argv, leaves in calls:
            with self.subTest(command=argv):
                root, tmp = make('goodsettings')
                self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
                with contextlib.ExitStack() as stack:
                    for module, name, value in leaves:
                        stack.enter_context(mock.patch.object(module, name, return_value=value))
                    got, out, err = run(root, argv, {})
                self.assertEqual(got, 0, '%s: %s | %s' % (argv, out, err))

    def test_a_table_file_that_holds_the_table_of_main_matches(self):
        root, tmp = make('plain')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(out):
            self.assertEqual(factory.main(['prd-table']), 0)
        (root / 'table.md').write_text(out.getvalue())
        got, first, _ = run(root, ['prd-table', '--check', '{root}/table.md'], {})
        self.assertEqual(got, 0)
        self.assertRegex(first, r'^prd-table: .*table\.md matches main')

    def test_health_that_is_not_ok_says_so_in_its_report(self):
        root, tmp = make('plain')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(out):
            code = factory.main(['health'])
        self.assertEqual((code, json.loads(out.getvalue())['ok']), (1, False))

    def test_a_scan_that_could_not_read_all_it_was_given_exits_two(self):
        root, tmp = make('clean')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)

        def partial(paths, root, progress=None, resume=False, tree=False, unread=None, owner=False):
            unread.append('unreadable.bin')
            return {}

        with mock.patch.object(leaks, 'scan_paths', partial):
            got, out, _ = run(root, ['scan', str(root / 'src' / 'a.py')], {})
        self.assertEqual(got, 2)
        self.assertRegex(out, r'^scan: 0 file\(s\) with hits in what could be read; 1 paths were not scanned')

    def test_the_demo_is_what_the_command_exits_with(self):
        root, tmp = make('plain')
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for code in (0, 1):
            with mock.patch.object(demo, 'run', return_value=code):
                self.assertEqual(run(root, ['demo'], {})[0], code)

    def test_every_command_the_parser_has_has_a_row_or_is_the_demo(self):
        from commandline.parser import build_parser

        sub = next(a for a in build_parser('x', '0')._actions if hasattr(a, 'choices') and a.choices)
        pinned = {row[2][0] for row in ROWS if row[2]}
        self.assertEqual(sorted(set(sub.choices) - pinned - {'demo'}), [])  # the demo has its own test above


if __name__ == '__main__':
    unittest.main()
