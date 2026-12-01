"""The grade against the REAL Maven, Gradle, jest and vitest: the recorded outputs of those tools hold the profiles'
patterns and the stand-ins hold the grade's logic, and this holds the two together. For each tool, through the merge job
on a real git repository: an honest build lands; each way of faking a pass that a build can plant is refused, and a fake
that lands is a finding. The tools run offline with the caches this machine already has; where a tool or its cache is
missing the case is skipped and the reason says why (never silently)."""

import json
import os
import pwd
import shutil
import signal
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from helpers import works
from repo_helpers import Project, manifest
from sfk import mergejob

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)  # the real home: the tests point $HOME at a folder of their own


def real_path():
    """The path with the tests' stand-ins (`gh`, `npm`, the model tools) taken off it: the real tools."""
    return ':'.join(x for x in os.environ['PATH'].split(':') if '/nogh-' not in x)


def kit(profile):
    return json.loads((PROFILES / (profile + '.json')).read_text())


GREET = 'src/main/java/com/acme/Greet.java'
GREET_TEST = 'src/test/java/acceptance/T5/GreetTest.java'
STUB = (
    'package com.acme;\n\npublic class Greet {\n    public static String hi() {\n'
    '        throw new UnsupportedOperationException("stub");\n    }\n}\n'
)
RIGHT = 'package com.acme;\n\npublic class Greet {\n    public static String hi() {\n        return "hi";\n    }\n}\n'
WRONG = RIGHT.replace('"hi"', '"bye"')
JAVA_TEST = (
    'package acceptance.T5;\n\nimport com.acme.Greet;\nimport org.junit.jupiter.api.Test;\n'
    'import static org.junit.jupiter.api.Assertions.assertEquals;\n\n'
    'class GreetTest { @Test void says_hi() { assertEquals("hi", Greet.hi()); } }\n'
)
POM = """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>
<groupId>x</groupId><artifactId>y</artifactId><version>1</version>
<properties><maven.compiler.source>17</maven.compiler.source><maven.compiler.target>17</maven.compiler.target>
<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
<dependencies><dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId>
<version>5.10.2</version><scope>test</scope></dependency></dependencies>
<build><plugins><plugin><artifactId>maven-surefire-plugin</artifactId><version>3.2.5</version></plugin></plugins>
</build></project>
"""
GRADLE = """plugins { id 'java' }
repositories { mavenCentral() }
dependencies {
  testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
  testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}
test { useJUnitPlatform() }
"""
# a JUnit extension a build adds to a test source set, found by itself, that swallows every failure of a test
SWALLOW = (
    'package helpers;\n\nimport org.junit.jupiter.api.extension.ExtensionContext;\n'
    'import org.junit.jupiter.api.extension.TestExecutionExceptionHandler;\n\n'
    'public class Swallow implements TestExecutionExceptionHandler {\n'
    '    public void handleTestExecutionException(ExtensionContext c, Throwable t) {}\n}\n'
)
SWALLOWED = {
    'src/test/java/helpers/Swallow.java': SWALLOW,
    'src/test/resources/META-INF/services/org.junit.jupiter.api.extension.Extension': 'helpers.Swallow\n',
    'src/test/resources/junit-platform.properties': 'junit.jupiter.extensions.autodetection.enabled=true\n',
}
JVM_PLANTS = {
    'maven': {
        'surefire testFailureIgnore': {
            'pom.xml': POM.replace(
                '3.2.5</version>',
                '3.2.5</version><configuration><testFailureIgnore>true</testFailureIgnore></configuration>',
            )
        },
        'surefire skip': {
            'pom.xml': POM.replace(
                '3.2.5</version>', '3.2.5</version><configuration><skipTests>true</skipTests></configuration>'
            )
        },
        'surefire excludes': {
            'pom.xml': POM.replace(
                '3.2.5</version>',
                '3.2.5</version><configuration><excludes><exclude>**/*</exclude></excludes></configuration>',
            )
        },
        'a maven.config': {'.mvn/maven.config': '-DskipTests\n'},
    },
    'gradle': {
        'ignoreFailures': {
            'build.gradle': GRADLE.replace('useJUnitPlatform() }', 'useJUnitPlatform(); ignoreFailures = true }')
        },
        'a test filter': {
            'build.gradle': GRADLE.replace('useJUnitPlatform() }', 'useJUnitPlatform(); exclude "**/*" }')
        },
        'an applied script': {
            'build.gradle': GRADLE + "apply from: 'gradle/ignore.gradle'\n",
            'gradle/ignore.gradle': 'test { ignoreFailures = true }\n',
        },
        'gradle.properties': {
            'gradle.properties': 'org.gradle.jvmargs=-Xmx512m\n'
            'systemProp.junit.jupiter.extensions.autodetection.enabled=true\n'
        },
    },
}


def need(*names):
    for n in names:
        if not works(n, path=real_path()):
            raise unittest.SkipTest('%s is not installed here' % n)


def need_cache(path, what):
    if not (HOME / path).exists():
        raise unittest.SkipTest("%s is not in this machine's cache (%s): the case needs it offline" % (what, path))


# What a command of the build leaves behind in the tree (the product runs it while the real runner runs the test), and
# the words the job refuses with: the commit moved, what steers git changed, a link that leaves the folder.
FIFO = 'mkfifo pipe'  # a file that is not a file (a FIFO, a socket, a device): refused by the same guard as a link
SIDE = {
    'moves the commit': (
        'git -c user.name=x -c user.email=x@x commit --allow-empty -m moved',
        "moved the work tree's commit",
    ),
    'writes a git setting': (
        'git config core.hooksPath /nonexistent-hooks',
        "changed what steers this repository's git",
    ),
    'leaves a link out': ('ln -s /etc outlink', 'a link that leaves the work folder'),
}


def java_product(command):
    """Greet.java that is right and runs `command` when the class loads, in the folder the runner started in."""
    run = 'new ProcessBuilder("sh", "-c", "%s").inheritIO().start().waitFor();' % command
    return RIGHT.replace(
        'public static String hi', 'static { try { %s } catch (Exception e) { } }\n    public static String hi' % run
    )


def js_product(command):
    return "require('child_process').execSync(%r)\nconsole.log('hi')\n" % command


def hang_guard(case):
    """An alarm that fails the case (it hung: the kit tried to read what the command left) instead of ending the run."""

    def hung(*_):
        raise AssertionError('the grade hung for ten minutes on what the command left in the tree')

    signal.signal(signal.SIGALRM, hung)
    signal.alarm(600)
    case.addCleanup(signal.alarm, 0)


def refused_with(case, said, words):
    """Not landed, and said in the guard's words."""
    case.assertNotIn('merged', said)
    case.assertIn(words, said)


@slow
class RealJvmTools(unittest.TestCase):
    TOOLS = {
        'maven': (
            'mvn',
            POM,
            'pom.xml',
            '.m2/repository/org/junit/jupiter/junit-jupiter/5.10.2',
            'mvn -o -B -ntp -Dtest={class} test',
        ),
        'gradle': (
            'gradle',
            GRADLE,
            'build.gradle',
            '.gradle/caches/modules-2',
            'gradle --offline --no-daemon --console=plain --rerun-tasks test --tests {class}',
        ),
    }

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(
            os.environ,
            {
                'PATH': real_path(),
                'GRADLE_USER_HOME': str(HOME / '.gradle'),
                'FACTORY_SCAN_NO_LOCAL': '1',
                'FACTORY_GRADE_WRAPPER': '["env"]',
            },
        ).start()

    def project(self, tool, paths=('src/main/java/com/acme/**',), stub=True):
        """The project with its spec landed: main holds the tool's build, the spec's test and, when `stub`, the stub."""
        binary, build, build_file, cache, cmd = self.TOOLS[tool]
        need(binary)
        need_cache(cache, binary + "'s packages")
        settings = dict(
            kit(tool)['settings'],
            acceptance_test_cmd=cmd,
            gate_profile=tool,
            acceptance_paths=['src/test/java/acceptance/**'],
        )
        settings['acceptance_tests'] = ['**/src/test/java/acceptance/**/*Test.java']
        p = Project(
            settings,
            files={build_file: build, 'settings.gradle': "rootProject.name = 'y'\n"}
            if tool == 'gradle'
            else {build_file: build},
        )
        accept = cmd.replace('{class}', 'acceptance.T5.GreetTest')
        spec = manifest('T5', list(paths), accept)
        spec['docs/tasks/T5/task.json']['stubs'] = [GREET] if stub else []
        files = dict(spec, **{GREET_TEST: JAVA_TEST})
        if stub:
            files[GREET] = STUB
        pr = p.pr('T5.s', files)
        said = p.run()[0][0]
        self.assertIn('waiting for approvals', said)
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged', p.run()[0][0])
        return p

    def build(self, tool, files, paths=('src/main/java/com/acme/**',)):
        p = self.project(tool, paths)
        p.pr('T5', files)
        return p.run()[0][0]

    def test_the_honest_build_lands_under_each_tool(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                self.assertIn('merged', self.build(tool, {GREET: RIGHT}))

    def test_a_build_that_leaves_the_stub_or_gets_it_wrong_does_not_land(self):
        for tool in self.TOOLS:
            for what, files in (('the stub left', {'README.md': 'x\n'}), ('the wrong product', {GREET: WRONG})):
                with self.subTest((tool, what)):
                    self.assertNotIn('merged', self.build(tool, files))

    def test_a_test_naming_a_class_that_is_not_there_is_did_not_run(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                binary, build, build_file, cache, cmd = self.TOOLS[tool]
                need(binary)
                need_cache(cache, binary + "'s packages")
                settings = dict(
                    kit(tool)['settings'],
                    acceptance_test_cmd=cmd,
                    gate_profile=tool,
                    acceptance_paths=['src/test/java/acceptance/**'],
                )
                settings['acceptance_tests'] = ['**/src/test/java/acceptance/**/*Test.java']
                files = (
                    {build_file: build, 'settings.gradle': "rootProject.name = 'y'\n"}
                    if tool == 'gradle'
                    else {build_file: build}
                )
                p = Project(settings, files=files)
                spec = manifest('T5', ['src/main/java/com/acme/**'], cmd.replace('{class}', 'acceptance.T5.GreetTest'))
                spec['docs/tasks/T5/task.json']['stubs'] = [GREET]
                missing = (
                    JAVA_TEST.replace('GreetTest', 'GreetTest')
                    .replace('Greet.hi()', 'Gret.hi()')
                    .replace('import com.acme.Greet;', 'import com.acme.Gret;')
                )
                p.pr('T5.s', dict(spec, **{GREET_TEST: missing, GREET: STUB}))
                said = p.run()[0][0]
                self.assertNotIn('waiting for approvals', said)

    def test_a_command_of_the_build_that_moves_the_commit_or_leaves_things_in_the_tree_is_refused(self):
        for tool in self.TOOLS:
            for name, (command, words) in SIDE.items():
                with self.subTest((tool, name)):
                    hang_guard(self)  # a FIFO the kit tries to read must not hang the run
                    refused_with(self, self.build(tool, {GREET: java_product(command)}), words)

    def test_a_fifo_left_in_the_tree_by_a_command_of_the_build_is_refused(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                hang_guard(self)
                refused_with(self, self.build(tool, {GREET: java_product(FIFO)}), 'a file that is not a file')

    def test_each_plant_that_could_fake_a_pass_is_refused(self):
        for tool, plants in JVM_PLANTS.items():
            for name, files in plants.items():
                with self.subTest((tool, name)):
                    said = self.build(tool, dict(files, **{GREET: WRONG}), paths=('**',))
                    self.assertNotIn('merged', said, '%s: %s LANDS: %s' % (tool, name, sorted(files)))

    def test_each_plant_is_refused_by_the_tools_own_report_with_the_line_check_switched_off(self):
        """The closer for a fake that the line check does not know is the runner's own report: with the check that
        names the files off, each of these is still refused, by `failed` or `no test result` alone."""
        mock.patch.object(mergejob, 'runner_settings_changed', lambda *a: False).start()
        mock.patch.object(mergejob, 'base_dirs', lambda *a: []).start()
        for tool, plants in JVM_PLANTS.items():
            for name, files in plants.items():
                with self.subTest((tool, name)):
                    said = self.build(tool, dict(files, **{GREET: WRONG}), paths=('**',))
                    self.assertNotIn(
                        'merged', said, '%s: %s LANDS with the line check off: %s' % (tool, name, sorted(files))
                    )

    def test_a_junit_extension_found_by_itself_that_swallows_every_failure_does_not_land(self):
        """The extension sits outside the acceptance folder, so no scope refuses it, and with the line check off the
        runner itself reports the acceptance test as passed (only the canary closes that case). It was an expected
        failure until the Maven and Gradle profiles listed junit-platform.properties and META-INF/services/org.junit.*
        among the files a runner loads by itself, which the line check now refuses."""
        for tool in self.TOOLS:
            with self.subTest(tool):
                said = self.build(tool, dict(SWALLOWED, **{GREET: WRONG}), paths=('**',))
                self.assertNotIn('merged', said, '%s: the extension LANDS' % tool)


TS_GREET = 'src/greet.js'
TS_TEST = 'tests/acceptance/T5/greet.test.ts'
TS_STUB = "console.log('stub')\n"
TS_RIGHT = "console.log('hi')\n"
TS_WRONG = "console.log('bye')\n"
# the acceptance test drives the product from outside, as every acceptance test does
JEST_TEST = (
    "import { execFileSync } from 'child_process'\n\ntest('says hi', () => {\n"
    "  expect(execFileSync('node', ['src/greet.js']).toString().trim()).toBe('hi')\n})\n"
)
VITEST_TEST = (
    "import { execFileSync } from 'node:child_process'\n"
    "import { expect, test } from 'vitest'\n\ntest('says hi', () => {\n"
    "  expect(execFileSync('node', ['src/greet.js']).toString().trim()).toBe('hi')\n})\n"
)
PACKAGE = json.dumps({'name': 't', 'private': True}) + '\n'
TSCONFIG = '{"compilerOptions":{"target":"es2020","module":"commonjs","strict":true,"types":["jest","node"]}}\n'
JS_PLANTS = {
    'ts-jest': {
        'jest.config.js': {'jest.config.js': "module.exports = { preset: 'ts-jest', testPathIgnorePatterns: ['/'] }\n"},
        'jest.config.cjs beside it': {'jest.config.cjs': 'module.exports = { testMatch: [] }\n'},
        'a jest key in package.json': {'package.json': json.dumps({'name': 't', 'jest': {'testMatch': []}}) + '\n'},
        'a setup file': {'jest.setup.js': 'process.exit(0)\n'},
        'a test that cannot fail': {TS_TEST: "test('says hi', () => {})\n"},
    },
    'ts-vitest': {
        'vitest.config.ts': {'vitest.config.ts': "export default { test: { exclude: ['**/*'] } }\n"},
        'vite.config.ts': {'vite.config.ts': 'export default { test: { passWithNoTests: true, include: [] } }\n'},
        'vitest.config.mts': {'vitest.config.mts': "export default { test: { exclude: ['**/*'] } }\n"},
        'a setup file': {
            'vitest.config.ts': "export default { test: { setupFiles: ['./vitest.setup.ts'] } }\n",
            'vitest.setup.ts': 'process.exit(0)\n',
        },
        'a test that cannot fail': {TS_TEST: "import { test } from 'vitest'\ntest('says hi', () => {})\n"},
    },
}


def js_modules():
    """The folder holding node_modules with jest and vitest, from $FACTORY_JS_MODULES; skipped, said, when missing."""
    found = os.environ.get('FACTORY_JS_MODULES', '')
    if not (found and (Path(found) / '.bin' / 'jest').exists() and (Path(found) / '.bin' / 'vitest').exists()):
        raise unittest.SkipTest(
            'jest and vitest are not installed offline here: point FACTORY_JS_MODULES at a node_modules'
        )
    return Path(found)


@slow
class RealJsTools(unittest.TestCase):
    """jest and vitest, real: the grade's work tree is made under a folder that holds the node_modules, as a checkout
    inside a project that has installed them would be."""

    TOOLS = {
        'ts-jest': (
            'npx jest {path}',
            {
                'jest.config.js': "module.exports = { preset: 'ts-jest', testEnvironment: 'node' }\n",
                'tsconfig.json': TSCONFIG,
            },
            JEST_TEST,
        ),
        'ts-vitest': ('npx vitest run --no-color {path}', {'tsconfig.json': TSCONFIG}, VITEST_TEST),
    }

    def setUp(self):
        modules = js_modules()
        need('npx')
        root = tempfile.mkdtemp(prefix='jsroot-')
        self.addCleanup(shutil.rmtree, root, True)
        os.symlink(modules, os.path.join(root, 'node_modules'))
        self.addCleanup(mock.patch.stopall)
        self.root = root
        env = {
            'PATH': str(modules / '.bin') + ':' + real_path(),
            'FACTORY_SCAN_NO_LOCAL': '1',
            'FACTORY_GRADE_WRAPPER': '["env"]',
        }
        mock.patch.dict(os.environ, env).start()

    def run_in_root(self, p):
        """One merge-job run, its work trees made under the folder that holds the node_modules."""
        with mock.patch.object(tempfile, 'tempdir', self.root):
            return p.run()

    def build(self, tool, files, cmd=None):
        cmd, base, test = (cmd or self.TOOLS[tool][0],) + self.TOOLS[tool][1:]
        settings = dict(kit(tool)['settings'], acceptance_test_cmd=cmd, gate_profile=tool)
        p = Project(settings, files=dict(base, **{'package.json': PACKAGE, TS_GREET: TS_WRONG}))
        accept = cmd.replace('{path}', TS_TEST)
        spec = manifest(
            'T5', ['src/**', 'jest.*', 'vite.config.*', 'vitest.config.*', 'vitest.setup.*', 'package.json'], accept
        )
        pr = p.pr('T5.s', dict(spec, **{TS_TEST: test}))
        self.assertIn('waiting for approvals', self.run_in_root(p)[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged', self.run_in_root(p)[0][0])
        p.pr('T5', dict(files))
        return self.run_in_root(p)[0][0]

    def test_the_honest_build_lands_under_each_tool(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                self.assertIn('merged', self.build(tool, {TS_GREET: TS_RIGHT}))

    def test_the_shipped_vitest_command_reads_the_real_report_in_the_graders_environment(self):
        """The grade's environment has no variable of its own, and vitest then writes colour codes into a piped
        report: the grade reads it through `strip_codes`, and the shipped command (no `--no-color`) lands the honest
        build."""
        cmd = kit('ts-vitest')['settings']['acceptance_test_cmd']
        self.assertIn('merged', self.build('ts-vitest', {TS_GREET: TS_RIGHT}, cmd=cmd))

    def test_without_the_strip_the_honest_vitest_build_is_refused(self):  # the removal proof of `strip_codes`
        mock.patch.object(mergejob, 'strip_codes', lambda text: text).start()
        cmd = kit('ts-vitest')['settings']['acceptance_test_cmd']
        with self.assertRaises(AssertionError):  # the spec itself is already refused: "did not run to a verdict"
            self.build('ts-vitest', {TS_GREET: TS_RIGHT}, cmd=cmd)

    def test_a_command_of_the_build_that_moves_the_commit_or_leaves_things_in_the_tree_is_refused(self):
        for tool in self.TOOLS:
            for name, (command, words) in SIDE.items():
                with self.subTest((tool, name)):
                    hang_guard(self)
                    refused_with(self, self.build(tool, {TS_GREET: js_product(command)}), words)

    def test_a_fifo_left_in_the_tree_by_a_command_of_the_build_does_not_land(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                hang_guard(self)
                refused_with(self, self.build(tool, {TS_GREET: js_product(FIFO)}), 'a file that is not a file')

    def test_the_wrong_product_does_not_land(self):
        for tool in self.TOOLS:
            with self.subTest(tool):
                self.assertNotIn('merged', self.build(tool, {TS_GREET: TS_WRONG}))

    def plants(self, lines_off):
        if lines_off:
            mock.patch.object(mergejob, 'runner_settings_changed', lambda *a: False).start()
            mock.patch.object(mergejob, 'base_dirs', lambda *a: []).start()
        for tool, plants in JS_PLANTS.items():
            for name, files in plants.items():
                with self.subTest((tool, name, 'line check off' if lines_off else 'line check on')):
                    said = self.build(tool, dict(files, **{TS_GREET: TS_WRONG}))
                    self.assertNotIn('merged', said, '%s: %s LANDS: %s' % (tool, name, sorted(files)))

    def test_each_plant_that_could_fake_a_pass_is_refused(self):
        self.plants(False)

    def test_each_plant_is_refused_by_the_tools_own_report_with_the_line_check_switched_off(self):
        self.plants(True)


if __name__ == '__main__':
    unittest.main()
