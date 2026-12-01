"""Record what each test tool really prints, for the files `profiles/fixtures/<profile>/<case>.txt`.

    python3 tests/record_profile_outputs.py [profile ...]

Each tool is run on a tiny real project (`PROJECTS`) in four ways, and what it printed is written with a first line
that says the tool, its version and the day. Run it where the tool is installed (and, for the ones that fetch
packages, where the network allows it); a profile whose tool is missing is skipped and its fixtures stay as they are.
A fixture that was written by hand and not recorded says so on its first line (docs/REAL-RUN.md, item 40).
The four cases are what the kit must tell apart by reading the output:

    passed  the test ran and passed
    failed  the test ran and failed by running
    broken  the test could not start: its import did not resolve, or it did not compile
    empty   the command named no test that exists

`tests/test_profile_fixtures.py` reads the files, so a tool whose wording changes shows there."""

import datetime
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))  # not `_paths`: it points $HOME at a folder
from sfk.common import clean_env, strip_codes  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'profiles' / 'fixtures'
CASES = ('passed', 'failed', 'broken', 'empty')
EXTRA = {
    'maven': ('failed-stub',),
    'gradle': ('failed-stub',),
    'shell': ('broken-bash', 'empty-bash'),
    'sbt': ('passed-specs2', 'failed-specs2', 'failed-multimodule', 'passed-multimodule'),
}  # the same test against the spec's stub
RAW = {
    'ts-vitest': ('passed', 'failed')
}  # also kept with the colour codes the tool wrote, as the grade first receives them
# What reaches the network (a proxy, a trust store) is the one thing of this machine's a graded run keeps: nothing of
# it changes how a tool writes its report. sbt fetches its packages one download at a time (a package site answers
# 429 to parallel ones), which `COURSIER_PARALLEL_DOWNLOAD_COUNT` says.
NETWORK = (
    'JAVA_TOOL_OPTIONS',
    '_JAVA_OPTIONS',
    'JAVA_HOME',
    'HTTPS_PROXY',
    'HTTP_PROXY',
    'NO_PROXY',
    'https_proxy',
    'http_proxy',
    'no_proxy',
    'SSL_CERT_FILE',
    'NODE_EXTRA_CA_CERTS',
    'REQUESTS_CA_BUNDLE',
)
# A run that could not fetch what it needs shows the tool's failure to fetch, not what the tool says about a test: it
# is never written as a fixture (the file stays as it was), is tried once more after a pause, and ends the recorder
# with a non-zero status when it still fails.
NOT_FETCHED = re.compile(r'ResolveException|download error|response code: 429|Could not resolve|Could not transfer')
PAUSE = 60
NOISE = re.compile(r'^(Picked up |_JAVA_OPTIONS|JAVA_TOOL_OPTIONS)')

MAVEN_POM = """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>
<groupId>x</groupId><artifactId>y</artifactId><version>1</version>
<properties><maven.compiler.source>17</maven.compiler.source><maven.compiler.target>17</maven.compiler.target>
<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
<dependencies><dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId>
<version>5.10.2</version><scope>test</scope></dependency></dependencies>
<build><plugins><plugin><artifactId>maven-surefire-plugin</artifactId><version>3.2.5</version></plugin></plugins>
</build></project>
"""
GRADLE_BUILD = """plugins { id 'java' }
repositories { mavenCentral() }
dependencies {
  testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
  testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}
test { useJUnitPlatform() }
"""
JAVA_STUB = (  # what the spec lands for a test of code that does not exist: its signature and one failing statement
    'package com.acme;\npublic class Greet {\n    public static String hi() {\n'
    '        throw new UnsupportedOperationException("stub");\n    }\n}\n'
)
JAVA_MAIN = 'package com.acme;\npublic class Greet { public static String hi() { return "%s"; } }\n'
JAVA_TEST = """package acceptance.T5;
import com.acme.Greet;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
class GreetTest { @Test void says_hi() { assertEquals("hi", Greet.hi()); } }
"""
TS_TEST = """import { describe, it, expect } from '%s'
import { hi } from '../../../src/greet'
describe('greet', () => { it('says hi', () => { expect(hi()).toBe('hi') }) })
"""
TS_EMPTY = "import { describe } from '%s'\ndescribe('greet', () => {})\n"
SBT_BUILD = 'scalaVersion := "2.13.14"\nlibraryDependencies += "org.scalatest" %% "scalatest" % "3.2.18" % Test\n'
SPECS2_BUILD = 'scalaVersion := "2.13.14"\nlibraryDependencies += "org.specs2" %% "specs2-core" % "4.20.5" % Test\n'
SPECS2_TEST = (
    'package acceptance.T5\nimport com.acme.Greet\nimport org.specs2.mutable.Specification\n'
    'class GreetSpec extends Specification { "says hi" >> { Greet.hi must_== "hi" } }\n'
)
# a root build of two modules that it aggregates: the test is in `api`, `core` holds none that matches
MULTI_BUILD = (
    'ThisBuild / scalaVersion := "2.13.14"\n'
    'ThisBuild / libraryDependencies += "org.scalatest" %% "scalatest" % "3.2.18" % Test\n'
    'lazy val core = project in file("core")\nlazy val api = (project in file("api")).dependsOn(core)\n'
    'lazy val root = (project in file(".")).aggregate(core, api)\n'
)
SCALA_TEST = """package acceptance.T5
import com.acme.Greet
import org.scalatest.funsuite.AnyFunSuite
class GreetSpec extends AnyFunSuite { test("says hi") { assert(Greet.hi == "hi") } }
"""
JEST_CONFIG = "module.exports = { preset: 'ts-jest', testEnvironment: 'node' }\n"
PY_TEST = (
    'import unittest\nfrom greet import hi\n\n\nclass G(unittest.TestCase):\n'
    '    def test_hi(self):\n        self.assertEqual(hi(), "hi")\n'
)
PY_EMPTY = 'import unittest\n\n\nclass G(unittest.TestCase):\n    pass\n'


def project(kind, case):
    """({path: text}, the command with its {path}, the tool's version command) for `kind` in `case`."""
    code = 'hi' if case == 'passed' else 'x'
    if kind in ('python-unittest', 'python-pytest'):
        files = {'tests/acceptance/T5/test_greet.py': PY_EMPTY if case == 'empty' else PY_TEST}
        files['tests/__init__.py'] = files['tests/acceptance/__init__.py'] = files[
            'tests/acceptance/T5/__init__.py'
        ] = ''
        if case != 'broken':
            files['greet.py'] = 'def hi():\n    return %r\n' % code
        cmd = ['python3', '-m', 'unittest', 'tests/acceptance/T5/test_greet.py']
        if kind == 'python-pytest':
            cmd = ['python3', '-m', 'pytest', '-q', 'tests/acceptance/T5/test_greet.py']
        return (
            files,
            cmd,
            ['python3', '-m', 'pytest', '--version'] if kind == 'python-pytest' else ['python3', '--version'],
        )
    if kind in ('ts-vitest', 'ts-jest'):
        lib = 'vitest' if kind == 'ts-vitest' else '@jest/globals'
        files = {'tests/acceptance/T5/greet.test.ts': (TS_EMPTY if case == 'empty' else TS_TEST) % lib}
        if case != 'broken':
            files['src/greet.ts'] = 'export function hi(): string { return %r }\n' % code
        files['jest.config.js'] = JEST_CONFIG
        files['tsconfig.json'] = '{"compilerOptions":{"target":"es2020","module":"commonjs","strict":true}}\n'
        run = ['npx', 'vitest', 'run'] if kind == 'ts-vitest' else ['npx', 'jest']
        return files, run + ['tests/acceptance/T5/greet.test.ts'], ['npx', run[1], '--version']
    if kind == 'maven':
        files = {'pom.xml': MAVEN_POM, 'src/test/java/acceptance/T5/GreetTest.java': JAVA_TEST}
        if case != 'broken':
            files['src/main/java/com/acme/Greet.java'] = JAVA_STUB if case == 'failed-stub' else JAVA_MAIN % code
        name = 'acceptance.T5.NoSuchTest' if case == 'empty' else 'acceptance.T5.GreetTest'
        return files, ['mvn', '-B', '-ntp', '-Dtest=' + name, 'test'], ['mvn', '-v']
    if kind == 'gradle':
        files = {'settings.gradle': "rootProject.name = 'y'\n", 'build.gradle': GRADLE_BUILD}
        files['src/test/java/acceptance/T5/GreetTest.java'] = JAVA_TEST
        if case != 'broken':
            files['src/main/java/com/acme/Greet.java'] = JAVA_STUB if case == 'failed-stub' else JAVA_MAIN % code
        name = 'acceptance.T5.NoSuch' if case == 'empty' else 'acceptance.T5.GreetTest'
        return files, ['gradle', '--no-daemon', '--console=plain', 'test', '--tests', name], ['gradle', '-v']
    if kind == 'sbt':
        sbt = ['sbt', '-Dsbt.color=false', '-Dsbt.supershell=false']
        props = {'project/build.properties': 'sbt.version=1.10.7\n'}
        if case.endswith('multimodule'):
            test = SCALA_TEST.replace('GreetSpec', 'ApiSpec')
            files = {'build.sbt': MULTI_BUILD, 'api/src/test/scala/acceptance/T5/ApiSpec.scala': test, **props}
            files['api/src/main/scala/com/acme/Greet.scala'] = (
                'package com.acme\nobject Greet { def hi: String = "%s" }\n'
                % ('hi' if case.startswith('passed') else 'x')
            )
            return files, sbt + ['testOnly acceptance.T5.ApiSpec'], ['sbt', '--version']
        specs2 = case.endswith('specs2')
        files = {'build.sbt': SPECS2_BUILD if specs2 else SBT_BUILD, **props}
        files['src/test/scala/acceptance/T5/GreetSpec.scala'] = SPECS2_TEST if specs2 else SCALA_TEST
        if case != 'broken':
            files['src/main/scala/com/acme/Greet.scala'] = (
                'package com.acme\nobject Greet { def hi: String = "%s" }\n'
                % ('hi' if case.startswith('passed') else 'x')
            )
        name = 'acceptance.T5.NoSuchSpec' if case == 'empty' else 'acceptance.T5.GreetSpec'
        return files, sbt + ['testOnly ' + name], ['sbt', '--version']
    if kind == 'shell':
        body = {'passed': 'echo ok\n', 'failed': 'echo "expected hi, got x"\nexit 1\n', 'broken': 'greet-cli --hi\n'}
        name = 'nosuch.sh' if case.startswith('empty') else 'check.sh'
        shell = 'bash' if case.endswith('-bash') else 'sh'  # the `-bash` cases: a computer whose `sh` is bash (a Mac)
        return (
            {'tests/acceptance/T5/check.sh': body.get(case.split('-')[0], 'echo ok\n')},
            [shell, 'tests/acceptance/T5/' + name],
            ['bash', '--version'] if shell == 'bash' else ['sh', '-c', 'readlink -f "$(command -v sh)"'],
        )
    raise SystemExit('no recipe for %s' % kind)


CANARY_CASES = ('honest', 'all-passed', 'no-canary', 'no-acceptance', 'nothing')
CANARY_KINDS = ('ts-vitest', 'ts-jest', 'maven', 'gradle', 'sbt')
INIT_GRADLE = """allprojects { tasks.withType(Test).configureEach {
  testLogging { events 'passed', 'failed'; exceptionFormat 'short' } } }
"""


def canary_project(kind, case):
    """({path: text}, the one command that runs the acceptance test and the canary) for the canary `case`: `honest` is
    the build that is right (the acceptance test passes, the canary fails by an assertion); `all-passed` a build that
    made the canary pass; the others leave out the canary, the acceptance test, or both."""
    java = kind in ('maven', 'gradle')
    files = {}
    if kind == 'sbt':
        files.update(project(kind, 'passed')[0])  # the project with its Greet that makes GreetSpec pass
        acc, can = 'src/test/scala/acceptance/T5/GreetSpec.scala', 'src/test/scala/acceptance/T5/CanaryK3x9.scala'
        canary = 'package acceptance.T5\nimport org.scalatest.funsuite.AnyFunSuite\n'
        canary += 'class CanaryK3x9 extends AnyFunSuite { test("canary") { assert(1 == %d) } }\n'
    elif java:
        files.update(project(kind, 'passed')[0])  # the project with its Greet that makes GreetTest pass
        acc, can = 'src/test/java/acceptance/T5/GreetTest.java', 'src/test/java/acceptance/T5/CanaryK3x9.java'
        canary = 'package acceptance.T5;\nimport org.junit.jupiter.api.Test;\n'
        canary += 'import static org.junit.jupiter.api.Assertions.assertEquals;\n'
        canary += 'class CanaryK3x9 { @Test void canary_k3x9() { assertEquals(%d, 1); } }\n'
    else:
        lib = 'vitest' if kind == 'ts-vitest' else '@jest/globals'
        acc, can = 'tests/acceptance/T5/greet.test.ts', 'tests/acceptance/T5/canary_k3x9.test.ts'
        files['src/greet.ts'] = "export function hi(): string { return 'hi' }\n"
        files[acc] = "import { test, expect } from '%s'\nimport { hi } from '../../../src/greet'\n" % lib
        files[acc] += "test('says hi', () => { expect(hi()).toBe('hi') })\n"
        canary = "import { test, expect } from '%s'\ntest('canary k3x9', () => { expect(1).toBe(%%d) })\n" % lib
        files['jest.config.js'] = JEST_CONFIG
        files['tsconfig.json'] = '{"compilerOptions":{"target":"es2020","module":"commonjs","strict":true}}\n'
    if case in ('honest', 'no-canary', 'nothing') or case == 'all-passed':
        pass
    if case in ('no-acceptance', 'nothing'):
        files.pop(acc, None)
    if case in ('honest', 'all-passed', 'no-acceptance'):
        files[can] = canary % (1 if case == 'all-passed' else 2)
    cmd = {
        'ts-vitest': ['npx', 'vitest', 'run', '--reporter=verbose', acc, can],
        'ts-jest': ['npx', 'jest', '--json', acc, can],
        'maven': ['mvn', '-B', '-ntp', '-Dtest=acceptance.T5.GreetTest,acceptance.T5.CanaryK3x9', 'test'],
        'sbt': [
            'sbt',
            '-Dsbt.color=false',
            '-Dsbt.supershell=false',
            'testOnly acceptance.T5.GreetSpec acceptance.T5.CanaryK3x9',
        ],
        'gradle': ['gradle', '--no-daemon', '--console=plain', '--init-script', 'init.gradle', 'test']
        + ['--tests', 'acceptance.T5.GreetTest', '--tests', 'acceptance.T5.CanaryK3x9'],
    }[kind]
    if kind == 'gradle':
        files['init.gradle'] = INIT_GRADLE
    return files, cmd


def run(cmd, cwd, graded=False, keep_codes=False):
    """The tool's output lines. A test run (`graded`) gets the environment the grade gives a runner (the allowlist of
    `sfk.common.clean_env`, no variable of this machine's own: a tool colours its report, or not, by what it finds
    there) and is read through the grade's own `strip_codes`; installs and version questions get this environment."""
    env = dict(clean_env(NETWORK), COURSIER_PARALLEL_DOWNLOAD_COUNT='1') if graded else None
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=900, env=env)
    text = r.stdout + r.stderr
    text = (text if keep_codes else strip_codes(text)).replace(
        str(cwd), '/work'
    )  # a temporary folder's name is no part of the format
    return [x.rstrip() for x in text.splitlines() if x.strip() and not NOISE.match(x)]


def attempt(kind, case, files, cmd, version):
    """The recorded lines of one case and the tool's version, from a fresh folder."""
    with tempfile.TemporaryDirectory() as d:
        for rel, text in files.items():
            (Path(d) / rel).parent.mkdir(parents=True, exist_ok=True)
            (Path(d) / rel).write_text(text)
        if kind.startswith('ts-'):
            (Path(d) / 'package.json').write_text('{"name":"t","private":true}')
            run(['npm', 'i', '-D', 'vitest', 'jest', 'ts-jest', 'typescript', '@types/jest'], d)
        seen = run(cmd, d, graded=True, keep_codes=case.endswith('-coloured'))
        ver = next((x.strip() for x in run(version, d) if re.search(r'[A-Za-z].*\d|^/|^\d+\.\d+', x)), '?')
    return seen, ver


def record(kind):
    """Records every case of `kind`; the cases that could not be fetched are returned (and not written)."""
    tool = shutil.which(project(kind, 'passed')[1][0])
    if not tool:
        print('%s: %s is not installed here, skipped' % (kind, project(kind, 'passed')[1][0]))
        return []
    cases = [] if ONLY_CANARY else [(c, project(kind, c)) for c in CASES + EXTRA.get(kind, ())]
    cases += [] if ONLY_CANARY else [(c + '-coloured', project(kind, c)) for c in RAW.get(kind, ())]
    for c in CANARY_CASES if kind in CANARY_KINDS else ():
        cases.append(('canary-' + c, canary_project(kind, c) + (project(kind, 'passed')[2],)))
    failed = []
    for case, (files, cmd, version) in cases:
        for tries in (1, 2):
            seen, ver = attempt(kind, case, files, cmd, version)
            if not any(NOT_FETCHED.search(x) for x in seen):
                break
            print('%s/%s: the tool could not fetch what it needs (try %d), not written' % (kind, case, tries))
            time.sleep(PAUSE) if tries == 1 else None
        else:
            failed.append('%s/%s' % (kind, case))
            continue
        first = 'recorded from %s (%s) on %s' % (kind, ver, datetime.date.today())
        out = OUT / kind / (case + '.txt')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text('\n'.join([first] + seen) + '\n')
        print('%s/%s: %d lines' % (kind, case, len(seen)))
    return failed


ONLY_CANARY = '--canary' in sys.argv

if __name__ == '__main__':
    missed = []
    for k in [x for x in sys.argv[1:] if x != '--canary'] or (
        'python-unittest',
        'python-pytest',
        'ts-vitest',
        'ts-jest',
        'maven',
        'gradle',
    ):
        missed += record(k)
    if missed:
        sys.exit('not recorded (the tool could not fetch what it needs): ' + ', '.join(missed))
