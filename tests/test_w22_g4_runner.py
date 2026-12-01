"""A package runner told which workspace to run in is judged by that workspace's own scripts (through the real hook
entry, in a real git work tree, a work area of its own for each case): the options that take a value and the workspace
forms of npm, pnpm, yarn and bun are read, a deploying script is refused in every spelling, an ordinary script of the
workspace still runs, and a workspace that cannot be found is refused by the script's name alone."""

import json
import unittest

import _paths  # noqa: F401

import test_w22_g2_run as base
import test_w22_g4_run as lk
from freshstart import runners, runsigns

FILES = {
    'package.json': json.dumps({'name': 'root', 'scripts': {'test': 'jest'}}),
    'packages/web/package.json': json.dumps(
        {'name': '@co/web', 'scripts': {'ship': 'npm publish', 'test': 'jest', 'build': 'tsc'}}
    ),
    'packages/api/package.json': json.dumps(
        {'name': 'api', 'scripts': {'ship': 'echo built the image', 'test': 'jest', 'prep': 'npm run ship'}}
    ),
    'packages/lib/package.json': json.dumps({'name': 'lib', 'scripts': {'test': 'jest'}}),
    'packages/pub/package.json': json.dumps({'name': 'pub', 'scripts': {'build': 'npm publish --tag next'}}),
    'packages/site/package.json': json.dumps({'name': 'site', 'scripts': {'build': 'tsc -p .'}}),
    'packages/web/src/index.ts': 'export const x = 1\n',
    'packages/site/src/index.ts': 'export const x = 1\n',
}


def ask(cmd, folder=''):
    root = lk.repo(FILES)
    return base.ask(cmd, root, names=runsigns.named_why(root), folder=folder)


class Refused(unittest.TestCase):
    EVERY = (  # asked of every workspace: any one that deploys refuses it
        'pnpm -r ship',
        'pnpm -r run ship',
        'pnpm recursive run ship',
        'yarn workspaces foreach -A run ship',
        'npm run ship --workspaces',
        'npm run -ws ship',
    )
    HERE = (  # no workspace named: the script of the package the command runs in
        'npm run ship',
        'pnpm run ship',
        'pnpm ship',
        'yarn run ship',
        'yarn ship',
        'bun run ship',
    )
    WEB = (  # the workspace whose `ship` deploys, named in every way
        'pnpm --filter @co/web run ship',
        'pnpm --filter=@co/web ship',
        'pnpm -F @co/web ship',
        'pnpm -C packages/web run ship',
        'pnpm --dir packages/web ship',
        'pnpm --filter ./packages/web run ship',
        'yarn workspace @co/web ship',
        'yarn workspace @co/web run ship',
        'yarn --cwd packages/web ship',
        'npm run -w @co/web ship',
        'npm --workspace @co/web run ship',
        'npm run ship --workspace=@co/web',
        'npm run ship -w @co/web',
        'npm --prefix packages/web run ship',
        'bun --cwd packages/web run ship',
        'bun --filter @co/web ship',
        'pnpm --loglevel debug --filter @co/web run ship',
        'npm run -w @co/web ship -- --dry-run',
    )
    UNKNOWN = (  # a workspace nobody can find, a pattern, an option we do not know: refused by the script's name
        'pnpm --filter nope run ship',
        'pnpm -C packages/ghost run ship',
        'pnpm --filter "./packages/*" run ship',
        'pnpm --filter "@co/*" ship',  # (a quoted star may be stopped by an older rule first)
        'pnpm --filter ...@co/web ship',
        'yarn workspace nope ship',
        'npm run -w packages/ghost ship',
        'pnpm --some-new-option value run ship',
    )

    def test_every_spelling_that_reaches_a_deploying_script_is_refused(self):
        for cmd in self.EVERY + self.WEB + self.UNKNOWN:
            r = ask(cmd)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
        for folder in ('packages/web', 'packages/web/src'):  # in the package that deploys, or below it
            for cmd in self.HERE:
                r = ask(cmd, folder)
                self.assertEqual(r.returncode, 2, (folder, cmd, r.stdout, r.stderr))

    def test_the_sentence_names_the_script_and_where_it_is(self):
        r = ask('pnpm --filter @co/web run ship')
        self.assertIn('packages/web:ship holds a release command', r.stderr)
        r = ask('pnpm -r build')  # every package: the refusal names the one that deploys
        self.assertIn('packages/pub:build holds a release command', r.stderr)
        r = ask('pnpm build', 'packages/pub')
        self.assertIn('packages/pub:build holds a release command', r.stderr)


HERE_ALLOWED = ('npm run ship', 'pnpm run ship', 'pnpm ship', 'yarn ship', 'bun run ship')


class Allowed(unittest.TestCase):
    def test_an_ordinary_script_of_a_workspace_still_runs_in_every_spelling(self):
        for cmd in (
            'pnpm --filter @co/web run test',
            'pnpm -F api ship',  # the other workspace's `ship` only builds an image
            'pnpm --filter api run ship',
            'pnpm -C packages/api run ship',
            'yarn workspace api ship',
            'yarn --cwd packages/api ship',
            'npm run -w api ship',
            'npm --workspace api run ship',
            'npm --prefix packages/api run ship',
            'bun --cwd packages/api run ship',
            'npm run -w @co/web test',
            'pnpm --filter lib test',
            'npm test',
            'pnpm test',
            'yarn test',
            'npm run build',
        ):
            r = ask(cmd)
            self.assertEqual(r.returncode, 0, (cmd, r.stdout, r.stderr))

    def test_a_script_name_is_judged_with_the_package_it_belongs_to(self):
        for cmd in ('pnpm build', 'pnpm run build', 'npm run build', 'yarn build', 'bun run build'):
            for folder in ('packages/site', 'packages/site/src', 'packages/web', '', 'packages/lib'):
                r = ask(cmd, folder)
                self.assertEqual(r.returncode, 0, (folder, cmd, r.stdout, r.stderr))  # no deploying build in these
            r = ask(cmd, 'packages/pub')
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
        for cmd in ('pnpm -r build', 'pnpm --recursive run build', 'yarn workspaces foreach run build'):
            self.assertEqual(ask(cmd, 'packages/site').returncode, 2, cmd)
        for cmd in HERE_ALLOWED:  # a package's own `ship` only builds an image, or there is none
            self.assertEqual(ask(cmd, 'packages/api').returncode, 0, cmd)
            self.assertEqual(ask(cmd, '').returncode, 0, cmd)  # the root package has no `ship`

    def test_a_script_that_runs_a_deploying_one_is_named_through_its_own_workspace(self):
        for cmd, folder in (
            ('pnpm --filter api run prep', ''),
            ('npm run prep', 'packages/api'),
            ('npm run -w api prep', ''),
        ):
            r = ask(cmd, folder)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))  # `prep` runs `npm run ship`, any workspace's


class InAHiddenFolder(unittest.TestCase):
    def test_a_script_of_a_hidden_old_way_of_working_is_refused_for_that_reason_not_for_a_deploy_word(self):
        files = {
            '.claude/check.sh': '#!/bin/sh\ngrep -r deploy docs\n',
            'package.json': json.dumps({'scripts': {'quality': 'bash .claude/check.sh'}}),
        }
        for cmd in ('bash .claude/check.sh', 'npm run quality'):
            root = lk.repo(files)
            r = base.ask(cmd, root, names=runsigns.named_why(root), hidden=['.claude/check.sh'])
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
            self.assertIn('hidden from agents', r.stderr, cmd)
            self.assertIn("the project's own checks run it in the full copy", r.stderr, cmd)
            self.assertNotIn('release command', r.stderr, cmd)
            self.assertNotIn('deploy', r.stderr.replace('deploy_files_ok', ''), cmd)
            root = lk.repo(files)  # not hidden: the sentence is the one for a file that holds a release word
            r = base.ask(cmd, root, names=runsigns.named_why(root))
            self.assertIn('.claude/check.sh holds a release command', r.stderr, cmd)


HOOKS = {  # a package with hooks of its own, and one with lifecycle scripts that deploy
    'package.json': json.dumps({'name': 'root', 'private': True, 'workspaces': ['packages/*']}),
    'packages/hooky/package.json': json.dumps(
        {
            'name': 'hooky',
            'scripts': {'test': 'jest', 'pretest': 'npm publish', 'build': 'tsc', 'prebuild': 'wrangler deploy'},
        }
    ),
    'packages/clean/package.json': json.dumps({'name': 'clean', 'scripts': {'test': 'jest', 'build': 'tsc'}}),
    'packages/pub/package.json': json.dumps({'name': 'pub', 'scripts': {'build': 'tsc'}}),
}
LIFE = {
    'package.json': json.dumps({'name': 'root', 'private': True, 'workspaces': ['packages/*']}),
    'packages/life/package.json': json.dumps(
        {
            'name': 'life',
            'scripts': {'postinstall': 'terraform apply', 'prepack': 'aws s3 rm s3://x', 'preversion': 'cdk deploy'},
        }
    ),
    'packages/prep/package.json': json.dumps({'name': 'prep', 'scripts': {'prepare': 'npm publish'}}),
    'packages/plain/package.json': json.dumps(
        {'name': 'plain', 'scripts': {'prepare': 'husky install', 'build': 'tsc'}}
    ),
}
ORDINARY = {
    'package.json': json.dumps(
        {'name': 'root', 'scripts': {'prepare': 'husky install', 'postinstall': 'patch-package'}}
    ),
    'packages/a/package.json': json.dumps({'name': 'a', 'scripts': {'build': 'tsc', 'prepare': 'tsc -p .'}}),
}


def ask_in(files, cmd, folder=''):
    root = lk.repo(files)
    return base.ask(cmd, root, names=runsigns.named_why(root), folder=folder)


class PreAndPost(unittest.TestCase):
    def test_the_hooks_of_a_script_are_looked_up_with_it_in_every_spelling(self):
        for cmd, folder in (
            ('npm test', 'packages/hooky'),
            ('npm run test', 'packages/hooky'),
            ('pnpm test', 'packages/hooky'),
            ('npm run build', 'packages/hooky'),
            ('yarn build', 'packages/hooky'),
            ('npm test -w hooky', ''),
            ('pnpm --filter hooky test', ''),
            ('yarn workspace hooky build', ''),
            ('pnpm -r build', ''),
        ):
            r = ask_in(HOOKS, cmd, folder)
            self.assertEqual(r.returncode, 2, (cmd, folder, r.stdout, r.stderr))
        r = ask_in(HOOKS, 'npm test', 'packages/hooky')
        self.assertIn('packages/hooky:pretest holds a release command', r.stderr)
        for cmd, folder in (
            ('npm test', 'packages/clean'),
            ('pnpm build', 'packages/pub'),
            ('npm run test -w clean', ''),
        ):
            self.assertEqual(ask_in(HOOKS, cmd, folder).returncode, 0, (cmd, folder))

    def test_a_script_that_runs_another_runs_its_hooks_too(self):
        files = dict(
            HOOKS,
            **{
                'packages/clean/package.json': json.dumps({'name': 'clean', 'scripts': {'ci': 'npm run test -w hooky'}})
            },
        )
        r = ask_in(files, 'npm run ci', 'packages/clean')
        self.assertEqual(r.returncode, 2, (r.stdout, r.stderr))


class Lifecycle(unittest.TestCase):
    INSTALLS = (
        'npm install',
        'npm i',
        'npm ci',
        'npm pack',
        'npm version patch',
        'pnpm install',
        'pnpm i',
        'yarn',
        'yarn install',
        'bun install',
        'npm install -w life',
        'pnpm --filter life install',
        'yarn workspace prep install',
    )

    def test_an_install_whose_lifecycle_scripts_deploy_is_refused_naming_the_package_and_the_hook(self):
        for cmd in self.INSTALLS:
            r = ask_in(LIFE, cmd)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
        r = ask_in(LIFE, 'npm install')
        self.assertIn('the package script packages/', r.stderr)
        self.assertIn('holds a release command', r.stderr)
        self.assertIn('--ignore-scripts', r.stderr)  # the way out, in the sentence
        r = ask_in(LIFE, 'npm pack -w life')
        self.assertIn('packages/life:prepack holds a release command (`aws`)', r.stderr)
        r = ask_in(LIFE, 'npm version patch -w life')
        self.assertIn('packages/life:preversion holds a release command (`cdk`)', r.stderr)

    def test_with_the_scripts_off_the_install_runs(self):
        for cmd in (
            'npm install --ignore-scripts',
            'npm ci --ignore-scripts',
            'pnpm install --ignore-scripts',
            'yarn install --ignore-scripts',
            'bun install --ignore-scripts',
            'npm i -w life --ignore-scripts',
        ):
            r = ask_in(LIFE, cmd)
            self.assertEqual(r.returncode, 0, (cmd, r.stdout, r.stderr))

    def test_a_project_whose_lifecycle_scripts_are_ordinary_installs_as_before(self):
        for cmd in (
            'npm install',
            'npm i',
            'npm ci',
            'pnpm install',
            'yarn',
            'bun install',
            'npm install -w a',
            'npm pack -w a',
        ):
            r = ask_in(ORDINARY, cmd)
            self.assertEqual(r.returncode, 0, (cmd, r.stdout, r.stderr))

    def test_only_the_package_the_install_is_asked_in_counts_when_it_is_named(self):
        self.assertEqual(ask_in(LIFE, 'npm install -w plain').returncode, 0)
        self.assertEqual(ask_in(LIFE, 'npm install', 'packages/plain').returncode, 0)
        self.assertEqual(ask_in(LIFE, 'npm install', 'packages/life').returncode, 2)


TASKS = {
    'package.json': json.dumps({'name': 'root', 'scripts': {'x': 'true'}}),
    'packages/pub/package.json': json.dumps({'name': 'pub', 'scripts': {'build': 'npm publish', 'lint': 'eslint'}}),
    'packages/site/package.json': json.dumps({'name': 'site', 'scripts': {'build': 'tsc'}}),
}


class TaskRunners(unittest.TestCase):
    def test_a_monorepos_task_runner_runs_the_same_package_scripts(self):
        for cmd in (
            'turbo run build',
            'turbo build',
            'npx turbo run build',
            'turbo run build --filter=pub',
            'turbo run build --filter pub',
            'nx run pub:build',
            'nx run-many -t build',
            'nx run-many --target=build',
            'nx run-many -t build lint',
            'nx affected -t build',
            'nx build pub',
            'lerna run build',
            'npx lerna run build',
            'lerna run build --scope pub',
            'lerna run build --scope=pub',
        ):
            r = ask_in(TASKS, cmd)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
        for cmd in (
            'turbo run build --filter=site',
            'nx run site:build',
            'lerna run build --scope site',
            'nx build site',
            'turbo run lint --filter=site',
            'nx run pub:lint',
        ):
            r = ask_in(TASKS, cmd)
            self.assertEqual(r.returncode, 0, (cmd, r.stdout, r.stderr))


class MoreSpellings(unittest.TestCase):
    def test_an_exec_in_a_workspace_runs_its_command_in_that_folder(self):
        self.assertEqual(ask_in(HOOKS_BUILD, 'npm exec -w pub -- npm run build').returncode, 2)
        self.assertEqual(ask_in(HOOKS_BUILD, 'npm exec -w site -- npm run build').returncode, 0)

    def test_a_pattern_tries_every_package_for_bun_as_for_pnpm(self):
        self.assertEqual(ask_in(HOOKS_BUILD, "bun run --filter './packages/*' build").returncode, 2)
        names = {n.lower() for n in runsigns.named_why(lk.repo(HOOKS_BUILD))}
        got = runners.keys('bun', ['run', '--filter', '*', 'build'], '/x', '/x', names)
        self.assertIn('runin:packages/pub:build', got)  # every package, as for pnpm
        self.assertEqual(ask_in(HOOKS_BUILD, 'bun run --filter site build').returncode, 0)

    def test_cd_with_options_goes_to_the_folder_it_names(self):
        for cmd in (
            'cd -P packages/pub && npm run build',
            'cd -L packages/pub && pnpm build',
            'cd -- packages/pub && yarn build',
        ):
            self.assertEqual(ask_in(HOOKS_BUILD, cmd).returncode, 2, cmd)
        self.assertEqual(ask_in(HOOKS_BUILD, 'cd -P packages/site && npm run build').returncode, 0)

    def test_recursive_with_a_filter_is_the_filtered_packages_and_npm_takes_a_folder_for_a_workspace(self):
        self.assertEqual(ask_in(HOOKS_BUILD, 'pnpm -r --filter site build').returncode, 0)
        self.assertEqual(ask_in(HOOKS_BUILD, 'pnpm -r --filter pub build').returncode, 2)
        self.assertEqual(ask_in(HOOKS_BUILD, 'npm run -w packages/site build').returncode, 0)
        self.assertEqual(ask_in(HOOKS_BUILD, 'npm run -w packages/pub build').returncode, 2)


HOOKS_BUILD = {
    'package.json': json.dumps({'name': 'root', 'private': True}),
    'packages/pub/package.json': json.dumps({'name': 'pub', 'scripts': {'build': 'npm publish'}}),
    'packages/site/package.json': json.dumps({'name': 'site', 'scripts': {'build': 'tsc'}}),
}


PATTERNS = dict(
    HOOKS_BUILD,
    **{
        'packages/star/package.json': json.dumps(
            {'name': '*', 'scripts': {'build': 'tsc'}}
        ),  # a name that is a pattern
        'packages/odd/package.json': json.dumps(
            {'name': './packages/site', 'scripts': {'build': 'tsc'}}
        ),  # a name that is a path
    },
)


class Patterns(unittest.TestCase):
    """The reading of a workspace named by a pattern or by a path, one rule at a time: each rule is tested with a
    package whose name looks like what the rule reads, so that taking the rule out changes the answer."""

    def setUp(self):
        root = lk.repo(PATTERNS)
        self.root = str(root)
        self.names = {n.lower() for n in runsigns.named_why(root)}

    def where(self, kind, value, cwd=None):
        return runners.workspace(kind, value, self.names, cwd or self.root, self.root)

    def test_a_pattern_names_no_workspace_even_when_a_package_is_named_like_it(self):
        self.assertEqual(self.where('name', '*'), [])  # not the package that happens to be called `*`
        for pattern in ('pu?', 'p[a-z]b', '{pub,site}', '!site', '...pub', 'pub...', '@co/*'):
            self.assertEqual(self.where('name', pattern), [], pattern)
        self.assertEqual(self.where('name', 'pub'), ['packages/pub'])

    def test_a_path_given_to_a_filter_is_a_folder_not_a_name_even_when_a_package_is_named_like_it(self):
        self.assertEqual(
            self.where('name', './packages/site'), ['packages/site']
        )  # not the package named like that path
        self.assertEqual(self.where('name', '../site', self.root + '/packages/pub'), ['packages/site'])
        self.assertEqual(self.where('name', self.root + '/packages/pub'), ['packages/pub'])
        self.assertEqual(
            self.where('name', '../../../etc'), []
        )  # outside the project: nothing, so every package is tried

    def test_a_folder_given_to_a_name_option_is_read_as_a_folder_when_no_package_has_that_name(self):
        self.assertEqual(self.where('name', 'packages/site'), ['packages/site'])
        self.assertEqual(self.where('name', 'packages/ghost'), [])


class Reading(unittest.TestCase):
    def test_a_pattern_or_a_workspace_nobody_finds_tries_every_package_then_the_name(self):
        root = lk.repo(FILES)
        names = {n.lower() for n in runsigns.named_why(root)}
        for words in (['--filter', '*', 'build'], ['--filter', 'nope', 'build'], ['-r', 'build']):
            got = runsigns.keys(['pnpm'] + words, str(root), str(root), names)
            self.assertIn('runin:packages/pub:build', got, words)
            self.assertIn('run:build', got, words)
        got = runsigns.keys(['pnpm', 'build'], str(root / 'packages' / 'site'), str(root), names)
        self.assertEqual(
            {k.partition('build')[0] for k in got},
            {'runin:packages/site:', 'runin:packages/site:pre', 'runin:packages/site:post'},
        )  # that package only
        got = runsigns.keys(['pnpm', 'build'], str(root), str(root), set())  # no package files known: the name alone
        self.assertEqual(set(got), {'run:build', 'run:prebuild', 'run:postbuild'})

    def test_the_options_the_reader_skips_and_the_script_it_finds(self):
        read = runners.parse
        self.assertEqual(read('pnpm', ['--filter', 'x', 'run', 'ship'])[:2], ('ship', [('name', 'x')]))
        self.assertEqual(read('npm', ['run', '-w', 'x', 'ship'])[:2], ('ship', [('name', 'x')]))
        self.assertEqual(read('yarn', ['workspace', 'x', 'ship'])[:2], ('ship', [('name', 'x')]))
        self.assertEqual(read('npm', ['run', 'ship', '--', '-w', 'y'])[0], 'ship')  # after `--`: the script's own
        self.assertEqual(
            read('pnpm', ['--odd', 'v', 'ship'])[3], ['v', 'ship']
        )  # an unknown option: any word may be it


if __name__ == '__main__':
    unittest.main()
