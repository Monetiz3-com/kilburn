"""The first hour itself (docs/FIRST_HOUR.md): an owner in practice mode follows Part 1 step by step, with the answers
the guide gives and Enter everywhere else, through the real set-up, install, plan and approval commands against an
in-memory GitHub and a real git. The test fails at the step that breaks and says which step of the guide it is."""

import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import REAL_CLEAN

import test_plan
from onboarding import install, setup, wizard

from fake import FakeGitHub
from helpers import no_fetch, repo_with_origin
from repo_helpers import RepoGitHub, commit_all, git_, write
from sfk import agents, mergejob, page, plan, queue
from sfk import runner as runner_mod
from sfk.common import FactoryError, load_config

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / 'docs' / 'FIRST_HOUR.md').read_text()


def at_a_terminal(line, cwd, typed, env):
    """Run `line` as the owner does, in a pseudo-terminal, typing `typed` when asked: (exit code, output)."""
    import pty

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(str(cwd))
        os.execvpe('sh', ['sh', '-c', line], env)
    out = b''
    os.write(fd, (typed + '\n').encode())
    while True:
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    os.close(fd)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), out.decode(errors='replace')


class Step(AssertionError):
    pass


class TheFirstHour(unittest.TestCase):
    def say(self, step, ok, why):
        if not ok:
            raise Step('FIRST_HOUR step %s: %s' % (step, why))

    def test_the_guides_part_one_works_for_a_practice_owner_who_presses_enter(self):
        no_fetch(self)
        shared = os.environ['HOME']  # the process's own home: install writes the second tool's skills into a home
        env = mock.patch.dict(
            os.environ, {'HOME': tempfile.mkdtemp()}
        )  # of this test's own, and the key's folder is put back
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(lambda: self.assertEqual(list(Path(shared).glob('.*/skills/*')), []))
        os.environ.pop('CODEX_HOME', None)
        self.tmp, self.root = repo_with_origin()
        git_(
            self.root, 'rm', '-q', 'app.py'
        )  # the guide's practice repository holds a README and no code: a new project
        git_(self.root, 'commit', '-q', '-m', 'only a README')
        git_(self.root, 'push', '-q', 'origin', 'HEAD')
        runner, builder = FakeGitHub(login='olive'), FakeGitHub(login='bot-build')  # one login: yours, in practice
        builder.create_branch('main', 'x')

        # step 4: the four answers the guide names, Enter at every other question
        answers = {'repo': 'your-org/practice', 'project': 'new', 'builder': 'bot-build', 'reviewer': 'bot-review'}
        answers['chat_family'] = 'codex'  # the chat says which tool it is: the plan's check is run by the other one
        answers.update(
            owners='owner', mode='practice', doctor='n', write='y'
        )  # doctor runs on this computer's tools: step 5

        def set_up():
            lines = []
            with (
                mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN),
                mock.patch.object(wizard, 'signed_in_login', return_value='olive'),
            ):
                code = wizard.run(
                    self.root, out=lines.append, answers=answers, env={}, prove=lambda *a: [], gh=(runner, builder)
                )
            return code, '\n'.join(lines)

        def files_here():
            # the note for tomorrow is the kit's own, kept at one name under work/ (git-ignored once the PR is merged)
            return sorted(
                str(p.relative_to(self.root))
                for p in self.root.rglob('*')
                if '.git' not in p.parts and p.is_file() and 'handover' not in p.parts
            )

        before = files_here()
        real_pr = (
            builder.create_pr
        )  # the network is lost while the pull request is opened (the guide: step 9, if wrong)
        builder.create_pr = mock.Mock(side_effect=FactoryError('network lost'))
        code, said = set_up()
        self.say('4', code != 0 and files_here() == before, 'a set-up that stopped left files here: %s' % said[-300:])
        builder.create_pr = real_pr
        code, said = set_up()  # the same answers again
        self.say('4', code == 0, 'the same answers were refused the second time: %s' % said[-600:])
        self.say('4', builder.created_prs, 'set-up opened no settings pull request')
        self.say('4', files_here() == before, 'set-up left files in the working copy that its pull request brings')

        # step 5: the settings pull request is merged on GitHub, then the owner pulls
        branch = builder.created_prs[0]['head']
        merger = self.tmp / 'github-side'
        git_(self.tmp, 'clone', '-q', git_(self.root, 'remote', 'get-url', 'origin'), str(merger))
        for name, text in builder.pushed[branch].items():
            write(merger, {name: text})
        commit_all(merger, 'merge the settings pull request')
        git_(merger, 'push', '-q', 'origin', 'HEAD:main')
        pulled = subprocess.run(
            ['git', 'pull', '--ff-only', '-q', 'origin', 'main'], cwd=self.root, capture_output=True, text=True
        )
        self.say('5', pulled.returncode == 0, 'git pull was refused: %s' % pulled.stderr[-300:])
        cfg = load_config(self.root)
        self.say('5', cfg['accounts']['builder'] == 'bot-build', 'main holds a blank agent account')
        self.say('5', cfg['accounts']['merger'] == 'olive', 'your own login does not land the work in practice')

        # step 5 (cont.): the skills are installed after set-up, for both tools
        for tool in ('claude-code', 'codex'):
            install.install(self.root, cfg, tool, out=lambda x: None)

        # step 6: the plan the chat writes, checked and opened as one pull request with its card
        write(
            self.root,
            {
                'docs/plan/requirement.md': test_plan.REQUIREMENT,
                plan.PRD: test_plan.PRD.replace('## Later\nNone.', '## Later\n- R-2: after the first export works'),
                'docs/plan/wave-1.json': test_plan.wave([test_plan.task('A', paths=['src/'])], reqs=('R-1',)),
            },
        )
        cfg = load_config(self.root)
        runner = RepoGitHub(self.root, login='olive')  # GitHub as the loops see it: statuses, merges onto the origin
        runner.add_issue(cfg['page_issue'], 'old page', labels=('factory-page',), title='Page')
        runner.create_branch('main', 'x')
        runner.protected = False  # a new repository: nothing protects main until the owner runs protect --apply
        try:  # step 5: the branch protection, and the owners file by a pull request
            with mock.patch.object(runner, 'create_pr', return_value={'number': 3}):  # the owners file's pull request
                setup.protect(cfg, True, out=lambda *_: None, gh=runner, root=self.root)
        except Exception as e:  # noqa: BLE001
            raise Step('FIRST_HOUR step 5: protect refused: %s' % e) from e
        from sfk import answers as owner

        for n in owner.unanswered(cfg, self.root, plan.pending_text(self.root)):  # the owner's `names --yes`
            owner.record(cfg, self.root, owner.NAME_ITEM, owner.name_version(n))
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            problems = plan.check(self.root)
            self.say('6', problems == [], 'plan check refused: %s' % problems[:2])
            try:
                card, number = plan.open_change(self.root, cfg, runner, 'plan', out=lambda x: None)
            except Exception as e:  # noqa: BLE001
                raise Step('FIRST_HOUR step 6: plan open refused: %s' % e) from e
        self.say('6', runner.pr(number)['head']['ref'] == 'task/%d.p' % card, 'the plan is not on its own branch')

        # step 7: the loops. The runner starts the plan checker on the plan card; the checker reads and approves
        def launch(cfg_, role, text, cwd, log_dir):
            pr = runner.prs_for_branch('task/%d.p' % card)[-1]
            runner.review(pr, cfg_['accounts']['reviewer'], 'APPROVED', 'Factory check: plan_checker\nread it')
            return True, None

        head = runner.pr(number)['head']['sha']
        runner.set_checks(head)  # the gates have passed on the plan's head
        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner_mod, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner_mod, 'manifest_reader', lambda root, cfg: None),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': ''}),
        ):
            for _ in range(4):
                runner_mod.tick(runner, cfg, self.root, launch=launch, gate=lambda gh, c, r, f: False)
                print('PASS', mergejob.machine_once(runner, cfg, self.root, out=lambda *_: None))
            self.say(
                '7',
                runner.issue(card)['labels'][-1]['name'] == 'stage/human',
                'the plan never waited for you: %s' % [x['name'] for x in runner.issue(card)['labels']],
            )
            body, _ = page.compute(self.root, cfg, runner, {'failing': [], 'ok': True})

        # step 8: the page prints one line for the plan; the owner copies it as it is
        found = re.search(
            r'python3 \$KIT/scripts/factory.py (approve-local --item \S+ --version \S+ --value approve)', body
        )
        self.say('8', found, 'the page prints no line to copy for the plan:\n' + body[:1500])
        line = '%s %s/scripts/factory.py %s' % (sys.executable, ROOT, found.group(1).rstrip('\\`'))
        home = tempfile.mkdtemp()  # the key set-up made, outside the project
        os.environ['XDG_CONFIG_HOME'] = home
        from sfk import approvals

        approvals.make_key(self.root / cfg['approval_store'])
        item = re.search(r'--item (\S+)', line).group(1)
        returncode, said = at_a_terminal(
            line, self.root, item, dict(os.environ, FACTORY_ROOT=str(self.root), FACTORY_AGENT_RUN='')
        )
        done = types.SimpleNamespace(returncode=returncode, stdout=said, stderr='')
        self.say('8', done.returncode == 0, 'the copied line was refused: %s' % (done.stdout + done.stderr)[-500:])

        # step 8 (cont.): the machine loop lands the approved plan, and the queue opens the card of its task
        with (
            mock.patch.object(runner_mod, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': ''}),
        ):
            for _ in range(3):
                lines = mergejob.machine_once(runner, load_config(self.root), self.root, out=lambda *_: None)
                if runner.merges:
                    break
            self.say('8', runner.merges, 'the approved plan did not land: %s' % lines)
            git_(self.root, 'fetch', '-q', 'origin')
            git_(self.root, 'merge', '-q', '--ff-only', 'origin/main')
            made = queue.run(self.root, load_config(self.root), runner, out=lambda *_: None)
        cards = [i for i in runner.issues_.values() if 'Wave task: wave-1/A' in i['body']]
        self.say('8', len(cards) == 1, "the queue did not open the card of the plan's one task: %s" % made)


class TheGuideSaysWhatTheWalkDoes(unittest.TestCase):
    def test_part_two_lists_the_commands_in_the_order_the_walk_runs_them(self):
        part_two = GUIDE.split('### The same commands, by hand')[1]
        commands = re.findall(r'factory\.py ([a-z-]+(?: --tool [a-z-]+| --apply| check| open)?)', part_two)
        self.assertEqual(
            commands,
            [
                'setup',
                'protect',
                'protect --apply',
                'install --tool claude-code',
                'install --tool codex',
                'doctor',
                'plan check',
                'plan open',
                'queue',
            ],
        )

    def test_part_one_names_the_four_answers_and_the_line_the_owner_copies(self):
        part_one = GUIDE.split('## 1. ')[1].split('### The same commands, by hand')[0]
        for needle in ('the questions above', 'approve-local', 'practice', 'the repository'):
            self.assertIn(needle, part_one)


if __name__ == '__main__':
    unittest.main()


class TheGuideQuotesDoctorsNotesInOrder(unittest.TestCase):
    def test_every_note_doctor_prints_of_this_computer_is_quoted_whole_and_in_its_order(self):
        import ast

        source = (ROOT / 'scripts' / 'reporting' / 'placement.py').read_text()
        nodes = sorted(
            (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and isinstance(n.value, str)),
            key=lambda n: (n.lineno, n.col_offset),
        )  # in the order of the source, which is the order doctor prints the first three
        said = [n.value for n in nodes if n.value.endswith('.') and ' ' in n.value and '\n' not in n.value]
        page = ' '.join(GUIDE.split())
        self.assertGreaterEqual(len(said), 9)
        self.assertEqual([s for s in said if s not in page], [])
        first = [s for s in said if s.startswith(('Agents run', 'An agent here', 'Your approvals are signed'))]
        self.assertEqual(len(first), 3)
        places = [page.index(s) for s in first]
        self.assertEqual(places, sorted(places), 'the notes are listed in the order doctor prints them')
        self.assertNotRegex(page, r'\b(four|five|six) notes\b', 'the page gives no count of the notes')


class TheQuickStartQuotesSetUpWhole(unittest.TestCase):
    def test_what_set_up_says_at_the_where_question_and_after_a_look_is_quoted_as_the_code_says_it(self):
        from onboarding import choose

        page = ' '.join((ROOT / 'docs' / 'QUICKSTART.md').read_text().split())
        wizard_source = (ROOT / 'scripts' / 'onboarding' / 'wizard.py').read_text()
        retry = 'type exactly: %s, or press Enter to skip' % choose.CONFIRM
        look = 'a look only: fix what was said at the start, then run set-up again in this folder'
        for said in (choose.CONTAINER, retry, look):
            self.assertIn(said, page)
        self.assertIn("'type exactly: %s, or press Enter to skip'", wizard_source)
        self.assertIn(look, wizard_source)
