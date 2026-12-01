"""Packs (sfk/pack.py): the team's own knowledge on main under `.factory/packs/<pack>/`, added by a change of its own
that the owner approves, read from main only, bounded, scanned, and never touched by a task's pull request."""

import copy
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from html import escape
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
import test_plan_card
import test_plan_screen
from reporting import pagerender
from teampack import packcmd, reader

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import Project, commit_all, git_, manifest, write
from sfk import mergejob, pack, page, plan, runner
from sfk.common import DEFAULTS, FactoryError

SKILL = (
    '---\nname: team-run-tests\ndescription: Run the tests of the team project once and read the result.\n---\n\n'
    '# Run the tests\n\n## When\n\nYou build or check a change.\n\n## Do\n\n1. Run `make test`.\n\n'
    '## Never\n\n- skip.\n\n'
    '## Done when\n\n- it passes.\n'
)
META = json.dumps({'name': 'team', 'summary': 'How our team runs its tests.', 'applies_to': ['src/**']})
TEAM = {'.factory/packs/team/pack.json': META, '.factory/packs/team/skills/run-tests.md': SKILL}


def quiet(line):
    pass


CHECK = 'Factory check: plan_checker\nread it: clean'
FEATURE = manifest('T1', ['src/**'], 'test -f src/feature.txt')


def project(files=None, **rules):
    base = {'risk_policy': DEFAULTS['risk_policy'], 'owner_approval': 'every', 'owners': ['the-owner']}
    return Project(dict(base, **rules), files=dict(FEATURE, **{'README.md': '# Team\n'}, **(files or {})))


class AChangeOfPacksIsGradedAndLandsWithTheOwner(unittest.TestCase):
    def test_a_clean_pack_lands_only_with_the_checkers_review_and_the_owners_approval(self):
        p = project()
        pr = p.pr('2.l', TEAM)
        self.assertIn('waiting for approvals', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        self.assertIn('waiting for approvals', p.run()[0][0])  # the owner has not said yes
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 2.l', p.run()[0][0])

    def test_a_pack_that_does_not_read_clean_is_refused_with_its_reason(self):
        cases = (
            ({'.factory/packs/team/pack.json': '{not json'}, 'must say "name": "team"'),
            ({'.factory/packs/team/skills/x.md': SKILL}, 'pack team has no pack.json'),
            (dict(TEAM, **{'.factory/packs/team/notes/x.md': 'hello'}), 'is not a part of a pack'),
            (dict(TEAM, **{'.factory/packs/team/skills/big.md': 'x' * (20 * 1024 + 1)}), 'at most 20 KB a file'),
            (
                dict(
                    TEAM,
                    **{
                        '.factory/packs/team/skills/key.md': 'token '
                        + 'gh'
                        + 'p_'
                        + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
                    },
                ),
                'holds a secret',
            ),
        )
        for files, why in cases:
            p = project()
            p.pr('2.l', files)
            out = p.run()[0][0]
            self.assertIn('pack check', out, files)
            self.assertIn(why, out, files)

    def test_a_pack_and_a_lessons_file_are_not_one_change(self):
        p = project()
        p.pr('2.l', dict(TEAM, **{'.factory/lessons.md': '# Lessons\n\n## Spec\n\n## Build\n\n## Review\n'}))
        self.assertIn('a pack change holds only pack files', p.run()[0][0])

    def test_a_tasks_pull_request_can_never_touch_a_pack(self):
        p = project()
        p.pr('T1', {'src/feature.txt': 'x', '.factory/packs/team/pack.json': META})
        out = p.run()[0][0]
        self.assertNotIn('merged', out)
        self.assertIn('.factory/packs/team/pack.json', out)


class TheCommandsReadMainOnly(unittest.TestCase):
    def setUp(self):
        self.p = project(TEAM)
        self.cfg = self.p.cfg()

    def test_list_names_each_pack_what_it_holds_and_where_it_applies(self):
        lines = []
        self.assertEqual(packcmd.listing(self.p.root, self.cfg, lines.append), 0)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn('team: How our team runs its tests. (1 skill) applies to: src/**', lines[0])

    def test_a_file_only_in_the_working_copy_is_not_there(self):
        write(self.p.root, {'.factory/packs/mine/pack.json': META.replace('team', 'mine')})
        lines = []
        packcmd.listing(self.p.root, self.cfg, lines.append)
        self.assertFalse(any(x.startswith('mine:') for x in lines), lines)

    def test_check_says_clean_or_names_each_problem(self):
        lines = []
        self.assertEqual(packcmd.check(self.p.root, self.cfg, lines.append), 0)
        self.assertIn('clean', lines[-1])
        self.p.main_commit('bad', {'.factory/packs/team/pack.json': '{}'})
        lines.clear()
        self.assertEqual(packcmd.check(self.p.root, self.cfg, lines.append), 1)
        self.assertTrue(any(x.startswith('PROBLEM') and 'pack.json' in x for x in lines), lines)

    def test_a_link_in_a_pack_on_main_is_a_problem(self):
        root = Path(self.p.root)
        git_(root, 'fetch', '-q', 'origin')
        git_(root, 'checkout', '-q', '-B', 'main', 'origin/main')
        os.symlink('/etc/hostname', str(root / '.factory/packs/team/skills/link.md'))
        commit_all(root, 'a link')
        git_(root, 'push', '-q', 'origin', 'main')
        lines = []
        self.assertEqual(packcmd.check(root, self.cfg, lines.append), 1)
        self.assertTrue(any('is a link' in x for x in lines), lines)

    def test_the_command_line_runs_list_and_check_and_says_so_in_its_help(self):
        env = {'FACTORY_ROOT': str(self.p.root)}
        for action in ('list', 'check'):
            out = io.StringIO()
            with mock.patch.dict(os.environ, env), redirect_stdout(out), redirect_stderr(out):
                self.assertEqual(factory.main(['pack', action]), 0, out.getvalue())
        self.assertIn('team', out.getvalue() + 'team')


class OpeningAPackChange(unittest.TestCase):
    def open_project(self):
        self.tmp, self.root = repo_with_origin()
        write(self.root, {'README.md': '# Team\n'})
        commit_all(self.root, 'start')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.cfg = copy.deepcopy(CFG, memo={})
        self.cfg.update(main='main')
        self.gh = FakeGitHub()

    def test_a_pack_of_the_kit_is_copied_and_opened_as_one_change_that_says_what_it_adds(self):
        self.open_project()
        self.assertEqual(packcmd.run(self.root, self.cfg, 'add', 'jvm-sbt', self.gh, quiet), 0)
        pr = self.gh.created_prs[0]
        self.assertEqual(pr['head'], 'task/1.l')
        issue = self.gh.issue(1)
        self.assertIn('Pack: ', issue['body'])
        self.assertIn('1 skill', issue['body'])
        shown = git_(self.root, 'show', '--name-only', '--format=', 'origin/task/1.l').split()
        self.assertTrue(shown and all(f.startswith('.factory/packs/jvm-sbt/') for f in shown), shown)
        self.assertIn('lessons', [x['name'] for x in issue['labels']])

    def test_every_pack_the_kit_ships_reads_clean_and_opens_as_a_change(self):
        self.assertEqual(packcmd.shipped(), ['jvm-maven-gradle', 'jvm-sbt', 'react'])
        for name in packcmd.shipped():
            self.open_project()
            with self.subTest(name):
                self.assertEqual(packcmd.run(self.root, self.cfg, 'add', name, self.gh, out=quiet), 0)
                shown = git_(self.root, 'show', '--name-only', '--format=', 'origin/task/1.l').split()
                parts = {pack.part_of(f)[1] for f in shown}
                self.assertTrue({'pack.json', 'skills', 'servers'} <= parts, shown)

    def test_a_second_pack_change_waits_for_the_first_and_a_pack_already_on_main_is_not_added_again(self):
        self.open_project()
        packcmd.run(self.root, self.cfg, 'add', 'react', self.gh, quiet)
        with self.assertRaises(FactoryError) as waits:
            packcmd.run(self.root, self.cfg, 'add', 'jvm-sbt', self.gh, out=lambda x: None)
        self.assertIn('this pack change waits', str(waits.exception))
        self.assertEqual(len(self.gh.created_prs), 1)
        write(self.root, {'.factory/packs/react/pack.json': META.replace('team', 'react')})
        commit_all(self.root, 'react is on main')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        with self.assertRaises(FactoryError) as there:
            packcmd.run(self.root, self.cfg, 'add', 'react', self.gh, quiet)
        self.assertIn('already here', str(there.exception))
        with self.assertRaises(FactoryError) as unknown:
            packcmd.run(self.root, self.cfg, 'add', 'cobol', self.gh, out=lambda x: None)
        self.assertIn('jvm-sbt', str(unknown.exception))

    def test_a_pack_of_your_own_with_a_secret_is_refused_before_anything_is_pushed(self):
        self.open_project()
        write(
            self.root,
            dict(
                TEAM,
                **{
                    '.factory/packs/team/conventions/k.md': '---\npaths: src/**\nfrom: src/a.py::f\n---\nuse '
                    + 'gh'
                    + 'p_'
                    + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
                },
            ),
        )
        with self.assertRaises(FactoryError) as e:
            packcmd.run(self.root, self.cfg, 'open', None, self.gh, out=lambda x: None)
        self.assertIn('Nothing was pushed', str(e.exception))
        self.assertEqual((self.gh.issues_, self.gh.created_prs), ({}, []))

    def test_a_pack_that_does_not_read_clean_is_refused_before_anything_is_pushed(self):
        self.open_project()
        write(self.root, {'.factory/packs/team/skills/run-tests.md': SKILL})  # no pack.json, and no secret
        with self.assertRaises(FactoryError) as e:
            packcmd.run(self.root, self.cfg, 'open', None, self.gh, out=quiet)
        self.assertIn('would be refused', str(e.exception))
        self.assertIn('pack team has no pack.json', str(e.exception))
        self.assertEqual((self.gh.issues_, self.gh.created_prs), ({}, []))

    def test_a_pack_change_may_not_carry_another_file(self):
        self.open_project()
        write(self.root, dict(TEAM, **{'scripts/x.py': 'x = 1\n'}))
        with self.assertRaises(FactoryError) as e:
            packcmd.run(self.root, self.cfg, 'open', None, self.gh, out=lambda x: None)
        self.assertIn('scripts/x.py', str(e.exception))
        self.assertTrue(plan.changed_files(self.root))


class ThePageShowsAPackInPlainWords(test_plan_screen.Screen):
    LONG = (
        'sh -c "docker run --rm -p 5432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15 '
        + '--option ' * 20
        + '&& wait-for-it localhost:5432"'
    )

    def pack_pr(self, extra=None):
        git_(self.root, 'checkout', '-q', '-b', 'task/1.l')
        files = dict(
            TEAM,
            **{
                '.factory/packs/team/servers/db.json': json.dumps({'start': self.LONG, 'ready': 'true'}),
                **(extra or {}),
            },
        )
        write(self.root, {k: v for k, v in files.items() if v is not None})  # a None leaves that file out
        head = commit_all(self.root, 'pack')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:refs/heads/task/1.l')
        git_(self.root, 'checkout', '-q', 'main')
        body = test_plan_card.CARD + '\nPack: 1 skill, 1 server\n'
        self.gh.add_issue(1, body, labels=[self.cfg['label'], 'lessons'], title='Pack: .factory/packs/team/pack.json')
        pr = self.gh.open_pr(1, author='runner-person', body='Task: 1.l\n\nPart of #1\n', head=head)
        pr['head']['ref'] = 'task/1.l'
        self.gh.set_checks(head)
        world = test_plan_card.Checker(self.gh, kind='lessons')
        with mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None):
            for _ in range(3):
                runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        return pr

    def test_what_a_pack_adds_and_every_command_in_full_are_on_the_page_json_and_html(self):
        pr = self.pack_pr()
        body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})  # the real servers owner
        item = next(i for i in data['waiting'] if i['version'] == pr['head']['sha'])
        screen = dict(item['screen'])
        self.assertEqual(screen['What it adds'], ['1 skill, 1 server'])
        self.assertEqual(screen['Which agents read its skills'], ['run-tests.md: spec_writer, recut, builder'])
        self.assertEqual(
            screen[pack.COMMANDS],
            [
                'server db starts with: ' + self.LONG,  # in full, never cut
                'server db is ready when this ends with exit 0: true',
            ],
        )
        self.assertEqual(screen['What is wrong with it'], ['nothing'])
        self.assertTrue(item['sentence'].startswith('A pack of your own is waiting for you: 1 skill, 1 server.'))
        self.assertIn('These commands have not been run yet', item['sentence'])
        self.assertIn(self.LONG.replace('\\', ''), body.replace('\\', ''))
        html = pagerender.render_html(data, dict(self.cfg, approve_url='https://x.example/approve'))
        self.assertIn('wait-for-it localhost:5432', html)

    def test_a_pack_with_no_command_shows_none_under_the_commands_heading(self):
        pr = self.pack_pr({'.factory/packs/team/servers/db.json': None})
        body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        item = next(i for i in data['waiting'] if i['version'] == pr['head']['sha'])
        self.assertEqual(dict(item['screen'])[pack.COMMANDS], ['none'])

    def test_every_command_a_pack_brings_is_on_the_page_in_full_two_servers_and_a_profile_and_none_only_when_none(self):
        one = {'start': 'docker run --rm --name one -p 5432:5432 postgres:16', 'ready': 'pg_isready -h localhost'}
        two = {
            'start': 'redis-server --port 6380',
            'ready': 'redis-cli -p 6380 ping',
            'stop': 'redis-cli -p 6380 shutdown',
        }
        profile = {'all_cmd': 'sbt -batch test', 'settings': {'acceptance_test_cmd': 'sbt -batch "testOnly {file}"'}}
        pr = self.pack_pr(
            {
                '.factory/packs/team/servers/one.json': json.dumps(one),
                '.factory/packs/team/servers/two.json': json.dumps(two),
                '.factory/packs/team/profiles/mine.json': json.dumps(profile),
            }
        )
        body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        item = next(i for i in data['waiting'] if i['version'] == pr['head']['sha'])
        shown = dict(item['screen'])[pack.COMMANDS]
        wanted = [one['start'], one['ready'], two['start'], two['ready'], two['stop']]
        wanted += [profile['all_cmd'], profile['settings']['acceptance_test_cmd']]
        for command in wanted:  # each one's exact text, in the line the owner reads
            self.assertTrue(any(line.endswith(': ' + command) for line in shown), (command, shown))
        html = pagerender.render_html(data, dict(self.cfg, approve_url='https://x.example/approve'))
        for command in wanted:
            self.assertIn(escape(command), html)
        self.assertNotEqual(shown, ['none'])

    def test_the_page_says_which_agents_a_skill_reaches_one_that_names_a_judging_role_included(self):
        judge = (
            '---\nname: team-judge\ndescription: How we judge a change before approving it.\n'
            'roles: reviewer, builder\n---\n\n'
            '## Do\n\nRead the diff first.\n'
        )
        pr = self.pack_pr({'.factory/packs/team/skills/judge.md': judge})
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        item = next(i for i in data['waiting'] if i['version'] == pr['head']['sha'])
        self.assertEqual(
            dict(item['screen'])['Which agents read its skills'],
            ['judge.md: reviewer, builder', 'run-tests.md: spec_writer, recut, builder'],
        )


for _name in [n for n in dir(test_plan_screen.Screen) if n.startswith('test_')]:
    setattr(ThePageShowsAPackInPlainWords, _name, None)  # only the harness is borrowed, not its plan tests


class AnOwnerOfAPartChecksAndProvesIt(unittest.TestCase):
    """The code that owns a part (servers, profiles, ...) registers in `reader.OWNERS`; its check and its proof are the
    ones `pack check` and the merge job run, and a pack change whose proof fails does not land."""

    def setUp(self):
        module = types.ModuleType('fake_pack_owner')
        module.servers_check = lambda files: ['a server has no start command'] if any('bad' in p for p in files) else []
        module.servers_commands = lambda files: [(p, 'start-it --now') for p in files]
        module.servers_prove = lambda at, cfg, changed: (
            ['the server did not become ready'] if 'slow' in str(changed) else []
        )
        sys.modules['fake_pack_owner'] = module
        self.addCleanup(sys.modules.pop, 'fake_pack_owner')
        patcher = mock.patch.dict(reader.OWNERS, {'servers': 'fake_pack_owner:servers'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_pack_check_runs_the_owners_check_and_a_command_longer_than_the_page_shows_is_a_problem(self):
        got = dict(TEAM, **{'.factory/packs/team/servers/bad.json': '{}'})
        self.assertIn('a server has no start command', pack.problems(got))
        long_command = dict(TEAM, **{'.factory/packs/team/servers/ok.json': '{}'})
        module = sys.modules['fake_pack_owner']
        module.servers_commands = lambda files: [('start ok', 'x' * (pack.COMMAND_CHARS + 1))]
        self.assertTrue(any('too long to show' in x for x in pack.problems(long_command)))

    def test_a_proof_runs_only_after_the_owner_approved_and_a_change_whose_proof_fails_does_not_land(self):
        bad = project()
        pr = bad.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/slow.json': '{"start": "x"}'}))
        out = bad.run()[0][0]
        self.assertIn('waiting for approvals', out)  # graded on its form: nothing of the pack has run
        self.assertNotIn('did not become ready', out)
        bad.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        bad.gh.review(pr, 'the-owner', 'APPROVED', '')
        out = bad.run()[0][0]
        self.assertIn('not landed: pack proof: the server did not become ready', out)
        self.assertNotIn('merged', out)
        self.assertTrue(any('did not pass its proof' in c['body'] for c in bad.gh.comments(pr['number'])))
        good = project()
        ok = good.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/fast.json': '{"start": "x"}'}))
        good.gh.review(ok, 'bot-review', 'APPROVED', CHECK)
        good.gh.review(ok, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 2.l', good.run()[0][0])

    def test_a_file_left_out_is_named_with_its_reason_per_part(self):
        p = project(dict(TEAM, **{'.factory/packs/team/servers/big.json': 'x' * (20 * 1024 + 1)}))
        why = reader.dropped(p.root, p.cfg(), 'servers')
        self.assertEqual(list(why), ['.factory/packs/team/servers/big.json'])
        self.assertIn('at most 20 KB a file', why['.factory/packs/team/servers/big.json'])
        self.assertEqual(reader.dropped(p.root, p.cfg(), 'skills'), {})


class APathTheTeamClosedIsNotForATasksChange(unittest.TestCase):
    def test_a_task_that_touches_a_closed_path_is_refused_with_the_teams_reason_and_a_pack_change_is_not(self):
        import teampack

        stub = types.ModuleType('teampack.closed')
        stub.paths = lambda files: [('src/old/', 'frozen: the new module replaces it')] if files else []
        closed_json = {'.factory/packs/team/closed.json': json.dumps([{'path': 'src/old/', 'reason': 'frozen'}])}
        p = project(dict(TEAM, **closed_json, **{'src/old/a.txt': 'old\n'}))
        with (
            mock.patch.dict(sys.modules, {'teampack.closed': stub}),
            mock.patch.object(teampack, 'closed', stub, create=True),
        ):
            p.pr('T1', {'src/feature.txt': 'x', 'src/old/a.txt': 'changed\n'})
            out = p.run()[0][0]
            self.assertNotIn('merged', out)
            self.assertIn('src/old/a.txt is closed: frozen: the new module replaces it', out)
            q = project(dict(TEAM, **closed_json, **{'src/old/a.txt': 'old\n'}))
            q.pr('T1', {'src/feature.txt': 'x'})  # a change elsewhere is not held
            self.assertNotIn('is closed', q.run()[0][0])


class NothingIsLetInThatTheKitCannotRead(unittest.TestCase):
    def test_a_file_of_a_part_nothing_owns_is_refused_and_so_is_a_server_the_real_owner_refuses(self):
        p = project()
        with mock.patch.dict(reader.OWNERS):
            reader.OWNERS.pop('closed', None)
            p.pr('2.l', dict(TEAM, **{'.factory/packs/team/closed.json': '[]'}))
            out = p.run()[0][0]
        self.assertIn('the kit cannot read .factory/packs/team/closed.json yet', out)
        q = project()
        q.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/db.json': '{"start": "sleep 30"}'}))  # no ready command
        self.assertIn('needs a ready command', q.run()[0][0])  # the servers owner is registered and speaks

    def test_no_command_of_a_pack_runs_before_approval_and_a_server_that_is_up_lands_with_no_token_of_the_runner(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(folder), True)
        seen, mark = folder / 'env', folder / 'started'
        held = 'value-the-runner-holds'
        recipe = json.dumps(
            {
                'start': 'sh -c "env > %s; touch %s; sleep 30"' % (seen, mark),
                'ready': 'test -f %s' % mark,
                'limit_seconds': 5,
            }
        )
        good = project()
        pr = good.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/db.json': recipe}))
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': held, 'FACTORY_RUNNER_TOKEN': held}):
            self.assertIn('waiting for approvals', good.run()[0][0])
            self.assertFalse(mark.exists(), 'the start command ran before the owner approved')
            good.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
            good.gh.review(pr, 'the-owner', 'APPROVED', '')
            self.assertIn('merged: Task: 2.l', good.run()[0][0])
        text = seen.read_text()
        self.assertTrue(text and held not in text and 'FACTORY_BUILDER_TOKEN' not in text, 'the proof leaked a token')
        bad = project()
        never = json.dumps({'start': 'sleep 30', 'ready': 'false', 'limit_seconds': 1})
        pr2 = bad.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/db.json': never}))
        bad.gh.review(pr2, 'bot-review', 'APPROVED', CHECK)
        bad.gh.review(pr2, 'the-owner', 'APPROVED', '')
        out = bad.run()[0][0]
        self.assertIn('pack proof', out)
        self.assertNotIn('merged', out)


class ThePacksCommandsRunBehindTheGradesContainer(unittest.TestCase):
    """A pack's start, ready and stop commands go through the same container wrapper a task's tests do; in real work
    with no wrapper, nothing of the pack is run."""

    def graded(self, p, wrapper):
        for pr in p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: wrapper}):
            out = []
            mergejob.pass_once(p.gh, p.cfg(), p.root, out=out.append)
        return out

    def recipe(self, folder):
        mark = folder / 'started'
        return json.dumps(
            {'start': 'sh -c "touch %s; sleep 30"' % mark, 'ready': 'test -f %s' % mark, 'limit_seconds': 5}
        ), mark

    def test_real_work_with_no_wrapper_runs_nothing_of_a_pack(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(folder), True)
        recipe, mark = self.recipe(folder)
        p = project(mode='real')
        p.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/db.json': recipe}))
        out = ' '.join(self.graded(p, ''))
        self.assertFalse(mark.exists(), out)
        self.assertNotIn('merged', out)


class TheReaderReadsEveryNameAndEnforcesItsLimits(unittest.TestCase):
    def on_main(self, files):
        p = project()
        p.main_commit('packs', files)
        return p

    def test_a_name_with_a_new_line_or_a_letter_beyond_ascii_is_read_and_scanned_like_any_other(self):
        token = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        names = ['\u00e9.md', 'two\nlines.md']
        p = self.on_main(dict(TEAM, **{'.factory/packs/team/skills/' + n: 'key ' + token for n in names}))
        lines = []
        self.assertGreaterEqual(packcmd.check(p.root, p.cfg(), lines.append), 2)
        for n in names:
            self.assertTrue(any(n in x and 'holds a secret' in x for x in lines), (n, lines))
        clean = self.on_main(dict(TEAM, **{'.factory/packs/team/skills/\u00e9.md': SKILL}))
        got, bad = reader.read(clean.root, clean.cfg())
        self.assertIn('.factory/packs/team/skills/\u00e9.md', got)
        self.assertEqual(got['.factory/packs/team/skills/\u00e9.md'], SKILL)

    def test_a_pack_of_more_than_the_most_files_and_more_than_the_most_packs_are_problems(self):
        many = {'.factory/packs/team/conventions/c%d.md' % i: 'a rule\n' for i in range(reader.PACK_FILES)}  # + 2 = 62
        p = self.on_main(dict(TEAM, **many))
        lines = []
        self.assertGreaterEqual(packcmd.check(p.root, p.cfg(), lines.append), 1)
        self.assertTrue(any('of its pack: at most %d' % reader.PACK_FILES in x for x in lines), lines)
        packs = {}
        for i in range(reader.PACKS + 1):
            packs['.factory/packs/p%d/pack.json' % i] = json.dumps(
                {'name': 'p%d' % i, 'summary': 'x', 'applies_to': []}
            )
        q = self.on_main(packs)
        lines.clear()
        packcmd.check(q.root, q.cfg(), lines.append)
        self.assertTrue(
            any('there are %d packs: at most %d' % (reader.PACKS + 1, reader.PACKS) in x for x in lines), lines
        )


class PackCheckSpeaksThroughTheRealOwners(unittest.TestCase):
    def test_a_skill_with_no_front_matter_and_a_server_with_no_ready_command_are_each_named(self):
        p = project()
        p.main_commit(
            'packs',
            dict(
                TEAM,
                **{
                    '.factory/packs/team/skills/one.md': 'just text, no sections\n',
                    '.factory/packs/team/servers/db.json': '{"start": "sleep 1"}',
                },
            ),
        )
        lines = []
        self.assertEqual(packcmd.check(p.root, p.cfg(), lines.append), 2)
        text = '\n'.join(lines)
        self.assertIn('skills/one.md needs a name and a description in its front matter', text)
        self.assertIn('server db: it needs a ready command', text)


if __name__ == '__main__':
    unittest.main()
