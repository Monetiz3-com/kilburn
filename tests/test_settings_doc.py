"""docs/SETTINGS.md is held to the code: every setting in `common.DEFAULTS` has a row, with the kind, default and
allowed values the code gives it, the steps that read it (each one a step whose files really name it) and whether it is
read from main. Nothing is in the document that is not a setting. The sub-keys of the settings that hold an object
(`accounts.builder`, `sandbox.runtime` ...) are held the same way. The kinds and the choices themselves are judged
in test_w17_settings.py; this file holds the document to them."""

import inspect
import json
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import budget, common, gateprofile, mergejob, sandbox

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'SETTINGS.md').read_text()
DEFAULTS, ALLOWED = common.DEFAULTS, common.ALLOWED
SHORT = 60  # a default longer than this is shown as a count

# the files of each step: a step named for a setting must have a file in it that names the setting
STEPS = {
    'set-up': ('wizard', 'setup', 'install', 'publish', 'services', 'adapters', 'common'),
    'plan': ('plan', 'queue', 'limits', 'tasks', 'codemap', 'scope'),
    'queue': ('queue',),
    'runner': (
        'runner',
        'circle',
        'flow',
        'agents',
        'build',
        'budget',
        'adapters',
        'health',
        'decisions',
        'factory',
        'dispatch',
        'gates',
        'relay',
        'servers',
        'use',
        'gateprofile',
    ),
    'machine': (
        'mergejob',
        'flow',
        'machine',
        'gates',
        'gateprofile',
        'approvals',
        'hidden',
        'heartbeat',
        'selfreport',
        'pagenotes',
    ),
    'page': ('page', 'pagesays', 'summary', 'health', 'report_wave', 'heartbeat', 'halts', 'pagelines', 'pagewords'),
    'release': ('release', 'services'),
    'adopt': ('adopt', 'cutover', 'timers'),
    'guard': ('hook', 'classifier', 'monitor', 'sandbox', 'relay', 'leaks', 'records', 'review'),
    'upkeep': ('fragments',),
    'learn': ('learn', 'propose'),
    'everywhere': (),
}


def kind_of(key):
    d = DEFAULTS[key]
    if key in ALLOWED:
        return 'choice'
    if key.endswith('_cmd') or key == 'approval_sync':
        return 'text or list'
    if isinstance(d, bool):
        return 'yes/no'
    if isinstance(d, (int, float)):
        return (
            'whole number' if isinstance(d, int) and not key.endswith(('_minutes', '_seconds', '_hours')) else 'number'
        )
    return {str: 'text', list: 'list', dict: 'object'}[type(d)]


def allowed_of(key):
    d = DEFAULTS[key]
    kind = kind_of(key)
    if kind == 'choice':
        return ', '.join('`%s`' % x if x else '`""`' for x in ALLOWED[key])
    if kind == 'yes/no':
        return 'true or false'
    if kind in ('whole number', 'number'):
        return ('a whole number' if kind == 'whole number' else 'a number') + (
            ' above zero, or zero' if d == 0 else ' above zero'
        )
    if kind == 'list':
        return {
            'trusted_cards': 'a list of whole numbers',
            'acceptance_fail_codes': 'a list of whole numbers',
            'services': 'a list of objects',
            'gates': 'a list of objects',
        }.get(key, 'a list of text')
    return {'text': 'text', 'text or list': 'text or a list', 'object': 'an object'}[kind]


def default_cell(value):
    text = json.dumps(value)
    if len(text) <= SHORT:
        return '`%s`' % text
    return '(%d entries)' % len(value)


def rows():
    """{setting: [cells]} of the main tables: `| `key` | default | kind | allowed | read by | meaning |`."""
    out = {}
    for line in TEXT.splitlines():
        m = re.match(r'\| `([a-z_0-9]+)` \| (.*?) \| ([^|]*) \| ([^|]*) \| ([^|]*) \| (.*) \|$', line)
        if m:
            out[m[1]] = [x.strip() for x in m.groups()[1:]]
    return out


SUBKEYS = {
    'accounts': DEFAULTS['accounts'],
    'tokens': DEFAULTS['tokens'],
    'models': DEFAULTS['models'],
    'jobs': DEFAULTS['jobs'],
    'risk_policy': DEFAULTS['risk_policy'],
    'risk_paths': DEFAULTS['risk_paths'],
    'fragments': DEFAULTS['fragments'],
    'sandbox': sandbox.DEFAULTS,
    'agent_budget': budget.DEFAULTS,
    'other_family': DEFAULTS['other_family'],
}


def subrows():
    """{`setting.key`: default cell} of the sub-key tables: `| `a.b` | default | meaning |`."""
    out = {}
    for line in TEXT.splitlines():
        m = re.match(r'\| `([a-z_0-9]+\.[^`]+)` \| (.*?) \| (.*) \|$', line)
        if m and m[1].split('.')[0] in SUBKEYS:
            out[m[1]] = m[2].strip()
    return out


class EverySettingIsHere(unittest.TestCase):
    def test_every_setting_has_a_row_and_every_row_is_a_setting(self):
        self.assertEqual(sorted(rows()), sorted(DEFAULTS))

    def test_each_row_gives_the_kind_default_and_allowed_values_the_code_gives(self):
        for key, cells in rows().items():
            default, kind, allowed = cells[0], cells[1], cells[2]
            self.assertEqual(kind, kind_of(key), '%s: kind' % key)
            self.assertEqual(default, default_cell(DEFAULTS[key]), '%s: default' % key)
            self.assertEqual(allowed, allowed_of(key), '%s: allowed' % key)

    def test_the_choices_are_the_ones_common_allows(self):
        for key, choices in ALLOWED.items():
            self.assertEqual(rows()[key][2], ', '.join('`%s`' % c if c else '`""`' for c in choices))

    def test_every_setting_says_what_it_means_and_what_goes_wrong(self):
        for key, cells in rows().items():
            self.assertIn('**If wrong:**', cells[4], key)
            self.assertGreater(len(cells[4].split('**If wrong:**')[0].strip()), 12, key)

    def test_the_steps_named_for_a_setting_are_steps_whose_files_name_it(self):
        src = {p.stem: p.read_text() for d in _paths.CODE_FOLDERS for p in (ROOT / 'scripts' / d).glob('*.py')}
        src['factory'] = (ROOT / 'scripts' / 'factory.py').read_text()
        for key, cells in rows().items():
            said = [s.strip() for s in cells[3].split(';')[0].split(',') if s.strip()]
            self.assertTrue(said, key)
            for step in said:
                self.assertIn(step, STEPS, '%s names the step %r, which is not one of %s' % (key, step, sorted(STEPS)))
                if step == 'everywhere':
                    continue
                named = [f for f in STEPS[step] if re.search(r'[\'"]%s[\'"]' % re.escape(key), src.get(f, ''))]
                self.assertTrue(named, '%s: no file of the step %r names it' % (key, step))

    def test_a_setting_is_marked_from_main_exactly_when_the_merge_job_takes_it_from_main(self):
        for key, cells in rows().items():
            self.assertEqual('; from main' in cells[3], key in mergejob.RULE_KEYS, key)


class QuotedWords(unittest.TestCase):
    def test_every_refusal_or_message_the_page_quotes_is_in_the_code(self):
        code = ' '.join(p.read_text() for p in (ROOT / 'scripts').rglob('*.py')).lower()
        for key, cells in rows().items():
            for quoted in re.findall(r'"([^"]{6,})"', cells[4]):
                self.assertIn(quoted.lower(), code, '%s quotes "%s", which is in no code' % (key, quoted))


class EnvironmentVariables(unittest.TestCase):
    def test_each_variable_the_page_names_is_one_the_code_reads(self):
        section = TEXT.split('## Environment variables', 1)[1].split('Inside `models', 1)[0]
        names = set(re.findall(r'`(FACTORY_[A-Z0-9_]+)`', section))
        code = ' '.join(p.read_text() for p in (ROOT / 'scripts').rglob('*.py'))
        for name in names - set(common.LOGIN_ENV.values()):  # the login names are built from the role
            self.assertIn(name, code, name)
        self.assertIn(mergejob.WRAPPER_ENV, names)
        for var in common.LOGIN_ENV.values():
            self.assertIn(var, names)
        self.assertIn('FACTORY_RECORDS_KEY', names)


class SubKeys(unittest.TestCase):
    def test_every_key_inside_an_object_setting_has_a_row_with_its_default(self):
        got = subrows()
        want = {}
        for name, obj in SUBKEYS.items():
            for k, v in obj.items():
                want['%s.%s' % (name, k)] = v
        self.assertEqual(sorted(got), sorted(want))
        for key, value in want.items():
            cell = got[key]
            if not cell.startswith('('):  # a long value is described, not repeated
                self.assertEqual(cell, '`%s`' % json.dumps(value), key)
            else:
                self.assertEqual(cell, '(%d entries)' % len(value), key)

    def test_a_model_side_names_its_keys(self):
        for side in ('primary', 'secondary'):
            self.assertEqual(sorted(DEFAULTS['models'][side]), ['command', 'family'])
        for word in ('runtime', 'prompt', 'wrapped'):
            self.assertIn('`models.<side>.%s`' % word, TEXT)


class AcceptScopeSaysWhatCountsAsDocumentation(unittest.TestCase):
    """The list the `accept_scope` row gives is the one the merge job uses (`mergejob.DOCUMENTATION` and friends)."""

    def row(self):
        return rows()['accept_scope']

    def test_the_kinds_and_the_folders_are_the_codes(self):
        text = ' '.join(' '.join(self.row()).split())
        self.assertEqual(
            sorted(x.rpartition('.')[2] for x in mergejob.DOCUMENTATION if x.startswith('**/*.')),
            ['gif', 'jpeg', 'jpg', 'md', 'png', 'rst', 'svg', 'txt'],
        )
        self.assertEqual(
            sorted(x for x in mergejob.DOCUMENTATION if not x.startswith('**/')), ['CHANGELOG*', 'LICENSE*']
        )
        for word in ('Markdown', 'reStructuredText', 'text and image files', '`LICENSE`', '`CHANGELOG`'):
            self.assertIn(word, text)
        self.assertEqual(
            sorted(x.strip('*/') for x in mergejob.NOT_DOCUMENTATION),
            ['__tests__', 'e2e', 'resources', 'spec', 'src', 'test', 'tests'],
        )
        self.assertIn('the `src`, `test`, `tests`, `resources`, `spec`, `e2e` and `__tests__` folders (any case)', text)
        for one in (
            'build.sbt',
            'poetry.lock',
            'package-lock.json',
            'pytest.ini',
            '.factory/config.json',
            'a/__snapshots__/s',
        ):
            self.assertTrue(gateprofile.EVERYTHING.search(one) or mergejob.matches(one, mergejob.ALSO), one)
        self.assertFalse(gateprofile.EVERYTHING.search('README.md') or mergejob.matches('README.md', mergejob.ALSO))
        runs_all = lambda f: bool(gateprofile.EVERYTHING.search(f) or mergejob.matches(f, mergejob.ALSO))  # noqa: E731
        for one in ('docs/program/PRD.md', 'docs/plan/a.md', '.github/x.md', 'config/README.md', 'requirements.txt'):
            self.assertTrue(runs_all(one), one)  # listed before documentation is looked at, so it runs everything
        self.assertFalse(runs_all('docs/HOW-IT-WORKS.md'))
        for part in ('docs/plan', 'docs/program', 'docs/tasks', '.github', 'config', 'project', 'a requirements.txt'):
            self.assertIn(part.replace('a ', ''), text)
        for folder in ('src/test', 'resources', 'test-data'):
            self.assertTrue(any(folder in g for g in mergejob.ALSO), folder)
            self.assertIn('`%s`' % folder, text)


class FrozenDocsAreEveryChangesRule(unittest.TestCase):
    def test_the_plan_code_and_the_merge_jobs_scope_check_read_it_and_the_page_says_so(self):
        scripts = Path(__file__).resolve().parent.parent / 'scripts'
        readers = sorted(str(p.relative_to(scripts)) for p in scripts.rglob('*.py') if 'frozen_docs' in p.read_text())
        self.assertEqual(
            readers,
            ['freshstart/existing.py', 'projectasks/guardkeys.py', 'sfk/common.py', 'sfk/mergejob.py', 'sfk/plan.py'],
        )  # set-up asks it, the settings-change words, the setting's line, the merge job's scope check, the plan's rule
        self.assertIn('A spec or a build that touches one is refused by the merge job as out of scope', TEXT)
        self.assertIn('frozen_docs', mergejob.RULE_KEYS)  # read from main, so the row's "from main only" holds
        self.assertIn('The list is read from main only', TEXT)


class GatesJudgeTheirOwnAcceptanceTests(unittest.TestCase):
    def test_a_spec_across_gates_of_different_tools_is_refused_in_the_words_the_row_quotes(self):
        source = inspect.getsource(mergejob)
        self.assertIn('its tests belong to gates that use different test tools', source)
        self.assertIn('cut the task by gate', source)
        self.assertIn(
            'a spec whose new acceptance tests fall under gates that use different test tools is refused', TEXT
        )
        self.assertIn('"cut the task by gate"', TEXT)


class CommandsLeaveNoLocalProcessBehind(unittest.TestCase):
    NAMED = (
        'staging_cmd verify_cmd production_cmd rollback_cmd running_cmd test_cmd grade_setup_cmd hidden_sync_cmd '
        'summary_cmd progress_cmd secret_cmd must_keep_cmd fast_check_cmd'
    ).split()

    def test_a_background_process_a_command_leaves_is_ended_when_it_returns_and_a_plain_run_would_not(self):
        import os
        import subprocess
        import time

        from helpers import SETSID

        def state(pid):
            try:
                return Path('/proc/%d/stat' % pid).read_text().split()[2]
            except OSError:
                return 'gone'

        if not Path('/proc/self/stat').exists():
            self.skipTest('needs /proc')
        script = 'sleep 30 >/dev/null 2>&1 & echo $!'
        pid = int(common.run(['sh', '-c', script]).stdout.split()[0])
        leaver = int(
            common.run(['sh', '-c', SETSID + ' sleep 30 >/dev/null 2>&1 & echo $!; sleep 0.2']).stdout.split()[0]
        )
        plain = int(subprocess.run(['sh', '-c', script], capture_output=True, text=True).stdout.split()[0])
        time.sleep(0.5)
        try:
            self.assertIn(state(pid), ('Z', 'gone'))  # ended (a zombie is dead, waiting to be reaped)
            self.assertNotIn(state(plain), ('Z', 'gone'))  # the contrast: a plain run leaves it sleeping
            self.assertNotIn(state(leaver), ('Z', 'gone'))  # one that leaves the group is not ended: the page says so
        finally:
            os.kill(plain, 9)
            if state(leaver) not in ('Z', 'gone'):
                os.kill(leaver, 9)

    def test_each_setting_the_page_names_runs_through_the_kits_run_and_the_row_says_so(self):
        from reporting import pagesays, summary

        from sfk import hidden, release, services

        for module in (release, mergejob, hidden, services, pagesays, summary.common):
            self.assertIs(getattr(module, 'run', None) or module.run, common.run)
        for key in self.NAMED:
            self.assertIn('that stays in its process group ends when it returns', rows()[key][-1], key)
            self.assertNotIn('Every local process', rows()[key][-1], key)
            self.assertIn('A process that leaves the group (`setsid`', TEXT)
            self.assertIn('`%s`' % key, TEXT.split('## Commands the kit runs for the project')[1].split('\n## ')[0])


class ADeployCommandAndSetUpsProof(unittest.TestCase):
    def test_a_release_command_runs_in_a_clean_checkout_with_its_own_environment_and_nothing_else(self):
        import os
        import subprocess
        import tempfile

        from sfk import release, services

        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'f.txt').write_text('x\n')
        env = {
            'GIT_AUTHOR_NAME': 'a',
            'GIT_AUTHOR_EMAIL': 'a@b',
            'GIT_COMMITTER_NAME': 'a',
            'GIT_COMMITTER_EMAIL': 'a@b',
        }
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(root), 'commit', '-q', '-m', 'one'], check=True, env=dict(os.environ, **env))
        sha = subprocess.run(
            ['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True
        ).stdout.strip()
        (root / 'untracked.txt').write_text('not in main\n')  # a clean checkout does not hold it
        step = release.step_env({}, 'staging', sha)
        got = release.run_at(root, {}, sha, 'echo $PWD; ls; env', step)
        out = got.stdout
        self.assertIn('f.txt', out)
        self.assertNotIn('untracked.txt', out)
        names = {line.split('=', 1)[0] for line in out.splitlines() if '=' in line}
        self.assertTrue({'FACTORY_RELEASE_SHA', 'FACTORY_RELEASE_ENV'} <= names)
        self.assertLessEqual(names - {'PWD', '_', 'SHLVL', 'OLDPWD'}, set(step) | {'PWD', '_'})
        source = inspect.getsource(release.run_at)
        self.assertIn('release_timeout_minutes', source)
        for no in ('_wrapper', 'servers', 'setup_cmd'):
            self.assertNotIn(no, source)  # no container wrapper, no test servers, no set-up command of the project
        self.assertEqual(inspect.signature(release.run_at).parameters['setup'].default, '')
        self.assertIn('release_env', inspect.getsource(release.step_env))  # the secrets of that environment's services
        self.assertTrue(callable(services.release_env))
        said = ' '.join(TEXT.split())
        self.assertIn('with no set-up command, no container wrapper and no test servers', said)
        self.assertIn('a retry runs exactly like the first run', said)

    def test_set_ups_proof_runs_the_grades_command_without_a_wrapper_or_the_grades_home_folder(self):
        from sfk import gates

        self.assertIn('run_cmd', inspect.getsource(gates._run_tests))  # as the grade runs a command
        proof = inspect.getsource(gates.prove_gate) + inspect.getsource(gates._prove)
        for kept in (
            'servers.up',
            'gate_servers',
            'grade_setup_cmd',
            'fast_check_cmd',
            "gate['setup_cmd']",
            'timeout',
        ):
            self.assertIn(kept, proof)
        self.assertNotIn('agent_servers', proof)  # no grade starts them, so the proof does not
        self.assertNotIn('_wrapper', proof)
        self.assertNotIn('_home', proof)
        from sfk import gateprofile

        grade = (
            inspect.getsource(gateprofile.serving)
            + inspect.getsource(gateprofile.run_set)
            + inspect.getsource(mergejob.grade)
        )
        self.assertIn('gate_servers', grade)
        self.assertNotIn('agent_servers', grade)  # neither the grade nor the proof starts them, and the page says so
        self.assertEqual(mergejob.graded_env({}, {'A': '1'}), {'A': '1'})  # no home folder of its own without `_home`
        self.assertEqual(mergejob.graded_env({'_home': '/h'}, {'A': '1'}), {'A': '1', 'HOME': '/h'})
        said = ' '.join(TEXT.split())
        self.assertIn('never those of `agent_servers`, which the grade does not start', said)
        self.assertIn('It does not use a container wrapper', said)
        self.assertIn("nor the grade's own home folder", said)


class TheFormatterRunsFromTheProjectsRoot(unittest.TestCase):
    def test_the_formatter_is_run_with_the_projects_root_as_its_working_folder(self):
        from planning import formatting

        self.assertIn('cwd=str(root)', inspect.getsource(formatting.format_files))
        self.assertIn("It runs from the project's root", ' '.join(TEXT.split()))


class MapTaskLinesIsSaidAsTheLargeProjectsPageSaysIt(unittest.TestCase):
    def test_one_measured_figure_on_both_pages(self):
        said = ' '.join(TEXT.split())
        large = ' '.join((ROOT / 'docs' / 'LARGE-PROJECTS.md').read_text().split())
        self.assertEqual(DEFAULTS['map_task_lines'], 20000)
        for page in (said, large):
            self.assertIn('about one real unit of work in fifteen', page)
            self.assertIn('nearly every whole subsystem', page)
        self.assertNotIn('nineteen', said)


class LocalOriginSaysWhereAPushGoes(unittest.TestCase):
    def test_no_setting_has_two_rows(self):
        keys = re.findall(r'^\| `([a-z_0-9]+)` \|', TEXT, re.M)
        self.assertEqual([k for k in set(keys) if keys.count(k) > 1], [])

    def test_the_row_is_held_to_what_a_push_and_doctor_do(self):
        import subprocess
        import tempfile

        from reporting import gitfolder

        said = ' '.join(TEXT.split())
        self.assertIs(DEFAULTS['local_origin'], False)
        self.assertIn('| `local_origin` | `false` | yes/no |', said)
        self.assertNotIn('local_origin', mergejob.RULE_KEYS)  # so the row does not say "from main"
        self.assertIn('every push goes to `https://github.com/<repo>.git`', said)
        self.assertIn('https://github.com/%s.git', inspect.getsource(common.origin_address))
        with tempfile.TemporaryDirectory() as tmp:
            git = ['git', '-C', tmp]
            subprocess.run(git + ['init', '-q'], check=True)
            subprocess.run(git + ['remote', 'add', 'origin', 'https://github.com/x/y.git'], check=True)
            subprocess.run(
                git + ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'm'],
                check=True,
            )
            Path(tmp, '.factory').mkdir()
            Path(tmp, '.factory', 'config.json').write_text('{"repo": "x/y", "local_origin": true}')
            subprocess.run(git + ['add', '-f', '.factory/config.json'], check=True)
            subprocess.run(git + ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'c'], check=True)
            subprocess.run(git + ['update-ref', 'refs/remotes/origin/main', 'HEAD'], check=True)  # main's settings
            recorded = Path(tmp, common.ORIGIN)
            recorded.parent.mkdir(parents=True, exist_ok=True)
            recorded.write_text('/somewhere/else')
            cfg = {'repo': 'x/y', 'local_origin': True}
            # the local file says the project is on GitHub, main says it is not: main's word is the one a push takes
            pushed = common.push_to(tmp, dict(cfg, local_origin=False), 'HEAD', 'b')
            self.assertEqual(pushed.returncode, 126)
            self.assertIn('nothing was pushed', pushed.stderr)  # origin differs from the record: refused
            self.assertIn('refuses with "nothing was pushed" when origin is a different one', said)
            self.assertIn('never from the local file', said)
            self.assertIn("'refs/remotes/origin/%s:%s'", inspect.getsource(common.origin_address))
            lines = gitfolder.notes(tmp, env={}, cfg=cfg)
            self.assertTrue(any('local_origin is on, but this origin is on GitHub' in x for x in lines), lines)
            self.assertFalse(any('local_origin' in x for x in gitfolder.notes(tmp, env={}, cfg={'repo': 'x/y'})))
        self.assertIn('`doctor` says one line when it is on, `repo` is set and the origin is on GitHub', said)


class TheGradeWrapperEntryIsDoctorsWords(unittest.TestCase):
    def test_what_doctor_says_of_a_wrapper(self):
        from reporting import gitfolder

        said = ' '.join(TEXT.split())
        plain = gitfolder.wrapper_lines('["docker", "run", "-v", "{work}:{work}", "img"]', '/proj')
        self.assertTrue(plain[0].startswith('note    FACTORY_GRADE_WRAPPER: the kit reads its text here'), plain)
        self.assertIn('not yet run through a real container tool', plain[0])
        self.assertEqual(len(plain), 2)  # and the second note: a container run with no user named
        self.assertIn('does not say which user the container runs as', plain[1])
        self.assertFalse(any(x.startswith('ok') for x in plain))
        for text, why in (
            ('["docker", "run", "-v", "/:/h", "img"]', 'wider than the work folder'),
            ('["docker", "run", "--privileged", "img"]', 'privileged mode'),
            ('["docker", "run", "--cap-add", "ALL", "img"]', 'added capabilities'),
            ('["docker", "run", "--pid", "host", "img"]', "the host's own namespace"),
            ('["docker", "run", "--device", "/dev/x", "img"]', 'a host device'),
            ('["docker", "run", "-e", "DOCKER_HOST=unix:///x.sock", "img"]', 'a container socket'),
            ('["docker", "run", "--volumes-from", "c", "img"]', 'the volumes of another container'),
            ('["docker", "run", "--user", "root", "img"]', 'the user root'),
        ):
            self.assertIn(why, gitfolder.wrapper_lines(text, '/proj')[0], text)
        for words in (
            'it never says `ok` for the text',
            'a `note` that the text is what it read',
            'a `PROBLEM` when the text shows a mount wider than `{work}`',
            "privileged mode, added capabilities, the host's own namespace, a host device, a container socket, "
            'the volumes of another container or the root user',
            'A container run (`docker`, `podman`, `nerdctl`) with no user named gets a `note`',
        ):
            self.assertIn(words, said)
        self.assertEqual(gitfolder.TOOLS, ('docker', 'podman', 'nerdctl'))
        self.assertEqual(gitfolder.wrapper_lines('', '/proj'), [])


if __name__ == '__main__':
    unittest.main()
