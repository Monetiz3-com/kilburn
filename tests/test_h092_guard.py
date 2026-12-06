"""0.9.2, track H: guard hardening for practice mode (KI-1, KI-7, KI-35, KI-36, KI-44). Written first, before any
product code: each fault has a test marked `expectedFailure` with its id (the gate stays green, and the test turns
into an "unexpected success" the day the fault is fixed: whoever fixes it removes the mark), and beside it a control
that passes today and must keep passing (the case that is fine, and the owner's declared test and build commands).
Every test goes through the real hook entry (`Area.ask`). The design is docs/program/BUILD-0.9.2-H.md.

What the owner chose for practice mode: these are refused when their name is in the setting `agent_code_guard` (a list
whose names are `inline`, `own-script`, `loader`, `container` and `outside-script`); every refusal says which name to
have removed, or that real mode has no such limit. In 0.9.2 the list defaults to `own-script` alone (what is refused
today); the other names are off until the real run shows normal cards unbroken, then the default is flipped. These tests
turn all five on, so they hold the rules that the flip will turn on."""

import os
import pwd
import tempfile
import types
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_the_work_area_and_the_guard_in_daily_use import Area

PACKAGE = '{"name": "app", "scripts": {"test": "jest", "build": "tsc -b"}}'
FILES = {
    'package.json': PACKAGE,
    'src/keep.py': 'x = 1\n',
    'jest.config.js': 'module.exports = {}\n',
    'tools/old.py': 'print(1)\n',
    'tests/run_all.py': 'print("tests")\n',
    'apps/web/keep': 'x\n',
}
CFG = {
    'test_cmd': 'npm test',
    'format_cmd': '',
    'gates': [{'name': 'w', 'paths': ['src/**', 'apps/**', 'tests/**'], 'cmd': 'npm run build'}],
}


GUARD = ['inline', 'own-script', 'loader', 'container', 'outside-script']


class Base(unittest.TestCase):
    """One project, with every kind turned on, and the files the task has written in its work area (made after the run
    began, so uncommitted)."""

    cfg = dict(CFG, agent_code_guard=GUARD)

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files=FILES, cfg=cls.cfg)
        w = cls.area.work
        for rel, text in {
            'src/mine.py': 'print(2)\n',
            'src/my.config.js': 'module.exports = {}\n',
            'src/x.awk': 'BEGIN { print 1 }\n',
            'src/x.sed': 's/a/b/\n',
            'src/x.ini': '[pytest]\n',
            'src/settings.xml': '<settings/>\n',
            'src/x.gradle': '// nothing\n',
        }.items():
            (w / rel).parent.mkdir(parents=True, exist_ok=True)
            (w / rel).write_text(text)

    def refused(self, *cmds, says=''):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn(says.lower(), why.lower(), cmd)

    def run_in(self, cmd, cwd):
        """(blocked, the sentence) for a call whose shell is already in `cwd` (the folder the hook is told)."""
        import json
        import subprocess
        import sys

        import test_the_work_area_and_the_guard_in_daily_use as base

        for f in self.area.run.iterdir():
            if f.is_file() and f.name not in ('hidden.txt', 'deps.json', 'verb-names.txt'):
                f.unlink()
        call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(cwd)}
        r = subprocess.run(
            [sys.executable, str(base.PRETOOL)],
            input=json.dumps(call),
            capture_output=True,
            text=True,
            env=dict(os.environ, **self.area.env),
            cwd=str(self.area.work),
        )
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return r.returncode == 2 or out.get('continue') is False, out.get('stopReason', '') + r.stderr

    def allowed(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertFalse(no, '%s was refused: %s' % (cmd, why))


def codeok_inline(cmd, line=None):
    import shlex

    from agentguard import codeok

    return codeok.inline(shlex.split(cmd), line or cmd)


class InlineCodeAnAgentWritesAndRuns(Base):
    """KI-1 (a): an inline program (`python3 -c`, `perl -e`, `node -e`, `ruby -e`, awk's system call, `script -c`, a
    program given on the input of an interpreter) can read a sign-in or write an approval, and the guard reads text,
    not what a program does. Refused unless `inline` is in `agent_code_guard`; the sentence says so."""

    INLINE = (
        'python3 -c "print(1)"',
        'perl -e "print 1"',
        'node -e "console.log(1)"',
        'ruby -e "puts 1"',
        'awk \'BEGIN { system("ls") }\'',
        'script -c "ls" /dev/null',
        'echo "print(1)" | python3',
        'php -r "echo 1;"',
        'deno eval "1"',
    )

    def test_an_inline_program_is_refused_and_the_sentence_names_the_setting_that_allows_it(self):
        self.refused(*self.INLINE, says='agent_code_guard')

    def test_the_sentence_says_which_name_to_add_and_that_real_mode_has_no_such_limit(self):
        no, why = self.area.ask('python3 -c "print(1)"')
        self.assertTrue(no)
        self.assertIn('inline', why)
        self.assertIn('removed', why)
        self.assertIn('real mode', why)
        self.assertNotIn('`', why)  # an owner's message holds no code in backticks (tests/unfit.py)

    def test_program_text_joined_to_its_option_is_still_a_program(self):
        for cmd in (
            'perl -e1', "perl -le'print 1'", 'ruby -e1', 'node -e1', 'node -p1', 'php -r1', 'lua -e1', 'python3 -c1',
            'python3 -cprint(1)', 'python3 -c=1', 'script -qc ls x', 'script -ec ls x', 'script -aqc ls x',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)

    def test_an_option_before_the_code_option_hides_nothing(self):
        for cmd in (
            'python3 -I -c 1', 'python3 -W ignore -c 1', 'python3 -Ic 1', 'node --stack-size 1 -e 1',
            'node --max-old-space-size 100 -e 1', 'php -d x=1 -r 1', 'perl -I lib -e 1', 'ruby -I lib -e 1',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)

    def test_the_arguments_of_a_script_or_module_are_not_code_options(self):
        for cmd in (
            'python3 -m pytest -c x.ini', 'python3 tool.py -c conf', 'node app.js -e prod', 'perl script.pl -e x',
            'php -d x=1 t.php', 'deno run main.ts', 'sqlite3 db .tables', 'perl -i.bak s.pl',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertFalse(codeok_inline(cmd), cmd)

    def test_the_everyday_commands_with_an_entry_word_and_their_own_options_are_not_code(self):
        for cmd in (
            'node server -e production', 'node app -e prod', 'node . -p 8080', 'node index -p 80', 'bun dev -p 3000',
            'bun test -e x', 'bun run build -e x', 'php artisan migrate -r x', 'php artisan queue:work -r',
            'julia script -e 1', 'groovy script -e x', 'R CMD check -e x', 'python3 -mpytest -c x',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertFalse(codeok_inline(cmd), cmd)

    def test_an_option_that_takes_a_value_hides_no_code_option_after_it(self):
        for cmd in (
            'python3 --check-hash-based-pycs never -c 1', 'php -c x.ini -r 1', 'node -r ./a.js -e 1',
            'julia -J s.so -e 1', 'vim notes -c q', 'gdb prog -ex run', 'bun -p 1',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)

    def test_node_long_options_with_a_value_ruby_values_php_code_options_and_deno_run_with_options(self):
        for cmd in (
            'node --unhandled-rejections strict -e 1', 'node --dns-result-order ipv4first -e 1',
            'node --test-reporter spec -e 1', 'node --watch-path src -e 1', 'ruby --disable gems -e 1',
            'ruby --encoding utf-8 -e 1', 'ruby --backtrace-limit 3 -e 1', 'php -B x', 'php -R x', 'php -E x',
            'php -F x',
            'deno run -A -', 'deno run --allow-all -',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)
        for cmd in ('node --inspect server.js -e prod', 'node --watch app.js -e x', 'deno run -A main.ts'):
            with self.subTest(cmd=cmd):  # an option and then a file: the file is the entry
                self.assertFalse(codeok_inline(cmd), cmd)

    def test_a_path_valued_node_option_hides_no_code_option_and_only_a_script_name_is_the_entry(self):
        for cmd in (
            'node --redirect-warnings ./w -e 1', 'node --icu-data-dir ./d -e 1', 'node --report-dir ./r -e 1',
            'node --some-new-path-option ./x -e 1', 'node --watch-path ./src -p 1', 'node --diagnostic-dir ./d -e 1',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)
        for cmd in ('node --watch app.mjs -p 1', 'node --trace-warnings index.cjs -p 80', 'node main.ts -e prod'):
            with self.subTest(cmd=cmd):
                self.assertFalse(codeok_inline(cmd), cmd)

    def test_a_database_shell_and_the_deno_forms_that_read_a_program(self):
        for cmd in ('sqlite3 db .shell\\ ls', 'sqlite3 db ".system ls"', 'deno run -', 'deno repl', 'deno eval 1'):
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)

    def test_sed_that_runs_a_command_and_sed_that_does_not(self):
        for cmd in ('sed 1e', 'sed s/a/b/e f', "sed -e '$e ls' f"):
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok_inline(cmd), cmd)
        for cmd in ('sed -n 1p f', 'sed s/a/b/g f', 'sed -e s/e/f/ f', 'sed /x/d f'):
            with self.subTest(cmd=cmd):
                self.assertFalse(codeok_inline(cmd), cmd)

    def test_a_program_on_the_input_of_an_interpreter(self):
        self.assertTrue(codeok_inline('python3 -', 'python3 -'))
        self.assertTrue(codeok_inline('python3', 'echo 1 | python3'))
        self.assertTrue(codeok_inline('node', 'node < prog.js'))
        self.assertFalse(codeok_inline('python3 tool.py', 'echo 1 | python3 tool.py'))
        self.assertFalse(codeok_inline('python3', 'python3'))

    def test_the_forms_that_look_like_code_but_are_not_stay_allowed(self):
        self.allowed('python3 -m pytest -c x.ini', 'python3 --version | cat', 'node --version', 'perl -v')

    def test_a_declared_command_is_never_refused_as_inline_but_a_prefix_lets_no_option_through(self):
        area = TheKindsAndTheDeclaredCommands.make('python3 -c "print(1)"')
        self.assertFalse(area.ask('python3 -c "print(1)"')[0])  # the exact text the owner declared
        area = TheKindsAndTheDeclaredCommands.make('node')
        no, why = area.ask('node -e 1')  # empty file: exact text only, so an option after the prefix is refused
        self.assertTrue(no)
        self.assertIn('inline', why)

    def test_taking_inline_out_of_the_list_allows_it(self):
        area = TheKindsAndTheDeclaredCommands.make('npm test', guard=['own-script'])
        self.assertFalse(area.ask('python3 -c "print(1)"')[0])

    def test_a_name_that_is_not_a_kind_is_a_problem_doctor_reports(self):
        from sfk import common

        problems = common.config_problems(dict(common.DEFAULTS, agent_code_guard=['own_script', 'inline']))
        self.assertTrue(any('own_script' in p and 'not a kind' in p for p in problems), problems)
        fine = common.config_problems(dict(common.DEFAULTS))
        self.assertFalse(any('not a kind' in p for p in fine), fine)

    def test_control_the_plain_forms_an_agent_uses_every_day_stay_allowed(self):
        self.allowed(
            "awk '{ print $1 }' /dev/null",  # an awk program with no call out
            "sed -n '1p' src/keep.py",
            'sh -c "ls"',  # a shell's text is read line by line by the guard
            'python3 -m json.tool < package.json',  # a module of the standard library, no inline code
            'python3 -m pytest src/keep.py',
            'git status',
            'npm test',
        )


class TheKindsAndTheDeclaredCommands(unittest.TestCase):
    """T-H1: the setting `agent_code_guard` and the commands the owner declared (never refused as code). A declared
    command is the same text, or the declared command with the file it runs among its words and no option after it: a
    prefix alone lets `node src/mine.js` through when `node` is declared."""

    @classmethod
    def make(cls, test_cmd, guard=GUARD, **more):
        area = Area(files=FILES, cfg=dict(CFG, test_cmd=test_cmd, gates=[], agent_code_guard=guard, **more))
        for rel in ('tests/run_all.py', 'src/mine.js'):
            (area.work / rel).parent.mkdir(parents=True, exist_ok=True)
            (area.work / rel).write_text('console.log(1)\n')
        return area

    def test_the_same_text_and_the_declared_command_with_words_after_it_run(self):
        area = self.make('python3 tests/run_all.py')
        for cmd in ('python3 tests/run_all.py', 'python3 tests/run_all.py extra words'):
            with self.subTest(cmd=cmd):
                self.assertFalse(area.ask(cmd)[0], cmd)

    def test_an_option_after_the_declared_command_is_not_the_declared_command(self):
        area = self.make('python3 tests/run_all.py')
        no, why = area.ask('python3 tests/run_all.py --anything')
        self.assertTrue(no)
        self.assertIn('own-script', why)

    def test_a_declared_interpreter_does_not_let_a_file_the_task_wrote_through(self):
        area = self.make('node')
        no, why = area.ask('node src/mine.js')
        self.assertTrue(no)
        self.assertIn('own-script', why)

    def test_a_gate_and_a_project_check_declare_commands_too(self):
        area = Area(
            files=FILES,
            cfg=dict(
                CFG,
                test_cmd='',
                gates=[{'name': 'w', 'paths': ['src/**', 'tests/**'], 'cmd': 'python3 tests/run_all.py'}],
                project_checks=['node src/mine.js'],
                agent_code_guard=GUARD,
            ),
        )
        for rel in ('tests/run_all.py', 'src/mine.js'):
            (area.work / rel).parent.mkdir(parents=True, exist_ok=True)
            (area.work / rel).write_text('console.log(1)\n')
        self.assertFalse(area.ask('python3 tests/run_all.py')[0])
        self.assertFalse(area.ask('node src/mine.js')[0])

    def test_the_sentence_names_the_kind_real_mode_and_holds_no_code(self):
        no, why = self.make('npm test').ask('node src/mine.js')
        self.assertTrue(no)
        for word in ('own-script', 'agent_code_guard', 'removed', 'real mode'):
            self.assertIn(word, why)
        self.assertNotIn('`', why)

    def test_the_list_decides_and_the_default_is_own_script_alone(self):
        from sfk import common

        self.assertEqual(common.DEFAULTS['agent_code_guard'], ['own-script'])
        off = self.make('npm test', guard=['inline'])  # a list without the name: the refusal is off
        self.assertFalse(off.ask('node src/mine.js')[0])

    def test_a_launch_that_did_not_say_keeps_what_was_always_refused(self):
        from sfk import hook

        self.assertEqual(hook.context({})['code_guard'], ['own-script'])  # nothing said: the old refusal stands
        self.assertEqual(hook.context({'FACTORY_CODE_GUARD': ''})['code_guard'], [])  # said empty: nothing refused
        self.assertEqual(hook.context({'FACTORY_CODE_GUARD': 'inline\nloader'})['code_guard'], ['inline', 'loader'])

    def test_taking_a_kind_out_of_the_list_is_a_change_that_lowers_a_guard(self):
        from projectasks import guardkeys

        self.assertTrue(guardkeys.is_guard('agent_code_guard'))
        self.assertEqual(guardkeys.weakens('agent_code_guard', ['own-script', 'inline'], ['own-script']), 'lowers')
        self.assertEqual(guardkeys.weakens('agent_code_guard', ['own-script'], ['own-script', 'inline']), '')

    def test_a_joining_sign_inside_quotes_does_not_split_a_declared_command(self):
        from agentguard import codeok

        cfg = dict(CFG, test_cmd='python3 -c "import a; a.run()" && echo "x | y"', gates=[])
        self.assertEqual(codeok.declared_commands(cfg), ['echo x | y', 'python3 -c import a; a.run()'])
        area = self.make('python3 -c "import a; a.run()"')
        self.assertFalse(area.ask('python3 -c "import a; a.run()"')[0])

    def test_the_declared_commands_are_split_at_the_joins(self):
        from agentguard import codeok

        cfg = dict(CFG, test_cmd='npm test && npm run lint', format_cmd='ruff format .; ruff check .', gates=[])
        self.assertEqual(
            codeok.declared_commands(cfg),
            ['npm run lint', 'npm test', 'ruff check .', 'ruff format .'],
        )


class TheDefaultsOf092(unittest.TestCase):
    """In 0.9.2 the new kinds are off by default (functionality first: nothing that is not critical may break a normal
    card before the real run); only `own-script` is on, as it is today. These controls hold the default; the commit
    that flips it changes them."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files=FILES, cfg=CFG)
        (cls.area.work / 'src').mkdir(exist_ok=True)
        (cls.area.work / 'src' / 'x.awk').write_text('BEGIN { print 1 }\n')

    def test_control_the_new_kinds_are_off_by_default(self):
        for cmd in (
            'python3 -c "print(1)"',
            'docker run --rm alpine ls',
            'awk -f src/x.awk /dev/null',
            'jest --config src/x.awk',
        ):
            with self.subTest(cmd=cmd):
                self.assertFalse(self.area.ask(cmd)[0], cmd)

    def test_the_git_link_rule_is_on_by_default(self):
        self.assertTrue(self.area.ask('echo "gitdir: /x" > src/.git')[0])

    def test_the_home_folder_rule_is_on_by_default(self):
        self.assertTrue(self.area.ask('cd %s && ls' % TheHomeFolderByItsResolvedPath.home)[0])


class AScriptTheTaskWroteRunThroughAnInterpreter(Base):
    """KI-1 (b): a script the task itself wrote, run by an interpreter, outside the project's declared test and build
    commands. Today it is refused (the guard's rule of the work written or changed in the task), but the sentence does
    not say how to allow it, and nothing lifts the refusal."""

    def test_the_refusal_names_the_setting(self):
        self.refused('python3 src/mine.py', 'node src/my.config.js', 'bash src/mine.py', says='agent_code_guard')

    def test_control_it_is_refused_today(self):
        self.refused('python3 src/mine.py', 'python3 -m src.mine', './src/mine.py', says='wrote')

    def test_control_a_script_that_was_there_at_the_start_runs(self):
        self.allowed('python3 tools/old.py', 'node jest.config.js')

    def test_taking_own_script_out_of_the_list_lifts_it(self):
        allowed = Area(files=FILES, cfg=dict(CFG, agent_code_guard=['inline', 'loader', 'container', 'outside-script']))
        (allowed.work / 'src').mkdir(exist_ok=True)
        (allowed.work / 'src' / 'mine.py').write_text('print(2)\n')
        self.assertFalse(allowed.ask('python3 src/mine.py')[0])


class TheProjectsDeclaredCommandsKeepWorking(unittest.TestCase):
    """The owner's declared test and build commands are never refused by these rules, even when they run a script the
    task wrote (the tests an agent writes are run by the project's own test command, by design)."""

    @classmethod
    def setUpClass(cls):
        cfg = dict(CFG, test_cmd='python3 tests/run_all.py', gates=[], agent_code_guard=GUARD)
        cls.area = Area(files=FILES, cfg=cfg)
        (cls.area.work / 'tests' / 'run_all.py').write_text('print("changed by the task")\n')

    def test_the_declared_test_command_runs_a_script_the_task_changed(self):
        self.assertFalse(self.area.ask('python3 tests/run_all.py')[0])

    def test_control_the_package_scripts_and_the_test_runners_run(self):
        self.assertFalse(self.area.ask('npm test')[0])
        self.assertFalse(self.area.ask('python3 -m pytest tests')[0])
        self.assertFalse(self.area.ask('pytest tests')[0])


class ContainerRuns(Base):
    """KI-1 (d): a container run starts a program the guard cannot read (`docker run`, `exec`, `build`, `compose up`
    and `run`, the same for podman and nerdctl). Refused unless `container` is in `agent_code_guard`. Reading verbs
    (`ps`, `images`, `logs`, `version`, `inspect`) stay allowed."""

    RUNS = (
        'docker run --rm alpine ls',
        'podman run alpine ls',
        'docker exec web ls',
        'docker build .',
        'docker compose run app ls',
        'docker compose build',
        'nerdctl run alpine ls',
    )

    def test_a_container_run_is_refused_and_the_sentence_names_the_setting(self):
        self.refused(*self.RUNS, says='agent_code_guard')

    def test_control_the_reading_verbs_stay_allowed(self):
        self.allowed('docker ps', 'docker images', 'docker logs web', 'docker version', 'docker inspect web')

    def test_the_other_spellings_of_a_container_run_are_refused(self):
        self.refused(
            'docker -H unix:///x.sock run alpine ls', 'docker --context c exec web ls', 'docker container run a',
            'docker image build .', 'docker buildx build .', 'docker compose -f a.yml up', 'docker-compose run app ls',
            'apptainer exec x.sif ls', 'singularity run x.sif', 'limactl shell d', 'lima ls', 'colima ssh',
            'devcontainer up', 'act', 'sudo docker run alpine ls', 'env X=1 docker run alpine ls',
        )  # fmt: skip

    def test_a_value_option_of_nerdctl_or_podman_hides_no_run_verb(self):
        self.refused(
            'nerdctl -n ns run alpine', 'nerdctl --namespace ns run a', 'nerdctl --address /x.sock run a',
            'podman --url u run a', 'podman --connection c run a', 'podman --root /r --runroot /rr run a',
            'podman --someday-option v run a',
        )  # fmt: skip

    def test_the_verbs_of_the_newer_spellings_are_refused(self):
        self.refused(
            'docker compose watch', 'docker buildx bake', 'docker builder build', 'docker debug web',
            'docker model run m', 'docker sandbox run x', 'docker stack deploy s', 'docker service create i',
            'podman kube play x.yml', 'podman pod create', 'podman machine ssh', 'podman machine start',
            'podman-remote run a', 'docker restart web', 'docker compose restart',
        )  # fmt: skip

    def test_the_other_runners_named_in_the_setting_are_refused_and_their_reads_are_not(self):
        self.refused(
            'kubectl exec p -- ls', 'kubectl run x --image=y', 'kubectl -n ns debug p', 'buildah run c ls',
            'ctr run x', 'crictl exec x ls', 'chroot /r ls', 'unshare -r sh', 'nsenter -t 1 sh', 'vagrant ssh',
            'multipass exec v ls', 'bwrap ls',
        )  # fmt: skip
        self.allowed(
            'kubectl get pods', 'kubectl logs p', 'minikube status', 'vagrant status',
            'chroot --help', 'docker volume create v', 'docker network create n', 'docker logs build',
        )  # fmt: skip

    def test_more_reading_verbs_stay_allowed(self):
        self.allowed(
            'docker compose ps', 'docker compose logs', 'docker compose config', 'docker info', 'docker container ls',
            'docker image ls', 'docker stats --no-stream', 'docker pull alpine', 'act -l', 'lima --version',
            'limactl list', 'colima status',
        )  # fmt: skip

    def test_a_read_or_management_verb_followed_by_a_name_that_looks_like_a_run_verb_is_allowed(self):
        self.allowed(
            'docker compose logs watch', 'docker compose ps exec', 'docker image ls run',
            'docker volume inspect build', 'docker rm build', 'docker stop deploy', 'docker rmi run',
            'docker tag run build', 'docker -H unix:///x ps run', 'docker secret create s x',
            'docker config create c x', 'docker compose down', 'docker system prune', 'docker image rm run',
        )  # fmt: skip

    def test_a_run_verb_behind_a_wrapper_word_is_refused(self):
        self.refused(
            'timeout 5 chroot . ls', 'nice chroot . ls', 'flock x chroot . ls', 'taskset 1 chroot . ls',
            'stdbuf -o0 chroot . ls', 'time chroot . ls', 'command chroot . ls', 'exec chroot . ls',
            'busybox chroot . ls', 'env -S "chroot . ls"', 'setarch x86_64 chroot . ls', 'chrt 1 chroot . ls',
            'strace chroot . ls', 'timeout 5 docker run x', 'prlimit --nofile=5 chroot . ls',
        )  # fmt: skip
        self.allowed('timeout 5 docker ps', 'time ls', 'nice docker logs web')

    def test_an_unknown_option_before_the_verb_may_take_a_read_word_as_its_value(self):
        self.refused(
            'podman --hooks-dir ps run alpine', 'podman --conmon ps run a', 'nerdctl --hosts-dir ps run a',
            'docker buildx --builder ps build .', 'podman --some-new-option ps run a',
        )  # fmt: skip
        self.allowed(
            'docker --tls ps run', 'docker --remote ps', 'podman -r ps run', 'docker compose -f a.yml logs watch'
        )

    def test_the_wrapper_words_the_scan_reads_and_the_verbs_that_another_rule_also_refuses(self):
        from agentguard import codeok

        for cmd in (
            'watch chroot . ls', 'eatmydata chroot . ls', 'fakeroot chroot . ls', 'unbuffer chroot . ls',
            'docker builder build .', 'kubectl debug p', 'kubectl attach p',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                self.assertTrue(codeok.container_run(cmd.split()), cmd)  # judged here, whatever other rules say

    def test_the_verbs_of_the_less_common_runners_are_refused(self):
        self.refused(
            'kubectl attach p', 'kubectl debug p', 'buildah bud .', 'buildah build .', 'ctr task exec x', 'ctr run x',
            'crictl run x', 'crictl runp x', 'runc exec c', 'runc start c', 'multipass shell v', 'multipass launch',
            'multipass start v',
        )  # fmt: skip

    def test_the_sentence_says_the_name_to_remove_real_mode_and_holds_no_code(self):
        no, why = self.area.ask('docker run --rm alpine ls')
        self.assertTrue(no)
        for word in ('container', 'removed', 'real mode', 'agent_code_guard'):
            self.assertIn(word, why)
        self.assertNotIn('`', why)

    def test_the_kind_is_off_when_not_listed_and_a_declared_command_runs(self):
        off = TheKindsAndTheDeclaredCommands.make('npm test', guard=['own-script'])
        self.assertFalse(off.ask('docker run --rm alpine ls')[0])
        on = TheKindsAndTheDeclaredCommands.make('docker compose run tests')
        self.assertFalse(on.ask('docker compose run tests')[0])  # the owner's own check
        no, _ = on.ask(
            'docker compose run tests sh -c x'
        )  # words after a declared command, with no file: exact text only
        self.assertTrue(no)
        self.assertTrue(on.ask('docker run --rm alpine ls')[0])


class ToolsThatRunAFileTheTaskWrote(Base):
    """KI-44: code run through the project's own tools. (1) `awk -f` and `sed -f` with a file the task wrote; (2) the
    loader and settings options of test and build tools (jest, webpack, vite, eslint, rollup, babel, prettier, mocha,
    `pytest -p` and `-c`, gradle, mvn and tox settings files) that point at a file the task wrote; (3) `uv run`,
    `pipenv run`, `poetry run` and their kind, which are judged as the command they run. Refused unless `loader` is in
    `agent_code_guard`; a file that was there at the start and a tool's own plain words stay allowed."""

    def test_awk_and_sed_with_a_program_file_the_task_wrote(self):
        self.refused(
            'awk -f src/x.awk /dev/null',
            'sed -f src/x.sed src/keep.py',
            'sed -n -f src/x.sed src/keep.py',
            says='agent_code_guard',
        )

    def test_the_settings_option_of_a_test_or_build_tool_with_a_file_the_task_wrote(self):
        self.refused(
            'jest --config src/my.config.js',
            'jest -c src/my.config.js',
            'webpack --config src/my.config.js',
            'vite --config src/my.config.js',
            'eslint -c src/my.config.js src',
            'rollup -c src/my.config.js',
            'babel --config-file src/my.config.js src',
            'prettier --config src/my.config.js src',
            'pytest -c src/x.ini',
            'tox -c src/x.ini',
            'mvn -s src/settings.xml test',
            'gradle --init-script src/x.gradle build',
            says='agent_code_guard',
        )

    def test_mocha_require_was_already_refused_by_the_loader_rule_of_every_mode(self):
        self.refused('mocha --require src/my.config.js', says='wrote')

    def test_a_pytest_plugin_the_task_wrote(self):
        self.refused('pytest -p src.mine', says='agent_code_guard')

    def test_a_runner_word_is_judged_as_the_command_it_runs(self):
        self.refused(
            'pipenv run python src/mine.py', 'poetry run python src/mine.py', 'uv run python src/mine.py', says='wrote'
        )

    def test_control_the_same_tools_with_files_that_were_there_at_the_start_run(self):
        self.allowed(
            'jest --config jest.config.js',
            'jest -c jest.config.js',
            'awk -f tools/old.py /dev/null',
            'pytest -p no:cacheprovider',
            'pytest -x -q tests',
            'uv run pytest',
            'poetry run pytest',
            'pipenv run pytest',
            'npx jest',
            'make test',
            'tsc -p tsconfig.json',
        )


class LoaderOptionsInDetail(Base):
    """T-H5: the forms of the loader kind beyond the table of the thirteen tools."""

    def test_the_attached_short_form_of_every_short_option_is_judged(self):
        self.refused(
            'jest -csrc/my.config.js', 'pytest -csrc/x.ini', 'mvn -ssrc/settings.xml test', 'awk -fsrc/x.awk /dev/null',
            'sed -fsrc/x.sed src/keep.py', 'eslint -csrc/my.config.js src', 'rollup -csrc/my.config.js',
            says='agent_code_guard',
        )  # fmt: skip

    def test_a_tool_run_as_a_module_or_through_a_launcher_is_judged_as_the_tool(self):
        self.refused(
            'python3 -m pytest -p src.mine', 'python3 -m pytest -c src/x.ini',
            'python3 -m mypy --config-file src/x.ini', 'python3 -m tox -c src/x.ini', 'uvx pytest -c src/x.ini',
            'npm exec -- jest --config src/my.config.js',
            'npm exec jest -- --config src/my.config.js', 'pnpm exec jest -c src/my.config.js',
            'pipx run pytest -c src/x.ini', says='agent_code_guard',
        )  # fmt: skip
        self.allowed('python3 -m pytest -x -q', 'uvx pytest -x', 'npm exec -- jest --coverage')

    def test_a_value_the_guard_cannot_read_is_refused_not_passed(self):
        self.refused(
            'jest --config=', 'jest --config --', 'jest --config $CONFIG', 'jest --config ~/x.js', 'jest --config `ls`',
            says='cannot read',
        )  # fmt: skip

    def test_an_option_hidden_in_another_option_and_the_options_that_run_a_module(self):
        self.refused(
            'pytest -o addopts="-p src.mine"', 'pytest --override-ini=addopts="-c src/x.ini"',
            'pylint --init-hook "import os"', 'jest --testRunner src/my.config.js', 'jest --reporters src/my.config.js',
            'jest --transform src/my.config.js', 'jest --preset src/my.config.js', 'jest --resolver src/my.config.js',
            'jest --snapshotResolver src/my.config.js', 'jest --watchPlugins src/my.config.js',
            'jest --setupFilesAfterEnv src/my.config.js', says='agent_code_guard',
        )  # fmt: skip
        self.allowed('pytest -o addopts="-x -q"', 'pylint --load-plugins pylint_django')

    def test_vitest_and_playwright_and_every_other_option_of_the_table_have_a_line(self):
        self.refused(
            'vitest --config src/my.config.js', 'vitest -c src/my.config.js', 'playwright test -c src/my.config.js',
            'playwright test --config src/my.config.js', 'jest --globalSetup src/my.config.js',
            'jest --globalTeardown src/my.config.js', 'jest --setupFiles src/my.config.js',
            'eslint --rulesdir src/my.config.js src', 'prettier --plugin src/my.config.js src',
            'mocha -r src/my.config.js', 'mocha --file src/my.config.js', 'mocha --import src/my.config.js',
            'mvn -f src/settings.xml test', 'mvn --file src/settings.xml test', 'mvn -gs src/settings.xml test',
            'gradle -I src/x.gradle build', 'gradle -c src/x.gradle build', 'gradle --settings-file src/x.gradle build',
            'gradle -b src/x.gradle build', 'gradle --build-file src/x.gradle build', 'mypy --config-file src/x.ini',
            'gawk -f src/x.awk /dev/null', 'sed --file src/x.sed src/keep.py', 'awk --file src/x.awk /dev/null',
        )  # fmt: skip

    def test_a_plugin_that_is_a_package_folder_is_judged_by_its_init_file(self):
        (self.area.work / 'src' / 'pkgplug').mkdir(exist_ok=True)
        (self.area.work / 'src' / 'pkgplug' / '__init__.py').write_text('x = 1\n')
        self.refused('pytest -p src.pkgplug', says='agent_code_guard')

    def test_the_equals_form_the_attached_plugin_and_a_package_folder_are_judged_too(self):
        (self.area.work / 'src' / 'pkgplug').mkdir(exist_ok=True)
        self.refused('jest --config=src/my.config.js', 'pytest -psrc.mine', says='agent_code_guard')

    def test_a_file_outside_the_work_area_is_refused_and_a_plugin_by_name_is_not(self):
        out = tempfile.mkdtemp()
        self.refused('jest --config %s/x.js' % out, 'pytest -c %s/x.ini' % out, says='agent_code_guard')
        self.allowed('pytest -p xdist', 'pytest -p pytest_cov', 'pytest -p no:cacheprovider', 'jest --config')

    def test_a_declared_command_is_exempt_by_its_exact_text_and_the_kind_can_be_taken_out(self):
        declared = TheKindsAndTheDeclaredCommands.make('pytest -c src/x.ini')
        (declared.work / 'src' / 'x.ini').write_text('[pytest]\n')  # made in this task
        self.assertFalse(declared.ask('pytest -c src/x.ini')[0])
        self.assertTrue(declared.ask('pytest -c src/x.ini --maxfail 1')[0])  # not the declared text
        off = TheKindsAndTheDeclaredCommands.make('npm test', guard=['own-script'])
        (off.work / 'src' / 'x.ini').write_text('[pytest]\n')
        self.assertFalse(off.ask('pytest -c src/x.ini')[0])

    def test_a_launcher_word_with_its_own_options_runs_the_command_after_it(self):
        self.refused(
            'uv run --with rich python src/mine.py', 'conda run -n env python src/mine.py',
            'hatch run python src/mine.py', 'pdm run python src/mine.py', 'rye run python src/mine.py',
            'uv run -- python src/mine.py', says='wrote',
        )  # fmt: skip
        self.allowed('uv run --with rich pytest', 'conda run -n env pytest -q', 'hatch run pytest')
        self.refused(
            'uv run --python 3.12 pytest -p src.mine', 'conda run -n env pytest -c src/x.ini', says='agent_code_guard'
        )

    def test_a_program_written_on_the_command_line_behind_a_launcher_is_inline(self):
        for cmd in (
            'pipenv run python -c 1', 'yarn node -e 1', 'docker run x python3 -c 1', 'uv run python -c 1',
            'timeout 5 python3 -c 1', 'poetry run python -c 1',
        ):  # fmt: skip
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd)
        for cmd in ('docker run x echo -e hi', 'uv run pytest -c x.ini', 'poetry run python tools/old.py'):
            with self.subTest(cmd=cmd):  # no program on the command line in these (the other kinds judge them)
                self.assertFalse(codeok_inline(cmd), cmd)


class LocalPackagesThroughLaunchers(Base):
    """A1: a Python package the task wrote, run or installed through a launcher, is a script the task wrote (the kind
    `own-script`, on by default); a package from the registry by name, or a folder from the start, is not."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        (cls.area.work / 'src' / 'pypkg').mkdir(exist_ok=True)
        (cls.area.work / 'src' / 'pypkg' / 'pyproject.toml').write_text('[project]\nname = "x"\n')

    def test_each_way_to_hand_a_local_package_to_a_launcher_is_refused(self):
        self.refused(
            'uvx ./src/pypkg', 'uvx --from ./src/pypkg tool', 'uv tool run --from ./src/pypkg tool',
            'uv tool install ./src/pypkg', 'uv run --with ./src/pypkg tool', 'uv run --with=./src/pypkg,rich tool',
            'pipx run --spec ./src/pypkg tool', 'pipx install ./src/pypkg', 'uv run --with-editable ./src/pypkg tool',
            says='own-script',
        )  # fmt: skip

    def test_a_name_from_the_registry_and_a_folder_from_the_start_are_not_refused(self):
        self.allowed(
            'uvx ruff', 'uv run pytest', 'uv tool install ruff', 'pipx run pytest', 'uv run --with rich pytest',
            'pipx run --spec ruff ruff', 'uvx ./scripts',
        )  # fmt: skip

    def test_a_declared_command_and_the_kind_taken_out_run(self):
        declared = TheKindsAndTheDeclaredCommands.make('uvx ./src/pypkg')
        (declared.work / 'src' / 'pypkg').mkdir(parents=True, exist_ok=True)
        (declared.work / 'src' / 'pypkg' / 'pyproject.toml').write_text('x\n')
        self.assertFalse(declared.ask('uvx ./src/pypkg')[0])
        self.assertTrue(declared.ask('uvx ./src/pypkg --flag')[0])
        off = TheKindsAndTheDeclaredCommands.make('npm test', guard=['inline'])
        (off.work / 'src' / 'pypkg').mkdir(parents=True, exist_ok=True)
        (off.work / 'src' / 'pypkg' / 'pyproject.toml').write_text('x\n')
        self.assertFalse(off.ask('uvx ./src/pypkg')[0])


class ModulesAndLaunchersSecondRound(Base):
    """`python -m` on a package folder, in its attached form and for the modules that run a file or text; `uv run`'s
    own options; `uvx`'s value options; `deno test`, `bench` and `install` on a file the task wrote."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        w = cls.area.work / 'src'
        (w / 'mypkg').mkdir(exist_ok=True)
        (w / 'mypkg' / '__main__.py').write_text('print(1)\n')
        (w / 'mypkg' / '__init__.py').write_text('')
        for name in ('mine_test.ts', 'b.ts', 'mine.ts', 'reqs.txt'):
            (w / name).write_text('x\n')
        for pkg, end in (('mainonly', '__main__.py'), ('initonly', '__init__.py')):  # each package ending on its own
            (w / pkg).mkdir(exist_ok=True)
            (w / pkg / end).write_text('print(1)\n')

    def test_python_m_on_a_package_the_task_wrote_is_its_main_file_and_the_attached_form_is_read(self):
        self.refused('python3 -m src.mypkg', 'python3 -msrc.mypkg', 'python3 -m src.mine', says='own-script')

    def test_the_modules_that_run_a_file_run_it_and_the_two_that_run_text_are_inline(self):
        self.refused(
            'python3 -m cProfile src/mine.py', 'python3 -m trace --trace src/mine.py', 'python3 -m pdb src/mine.py',
            'python3 -m runpy src/mine.py', 'python3 -m profile src/mine.py', says='own-script',
        )  # fmt: skip
        self.refused('python3 -m timeit "1 + 1"', 'python3 -m code', 'python3 -mtimeit x', says='inline')
        self.allowed('python3 -m pytest src/keep.py', 'python3 -m unittest', 'python3 -m json.tool package.json')

    def test_uv_runs_a_module_a_requirements_file_and_a_folder_it_is_pointed_at(self):
        self.refused(
            'uv run -m src.mypkg', 'uv run --module src.mypkg', 'uv run --with-requirements src/reqs.txt tool',
            'uv run --directory src --with ./mypkg tool', says='own-script',
        )  # fmt: skip
        self.allowed('uv run --package x pytest', 'uv run -m pytest', 'uv run --directory tools pytest')

    def test_uvx_reads_its_value_options_before_the_package(self):
        self.refused('uvx -p 3.12 ./src/mypkg', 'uvx --python 3.12 ./src/mypkg', says='own-script')
        self.allowed('uvx -p 3.12 ruff', 'uvx --python 3.12 ruff check')

    def test_deno_test_bench_and_install_run_the_file_they_name(self):
        self.refused(
            'deno test src/mine_test.ts', 'deno bench src/b.ts', 'deno install -g src/mine.ts',
            'deno test --allow-read src/mine_test.ts', says='own-script',
        )  # fmt: skip
        self.allowed('deno test', 'deno fmt', 'deno test --allow-read')

    def test_the_value_of_a_file_modules_own_option_is_not_the_file_it_runs(self):
        self.allowed('python3 -m pdb -c continue src/keep.py', 'python3 -m cProfile -o out.prof src/keep.py')
        self.refused(
            'python3 -m pdb -c continue src/mine.py', 'python3 -m cProfile -o out.prof src/mine.py',
            'python3 -m trace --coverdir cov --trace src/mine.py', says='own-script',
        )  # fmt: skip

    def test_each_package_ending_and_each_uv_run_value_option_is_held_by_a_case_of_its_own(self):
        self.refused(
            'python3 -m src.mainonly', 'python3 -m src.initonly', 'uv run --directory src --with reqs.txt tool',
            'uv run --package x python3 src/mine.py', 'uv run --with-editable x python3 src/mine.py',
            'uv run --with-requirements x python3 src/mine.py', says='own-script',
        )  # fmt: skip

    def test_uv_runs_value_options_are_not_taken_for_the_command_it_runs(self):
        from agentguard import tooloptions

        for opt in ('--package', '--with-requirements', '--with-editable'):
            self.assertEqual(tooloptions.runner_inner(['uv', 'run', opt, 'x', 'pytest', '-q']), ['pytest', '-q'], opt)

    def test_an_option_with_a_value_before_the_deno_file_does_not_hide_it(self):
        self.refused(
            'deno test --filter x src/mine_test.ts', 'deno test --reporter dot src/mine_test.ts',
            'deno test --jobs 2 src/mine_test.ts', 'deno test --coverage cov src/mine_test.ts',
            'deno test --allow-read . src/mine_test.ts', 'deno test src/keep.py src/mine_test.ts',
            'deno install -n x src/mine.ts', 'deno install --name x -g src/mine.ts', 'deno bench --filter x src/b.ts',
            'deno run --ext ts src/mine.ts', says='own-script',
        )  # fmt: skip
        self.allowed('deno test --filter x', 'deno test --reporter dot src/keep.py', 'deno install')


class TheLaunchWordsOfThePackageManagersMatter(Base):
    """B: the words of `npx`, `npm exec`, `pnpm dlx` and `yarn dlx` are read by the other rules as typed (the command
    they run is judged with its folder and its options), and by the loader rule as the tool they run."""

    def test_a_publish_through_npx_with_a_package_option_is_refused_by_the_typed_words(self):
        self.refused('npx -p npm npm publish', 'npm exec -- npm publish', 'pnpm dlx npm publish', says='does not run')

    def test_the_loader_rule_reads_every_launch_form_as_the_tool(self):
        self.refused(
            'npm exec jest -- --config src/my.config.js', 'npm exec -- jest -c src/my.config.js',
            'pnpm dlx jest --config src/my.config.js', 'yarn dlx jest -c src/my.config.js',
            'pnpm exec jest -c src/my.config.js', 'yarn exec jest -c src/my.config.js', 'npx jest -c src/my.config.js',
            says='',
        )  # fmt: skip
        no, why = self.area.ask('npm exec jest -- --config src/my.config.js')
        self.assertIn('agent_code_guard', why)  # the loader rule's own sentence, where nothing else refuses it

    def test_the_launch_folder_is_kept_for_the_file_a_workspace_launcher_runs(self):
        self.refused(
            'npm exec -w api -- tsx src/cli/migrate.ts', says='is the file the package script'
        )  # the folder of `-w api` finds the file
        from agentguard import tooloptions

        self.assertEqual(
            tooloptions.runner_inner(['npm', 'exec', '-w', 'api', '--', 'tsx', 'src/cli/migrate.ts']), []
        )  # the typed words stay: another rule needs the `-w api`
        self.assertEqual(
            tooloptions.runner_inner(['npm', 'exec', '-w', 'api', '--', 'tsx', 'x.ts'], js=True), ['tsx', 'x.ts']
        )


class TheHomeFolderByItsResolvedPath(Base):
    """KI-7: the guard judges the home folder by the spellings it knows. The owner's home is judged by its resolved
    path (the password database's, not `$HOME`, which the launcher moves into the run folder): a `cd` into it, in any
    spelling, or into a link that resolves there, is refused, and so is a command that runs with it as its folder
    (`ls`, `git log` and `python3 -c` read it without naming a path)."""

    home = pwd.getpwuid(os.getuid()).pw_dir

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmp = Path(tempfile.mkdtemp())
        cls.link = cls.tmp / 'h'
        cls.link.symlink_to(cls.home)

    def test_a_move_into_the_owners_home_in_any_spelling_is_refused(self):
        h = self.home
        self.refused(
            'cd %s && ls' % h,
            'cd %s// && ls' % h,
            'cd %s/../%s && ls' % (h, Path(h).name),
            *(['cd /proc/self/root%s && ls' % h] if os.path.isdir('/proc/self/root') else []),  # Linux's way round only
            'cd %s && ls' % self.link,
            'cd ~%s && ls' % pwd.getpwuid(os.getuid()).pw_name,
            'cd %s && git log' % h,
            says='real mode',
        )

    def test_control_the_run_folder_the_work_area_and_a_subfolder_are_fine(self):
        self.allowed('cd ~ && ls', 'cd $HOME && ls', 'cd src && ls', 'cd . && ls', 'ls', 'cd /tmp && ls')

    def test_a_folder_under_the_home_and_a_shell_already_in_it_are_refused(self):
        self.refused('cd %s/some/folder' % self.home, 'pushd %s' % self.home, says='real mode')
        no, why = self.run_in('ls', self.home)
        self.assertTrue(no)
        self.assertIn('real mode', why.lower())

    def test_a_work_area_under_the_home_allows_its_own_folders_and_refuses_the_way_up_to_the_home(self):
        from agentguard import codeok

        ctx = {'owner_home': '/srv/owner'}  # a developer's machine keeps the work area under the home
        work = '/srv/owner/projects/app'
        self.assertEqual(codeok.in_home(work + '/src', ctx, [work]), '')  # cd src
        self.assertEqual(codeok.in_home(work, ctx, [work]), '')
        self.assertTrue(codeok.in_home('/srv/owner/projects', ctx, [work]))  # cd .. from the root of the work area
        self.assertTrue(codeok.in_home('/srv/owner', ctx, [work]))

    def test_on_a_mac_the_comparison_ignores_case(self):
        from unittest import mock

        from agentguard import codeok

        ctx = {'owner_home': '/srv/Owner'}
        with mock.patch('sys.platform', 'linux'):
            self.assertEqual(codeok.in_home('/srv/owner/x', ctx, []), '')  # elsewhere the names differ
        with mock.patch('sys.platform', 'darwin'):
            self.assertTrue(codeok.in_home('/srv/owner/x', ctx, []))

    def test_a_linked_home_is_judged_by_where_it_resolves(self):
        from unittest import mock

        from agentguard import codeok

        entry = types.SimpleNamespace(pw_dir=str(self.link))  # the database names the link
        with mock.patch('pwd.getpwuid', return_value=entry):
            self.assertEqual(codeok.owner_home(), os.path.realpath(self.home))

    def test_the_places_an_agent_works_in_are_not_the_home_even_when_it_is_under_it(self):
        self.allowed('cd src && ls', 'cd /tmp && ls', 'cd ~ && ls')
        self.assertFalse(self.run_in('ls', str(self.area.work))[0])

    def test_with_no_password_database_entry_the_rule_is_off_and_doctor_says_so(self):
        from unittest import mock

        from agentguard import codeok
        from freshstart import hookprobe

        with mock.patch.object(codeok, 'owner_home', lambda: ''):
            info = hookprobe.scripts_report(self.area.root, self.area.cfg)[1]
            self.assertIn(codeok.NO_HOME, info)
        self.assertNotIn(codeok.NO_HOME, hookprobe.scripts_report(self.area.root, self.area.cfg)[1])
        self.assertEqual(codeok.in_home(self.home, {}, []), '')  # a launch with no home to judge: nothing refused

    def test_control_a_read_of_a_named_file_in_it_is_refused_today(self):
        self.refused('cat %s/.bashrc' % self.home, 'cat %s/.bashrc' % self.link, says='outside')


class AScriptOutsideTheWorkAreaThatWasThereFirst(Base):
    """KI-35: a Python or Node script that exists outside the work area is judged only by the word lists. Refused
    unless `outside-script` is in `agent_code_guard`; the kit's own folder and the system's programs are not judged."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.out = Path(tempfile.mkdtemp())
        (cls.out / 'a.py').write_text('print("hello")\n')
        (cls.out / 'a.js').write_text('console.log("hello")\n')
        (cls.out / 'a.sh').write_text('#!/bin/sh\necho hello\n')

    def test_a_python_or_node_script_from_outside_is_refused(self):
        self.refused('python3 %s/a.py' % self.out, 'node %s/a.js' % self.out, says='agent_code_guard')

    def test_the_other_programs_of_an_interpreter_and_the_sentence(self):
        (self.out / 'a.rb').write_text('puts 1\n')
        (self.out / 'a.php').write_text('<?php echo 1;\n')
        (self.out / 'a.mjs').write_text('console.log(1)\n')
        self.refused('php %s/a.php' % self.out, 'node %s/a.mjs' % self.out, says='outside-script')
        (self.out / 'a.pl').write_text('print 1;\n')
        (self.out / 'a.ts').write_text('console.log(1)\n')
        self.refused(
            'ruby %s/a.rb' % self.out, 'perl %s/a.pl' % self.out, 'tsx %s/a.ts' % self.out, says='outside-script'
        )
        no, why = self.area.ask('python3 %s/a.py' % self.out)
        for word in ('outside the work area', 'removed', 'real mode', 'agent_code_guard'):
            self.assertIn(word, why)
        self.assertNotIn('`', why)

    def test_the_kits_own_folder_the_work_area_and_a_declared_command_are_not_judged_and_the_kind_can_be_taken_out(
        self,
    ):
        from sfk import common

        kit = Path(common.__file__).resolve().parent.parent
        self.allowed('python3 %s/factory.py status' % kit, 'python3 src/keep.py')
        declared = TheKindsAndTheDeclaredCommands.make('python3 %s/a.py' % self.out)
        self.assertFalse(declared.ask('python3 %s/a.py' % self.out)[0])
        self.assertTrue(declared.ask('python3 %s/a.py extra' % self.out)[0])
        off = TheKindsAndTheDeclaredCommands.make('npm test', guard=['own-script'])
        self.assertFalse(off.ask('python3 %s/a.py' % self.out)[0])

    def test_control_a_shell_script_from_outside_is_read_line_by_line_and_runs_when_clean(self):
        self.allowed('sh %s/a.sh' % self.out)


class TheGitLinkOfTheWorkArea(Base):
    """KI-36: a program that rewrites the work area's git link and runs `git` in one process is not seen by the guard.
    Refused: a command that sets core.worktree, GIT_DIR or GIT_WORK_TREE (refused today), and one that writes `.git`
    or a gitdir link anywhere inside the work area (today only the top `.git` is closed)."""

    def test_a_git_link_written_in_a_subfolder_is_refused(self):
        self.refused(
            'echo "gitdir: ../../x" > src/.git',
            'printf "gitdir: /x" > apps/web/.git',
            'mkdir -p src/n/.git',
            'touch src/.git',
            'cp -r .git src/g',
            says='real mode',
        )

    def test_an_archive_the_task_wrote_is_not_unpacked_into_the_work_area_but_others_are(self):
        import subprocess

        w = self.area.work
        subprocess.run(['tar', 'cf', str(w / 'src' / 'pack.tar'), '-C', str(w), 'src/mine.py'], check=True)
        self.refused('tar xf src/pack.tar -C src', 'tar -xf src/pack.tar', 'unzip src/pack.zip', says='real mode')
        self.allowed('tar tf src/pack.tar')  # a listing unpacks nothing

    def test_an_archive_unpacked_outside_the_work_area_is_not_refused(self):
        import subprocess

        w = self.area.work
        subprocess.run(['tar', 'cf', str(w / 'src' / 'dl.tgz'), '-C', str(w), 'src/mine.py'], check=True)
        out = tempfile.mkdtemp()
        self.allowed(
            'tar xzf src/dl.tgz -C %s' % out,
            'tar xzf src/dl.tgz --directory=%s' % out,
            'unzip src/pack.zip -d %s' % out,
            '7z x src/pack.7z -o%s' % out,
        )
        self.refused(
            'tar xzf src/dl.tgz -C src', 'tar xzf src/dl.tgz --directory=src', 'tar xzf src/dl.tgz', says='work area'
        )
        self.refused('unzip src/pack.zip -d src', '7z x src/pack.7z -osrc', says='work area')

    def test_the_git_folder_is_not_copied_or_moved_anywhere(self):
        self.refused('cp -r .git src/g', 'mv .git src/g', 'rsync -a .git src/g', 'cp -r src/.GIT x', says='')

    def test_control_the_settings_and_variables_that_move_git_are_refused_today(self):
        self.refused(
            'git config core.worktree /x',
            'git -c core.worktree=/x status',
            'GIT_DIR=/x git status',
            'GIT_WORK_TREE=/x git status',
            'export GIT_DIR=/x',
            'echo "gitdir: /x" > .git',
            says='',
        )

    def test_control_ordinary_git_runs(self):
        self.allowed('git status', 'git log -1', 'git -C src status', 'git diff --stat')


if __name__ == '__main__':
    unittest.main()
