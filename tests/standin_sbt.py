"""A stand-in for `sbt`, for the tests: the fixtures' judging commands call `sbt test` and `sbt "testOnly X"`, and a
verdict never depends on a JVM or on sbt being installed. It reads the Scala sources of the folder it is run in and
prints the lines the real tool prints (recorded under profiles/fixtures/sbt/: the passing, failing, broken and empty
runs), with the exit code the real tool gives. Standard library only; run by the `sbt` stand-in that tests/_paths.py
puts first on the path.

What it knows of a project (a small model, enough for the walk of a JVM project and nothing more):
- a test file is `src/test/scala/**/*.scala`; each `class X extends ...` is a suite and each `test("name")` a test;
- a test fails when the main object or class it names holds a planted fault (the line `"planted " + "fault"`, which
  the real JVM would raise when the class loads), or when it holds `fail(` or `// needs: <path>` with no such path;
- a suite that imports a package of the project that no source declares does not compile (the "broken" run);
- `testOnly X Y` runs the suites named X and Y (or ending in `.X`); no such suite is the "No tests to run" run."""

import re
import sys
from pathlib import Path

HEAD = [
    '[info] welcome to sbt 1.10.7 (Eclipse Adoptium Java 21)',
    '[info] loading settings for project y from build.sbt ...',
    '[info] set current project to y (in build file:/work/)',
]


def scala(root, folder):
    return sorted(Path(root, folder).rglob('*.scala')) if Path(root, folder).is_dir() else []


def declared(files):
    """{name: file} of the objects, classes and traits the sources declare, and the packages they sit in."""
    names, packages = {}, set()
    for f in files:
        text = f.read_text(errors='replace')
        for m in re.finditer(
            r'^\s*(?:case\s+|final\s+|sealed\s+|abstract\s+)*(?:object|class|trait)\s+(\w+)', text, re.M
        ):
            names[m.group(1)] = f
        pkg = re.search(r'^\s*package\s+([\w.]+)', text, re.M)
        if pkg:
            packages.add(pkg.group(1))
    return names, packages


def main(argv):
    root = Path.cwd()
    tasks = [a for a in argv if not a.startswith('-')]
    task = tasks[-1] if tasks else ''
    if not (root / 'build.sbt').is_file():
        print('[error] Not a valid command: %s (no build.sbt here)' % task)
        return 1
    print('\n'.join(HEAD))
    main_names, packages = declared(scala(root, 'src/main/scala'))
    only = task.split('testOnly', 1)[1].split() if 'testOnly' in task else []  # the suites it names
    suites, broken = [], None
    for f in scala(root, 'src/test/scala'):
        text = f.read_text(errors='replace')
        for m in re.finditer(r'^\s*import\s+((?!org\.scalatest|scala|java)[\w]+(?:\.\w+)+)', text, re.M):
            pkg, thing = m.group(1).rsplit('.', 1)
            if (pkg not in packages or (thing[:1].isupper() and thing not in main_names)) and not broken:
                at = text.count('\n', 0, m.start()) + 1
                broken = (f.relative_to(root), at, m.group(1))
        for s in re.finditer(r'^\s*class\s+(\w+)\s+extends', text, re.M):
            pkg = re.search(r'^\s*package\s+([\w.]+)', text, re.M)
            suites.append((((pkg.group(1) + '.') if pkg else '') + s.group(1), f, text))
    if broken:
        where, at, name = broken
        pkg, thing = name.rsplit('.', 1)
        known = pkg in packages  # the package is there and the class is not
        parent = pkg if known else pkg.rsplit('.', 1)[0] if '.' in pkg else ''
        member = thing if known else pkg.split('.')[-1]
        print('[info] compiling 1 Scala source to %s/target/scala-2.13/test-classes ...' % root)
        print('[error] %s/%s:%d:12: object %s is not a member of package %s' % (root, where, at, member, parent))
        print('[error] import %s\n[error]            ^\n[error] one error found' % name)
        print('[error] (Test / compileIncremental) Compilation failed\n[error] Total time: 2 s, completed Nov 26, 2026')
        return 1
    if only:
        suites = [
            s
            for s in suites
            if any(
                s[0].startswith(o[:-1])
                if o.endswith('*')
                else s[0].split('.')[-1] == o.split('.')[-1] and s[0].endswith(o)
                for o in only
            )
        ]
    if not suites:
        print('[info] No tests to run for Test / testOnly\n[success] Total time: 1 s, completed Nov 26, 2026')
        return 0
    print(
        '[info] compiling %d Scala source%s to %s/target/scala-2.13/test-classes ...'
        % (len(suites), 's' * (len(suites) > 1), root)
    )
    ran = failed = 0
    bad = []
    for name, f, text in suites:
        print('[info] %s:' % name.rsplit('.', 1)[-1])
        for t in re.finditer(r'test\("([^"]*)"\)\s*\{(.*?)\}\s*(?=test\(|\}|$)', text, re.S):
            ran += 1
            body, why = t.group(2), ''
            hit = [
                n
                for n in main_names
                if re.search(r'\b%s\b' % n, body) and 'planted' in main_names[n].read_text(errors='replace')
            ]
            need = re.search(r'//\s*needs:\s*(\S+)', body)
            stub = [n for n in main_names if re.search(r'\b%s\b' % n, body) and '???' in main_names[n].read_text()]
            if hit:
                why = 'java.lang.RuntimeException: planted fault'
            elif stub:
                why = 'scala.NotImplementedError: an implementation is missing'
            elif 'fail(' in body or any(x != y for x, y in re.findall(r'assert\((\d+) == (\d+)\)', body)):
                why = 'Expected failure (%s:1)' % f.name
            elif need and not (root / need.group(1)).exists():
                why = '%s did not exist (%s:1)' % (need.group(1), f.name)
            if why:
                failed += 1
                bad.append(name) if name not in bad else None
                print('[info] - %s *** FAILED ***\n[info]   %s' % (t.group(1), why))
            else:
                print('[info] - %s' % t.group(1))
    print('[info] Run completed in 187 milliseconds.\n[info] Total number of tests run: %d' % ran)
    print('[info] Suites: completed %d, aborted 0' % len(suites))
    print('[info] Tests: succeeded %d, failed %d, canceled 0, ignored 0, pending 0' % (ran - failed, failed))
    if failed:
        print('[info] *** %d TEST%s FAILED ***\n[error] Failed tests:' % (failed, 'S' * (failed > 1)))
        print('\n'.join('[error] \t%s' % b for b in bad))
        print('[error] (Test / %s) sbt.TestsFailedException: Tests unsuccessful' % ('testOnly' if only else 'test'))
        print('[error] Total time: 3 s, completed Nov 26, 2026')
        return 1
    print('[info] All tests passed.\n[success] Total time: 3 s, completed Nov 26, 2026')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
