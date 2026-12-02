"""Gates the runner itself posts as commit statuses on a PR head, so the flow needs no CI service: a privacy and
secret scan of the change and a test gate that grades the head as the merge job does. Both are always required."""

import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from management import copyroom
from onboarding import redwords
from planning.idpattern import kept
from projectasks import proofnotice, testsfound
from setupguard.guard import prove_words

from . import flow, gateprofile, leaks, servers, words
from .common import FactoryError, NoRoom, TreeLink, git, links_out, made_by, makers, status_held, tree_read, tree_write

SCAN, TEST = 'factory/scan', 'factory/test'


def run_gates(gh, cfg, root, f):
    """Post any missing gate status on the active PR's head (the spec PR, then the build PR). True when posted."""
    head = (f.get('active') or f['pr'])['head']
    me = gh.login().lower()
    # only the runner's own statuses: a builder posting factory/test itself must not skip the tests; a "not run" is
    # looked at again, because main may have turned green since
    have = {
        s['context']
        for s in gh.statuses(head)
        if ((s.get('creator') or {}).get('login') or '').lower() == me and not not_run(s)
    }
    posted = False
    if SCAN not in have:
        git(root, 'fetch', '-q', 'origin', head, check=False)
        status, hits = leaks.scan_diff('refs/remotes/origin/' + cfg['main'], head, root)
        bad = ['%s %s' % (k, leaks.redact((k, v))) for k, v in hits]
        gh.post_status(head, SCAN, 'failure' if bad else 'success', '; '.join(bad)[:140] or 'no leaks in the change')
        posted = True
    if TEST not in have:
        from .mergejob import wrapper_from_env, wrapper_missing

        ungated = cfg.get('merge_mode') != 'job' and wrapper_missing(
            dict(cfg, _wrapper=wrapper_from_env())
        )  # job: the machine's rule
        red = ('not run: ' + ungated if ungated else '') or main_red(gh, cfg, root, me)
        if red:  # main alone fails its tests: that is not this card's fault, so it is no failure and no attempt
            if not status_held(gh, head, TEST, 'pending', red):
                gh.post_status(head, TEST, 'pending', red[:140])
                posted = True
            return posted
        tid = f['task'] if f.get('spec_landed') else flow.spec_task(f['number'])
        try:
            ok, desc = test_head(root, cfg, head, tid, risky=bool(f.get('risky')))
        except gateprofile.NotRun as e:  # the test servers did not start: no failure and no attempt, said once
            red = ('not run: %s' % e)[:140]
            if status_held(gh, head, TEST, 'pending', red):
                return posted
            ok, desc = None, red
        gh.post_status(head, TEST, 'pending' if ok is None else 'success' if ok else 'failure', desc)
        posted = True
    return posted


def scan_blocks(gh, cfg, told=()):
    """One page line for each open pull request whose newest scan by the factory's own accounts failed: the scan found
    a secret or a private name in the change, so it cannot land, and nobody else is told. `told` are the pull requests
    the page already says it of."""
    out = []
    for pr in [p for p in gh.open_prs() if p['number'] not in told]:
        for st in made_by(gh, pr['head']['sha'], SCAN, makers(cfg)):  # the newest only
            if st.get('state') == 'failure':
                out.append(
                    "#%d: the factory's scan found something that looks like a secret or a private name in this "
                    'change: it cannot land until it is taken out' % pr['number']
                )
            break
    return out


def not_run(status):
    return status.get('state') == 'pending' and str(status.get('description') or '').startswith('not run:')


@kept
def main_red(gh, cfg, root, me):
    """'' when main alone passes its tests (tested once per main version, as the checks machine does it), else
    'not run: main red ...'. Only in runner mode with the runner's own grading: the merge job and the machine test
    main themselves."""
    if cfg.get('merge_mode') == 'job' or cfg.get('checks_on') == 'machine':
        return ''
    from .mergejob import Writer, main_is_red, rules_config, wrapper_from_env

    git(root, 'fetch', '-q', 'origin', cfg['main'], check=False)
    main_sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
    rules = dict(rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg), _wrapper=wrapper_from_env())
    why, _ = main_is_red(gh, rules, root, main_sha, me, Writer(gh, False, _quiet, root))
    return 'not run: %s (main %s)' % (why, main_sha[:12]) if why else ''


def _quiet(*_):
    pass


def test_head(root, cfg, sha, tid, risky=False):
    """The `factory/test` gate for task `tid` at head `sha`. In `merge_mode: job` the merge job's `factory/grader` is
    required and grades the head itself, so this runs nothing. Otherwise it is the merge job's grade, run here: the
    rules, manifests and landed tasks of one pinned main SHA, scope, then on main with the head merged in `test_cmd`
    (when set, without the acceptance tests) and every landed task's `accept`, then this task's own (a build) or its
    new tests failing first and a valid manifest (a spec). Returns (passed, description)."""
    if cfg.get('merge_mode') == 'job':
        return True, 'graded by the merge job: see factory/grader'
    from .mergejob import grade_head, wrapper_from_env

    git(root, 'fetch', '-q', 'origin', cfg['main'], check=False)
    git(root, 'fetch', '-q', 'origin', sha, check=False)
    main_sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
    # PR code runs here with no token and no model key, inside the operator's container when
    # FACTORY_GRADE_WRAPPER is set. Without one a practice project runs it as the runner's user (as it runs the builder
    # agents); a real project refuses (mergejob.wrapper_missing).
    labels = ['risk/card'] if risky else []  # the card carries a risk label: the grade reads it as risk
    reason = grade_head(root, dict(cfg, _wrapper=wrapper_from_env()), main_sha, sha, tid, card_risk=labels)
    if reason:
        return False, reason[:140]
    return True, ('passed on main %s' % main_sha[:12])[:140]


# a fault set-up plants to show the tests can fail: the file's first line raises, so any test that uses the file breaks
FAULTS = {
    '.py': 'raise Exception("planted fault")\n',
    '.ts': 'throw new Error("planted fault");\n',
    '.tsx': 'throw new Error("planted fault");\n',
    '.js': 'throw new Error("planted fault");\n',
    '.mjs': 'throw new Error("planted fault");\n',
}
# A JVM file cannot take its fault at the top (a statement before `package` does not compile, and a build that does not
# compile fails every test command whether or not the tests are any good). It goes inside the first class or object
# body, where it runs when the class is loaded or built: Java and Kotlin in an initialiser, Scala as the first
# statement. An enum has its constants first, so an enum is not broken. Scala 3 without braces takes it as the first
# indented line. A file with no such body takes none. The fault's message is put together at run time ("planted " +
# "fault"), so a compiler that echoes the source line never shows it: only a test that ran the fault does, and a JVM
# fault counts as caught only when its output shows it (a build that failed to compile is "did not run").
BRACE = r'\b(?:%s)\b[^{;]*\{'
BOOM = 'new RuntimeException("planted " + "fault")'
JVM = {
    '.java': (BRACE % 'class|record', 'static { if (true) throw %s; }' % BOOM),
    '.kt': (BRACE % '(?<!enum )class|object', 'init { throw %s }' % BOOM.replace('new ', '')),
    '.scala': (BRACE % 'object|class|trait', 'throw %s;' % BOOM),
}
SCALA_INDENT = re.compile(r'\b(?:object|class|trait)\s+\w+[^\n{]*:[ \t]*\n([ \t]+)')
QUOTED = re.compile(r'//[^\n]*|/\*.*?\*/|"""(?:.|\n)*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)


def code_only(text):
    """The text with every comment and string blanked out (same length), so a `class ... {` inside one is not found."""
    return QUOTED.sub(lambda m: re.sub(r'[^\n]', ' ', m.group()), text)


CODE = set(FAULTS) | set(JVM)  # the suffixes of the files a fault can be planted in
DEPENDENCY_DIRS = ('node_modules', '.venv', 'venv')  # installed packages: linked into the scratch copies, never broken
SKIP_DIRS = {'.git', '__pycache__', '.factory', 'dist', 'build', 'target', '.gradle', '.bsp', '.idea', '.metals'} | set(
    DEPENDENCY_DIRS
)  # no fault goes in these


def with_fault(path, text):
    """The file's text with a fault in it that breaks any test that uses the file, or None when it takes none."""
    if path.suffix in FAULTS:
        return FAULTS[path.suffix] + text
    where, fault = JVM[path.suffix]
    bare = code_only(text)
    m = re.search(where, bare)
    if m:
        return text[: m.end()] + ' ' + fault + text[m.end() :]
    m = SCALA_INDENT.search(bare) if path.suffix == '.scala' else None
    return text[: m.end()] + 'throw %s\n' % BOOM + m.group(1) + text[m.end() :] if m else None


TEST_DIRS = {'test', 'tests', '__tests__', 'spec', 'specs'}


def is_test_file(path):
    name = path.name
    return (
        bool(TEST_DIRS & set(path.parts[:-1]))
        or name.startswith('test_')
        or '.test.' in name
        or '.spec.' in name
        or name.rsplit('.', 1)[0].endswith('_test')
        or bool(re.search(r'(Tests?|Spec|Suite|IT)\.(java|scala|kt)$', name))
    )


def guarded_by(path, cfg):
    """The names of the gates whose paths hold this file."""
    from .mergejob import matches

    return [g['name'] for g in gateprofile.gates_of(cfg) if matches(path, g['paths'])]


def unproven_only(files, cfg):
    """True when a change touches source guarded only by gates the owner accepted as unproven (and at least one such
    file): the grade then says its tests were never shown to catch a fault."""
    ok = set(cfg.get('gates_unproven_ok') or [])
    code = [f for f in files if Path(f).suffix in CODE and not is_test_file(Path(f))]
    return bool(ok and code and all(guarded_by(f, cfg) and set(guarded_by(f, cfg)) <= ok for f in code))


def uncovered(root, cfg):
    """The source files no gate guards (counted, never refused): a change to one is tested by no gate."""
    return [
        p.relative_to(root).as_posix()
        for p in source_files(root)
        if not guarded_by(p.relative_to(root).as_posix(), cfg)
    ]


def uncovered_note(root, cfg):
    """The page's and doctor's information line for the files no gate guards ('' when every source file is guarded)."""
    left = uncovered(root, cfg)
    return (
        words.say(
            '%d source file%s not covered by any test gate (%s%s)'
            % (len(left), ' is' if len(left) == 1 else 's are', ', '.join(left[:3]), ', ...' if len(left) > 3 else ''),
            'A change to one is tested by no gate; it matters only when a task names one of them',
            'See them all with `factory doctor`, or add a gate that guards them',
        )
        if left
        else ''
    )


def source_files(root):
    """The project's source files, sorted: a folder in SKIP_DIRS is never entered (walking .git and the kit's own
    folder first and dropping them after took most of a page's time on a large project), and a linked folder is
    not followed, as `rglob` does not follow one."""
    root, out = Path(root), []
    for folder, dirs, files in os.walk(str(root)):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            p = Path(folder) / name
            if p.suffix in CODE and name not in SKIP_DIRS and p.is_file() and not is_test_file(p.relative_to(root)):
                out.append(p)
    return sorted(out)


def _repository(root, dest):
    """Make the copy a git repository like the project: its refs (branches and tags: a build that reads its version
    from a tag finds it) are fetched in, HEAD and the index are the project's and the project's own repository is only
    read. A project with no commit gets one commit of its files."""
    sha = git(root, 'rev-parse', '-q', '--verify', 'HEAD', check=False).stdout.strip()
    git(dest, 'init', '-q', check=False)
    if sha and git(dest, 'fetch', '-q', '-u', str(root), '+refs/*:refs/*', check=False).returncode == 0:
        git(dest, 'update-ref', '--no-deref', 'HEAD', sha, check=False)
        return git(dest, 'reset', '-q', check=False)
    git(dest, 'add', '-A', check=False)
    git(dest, '-c', 'user.name=f', '-c', 'user.email=f@users.noreply.github.com', 'commit', '-qm', 'copy', check=False)


def _copy(root, dest, link=True):
    """A scratch copy of the project: the tests may need what is installed, so the dependency folders, at the top and
    in every package inside, are linked in (not copied), and only git's own data and this tool's folders are left
    out. With `link` false they are left out too: a copy as fresh as the grade's, where the project's own install step
    must bring them."""
    left_out = ('.git', '__pycache__', '.factory') + DEPENDENCY_DIRS
    need, free, size = copyroom.numbers(root, Path(dest).parent, 2, 'the proof of the gate')
    if need > free:
        raise NoRoom(copyroom.TOO_BIG % (need, size, free))
    shutil.copytree(str(root), str(dest), ignore=shutil.ignore_patterns(*left_out), symlinks=True)
    _repository(root, dest)
    for folder, dirs, _ in os.walk(str(root)):
        for name in [d for d in dirs if link and d in DEPENDENCY_DIRS]:
            link = Path(dest) / Path(folder).relative_to(root) / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to((Path(folder) / name).resolve())
        dirs[:] = [d for d in dirs if d not in DEPENDENCY_DIRS and d not in ('.git', '.factory')]


def find_test_cmd(root):
    """The command that runs the project's tests, found in its own files, or ''."""
    root = Path(root)

    def read(name):  # a file of the tree, never through a link that leaves it ('' when it is not there)
        try:
            return tree_read(root, name, errors='replace')
        except (OSError, FactoryError):
            return ''

    try:
        pkg = json.loads(read('package.json'))
    except ValueError:
        pkg = {}
    if isinstance(pkg, dict) and (pkg.get('scripts') or {}).get('test'):
        return testsfound.manager(root, ('npm', ''))[1]
    if (root / 'pnpm-workspace.yaml').is_file():  # a workspace of many packages: its own runner, not the top file's
        return 'pnpm -r test'
    if isinstance(pkg, dict) and pkg.get('workspaces'):
        return 'npm test --workspaces --if-present'
    if (root / 'Cargo.toml').is_file() and '[workspace]' in read('Cargo.toml'):
        return 'cargo test --workspace'
    if (root / 'Makefile').is_file() and re.search(r'(?m)^test\s*:', read('Makefile')):
        return 'make test'
    if (root / 'go.mod').is_file():
        return 'go test ./...'
    if (root / 'Cargo.toml').is_file():
        return 'cargo test'
    if (root / 'pytest.ini').is_file() or '[tool.pytest' in read('pyproject.toml'):
        return 'python3 -m pytest'
    from readers.buildtools import JVM_TOOLS, build_tool  # the one table of a JVM tool's test command (it imports this)

    found = build_tool(root)
    return found[1] if found and found[0] in dict(JVM_TOOLS) else ''


MANIFESTS = (  # a folder with one is a package
    'package.json',
    'pyproject.toml',
    'Cargo.toml',
    'go.mod',
    'setup.py',
    'build.sbt',
    'pom.xml',
    'build.gradle',
    'build.gradle.kts',
)


def areas_of(root):
    """[(folder, its source files)] by package: a fault goes into one area at a time, never into every file of a large
    project. A file belongs to the nearest folder above it that holds a package manifest, else to the project."""
    found = {}
    for p in source_files(root):
        owner = next((d for d in p.parents if d == Path(root) or any((d / m).is_file() for m in MANIFESTS)), Path(root))
        found.setdefault(owner, []).append(p)
    return sorted(found.items())


class Unproven(str):
    """What set-up could not show about one gate (a plain-words problem): its tests were not shown to catch a fault. The
    owner may accept it knowing so (`gates_unproven_ok` names the gate); it is never green and never silent."""

    gate = ''


def unproven(gate, planted, unseen=False, many=False):
    """The problem for a gate whose tests were not shown to catch a fault: `planted` is False when no file it guards
    could take one, `unseen` when the tests failed but never showed the planted fault (the build may not compile)."""
    mine = 'the tests of the %s gate' % gate if many else 'your tests'
    code = 'the code it guards' if many else 'your code'
    if unseen:
        parts = (
            '%s failed when I broke %s on purpose, but their output never shows my fault' % (mine.capitalize(), code),
            'It may not even have compiled, so I cannot tell whether they would catch a bad change',
            'Give set-up a test command whose output shows the failing test, then run set-up again',
        )
    else:
        parts = (
            ('%s still pass when I break %s on purpose' % (mine.capitalize(), code))
            if planted
            else 'I could not find a place to break %s on purpose, so I cannot show that %s would catch a fault'
            % (code, mine),
            'That means a bad change to it would be let through',
            'Add a test that uses it, or give set-up a different test command, then run set-up again',
        )
    said = Unproven(words.say(*parts))
    said.gate = gate
    return said


def not_made(gate, why):
    """The problem for a gate whose proof was not made (the disk was short): not shown to catch a fault, and the owner
    may accept that, as for any gate that could not be proven."""
    said = Unproven(
        words.say(
            why,
            'The tests of the gate were not shown to catch a fault',
            'Free the disk and run set-up again, or accept it',
        )
    )
    said.gate = gate
    return said


def _run_tests(cfg, work):
    """(exit code, seconds taken, the last of its output): run as the grade runs a command (`mergejob.run_cmd`)."""
    from .mergejob import run_cmd

    started, log = time.monotonic(), []
    code = run_cmd(cfg['test_cmd'], work, cfg, log)
    said = log[1:-1] if log[-1].startswith('exit ') else log[1:]  # what it printed, not the log's own lines
    return code, time.monotonic() - started, '\n'.join(said)[-4000:]


def prove_gate(root, cfg, out=print, took=None):
    """What is wrong with the test command, as plain sentences (what happened, what it means, what to do): [] when
    it passes on the project as it is and fails when a fault is planted in a scratch copy. The project is not
    changed. The servers the tests need are started first and stopped after."""
    if not cfg.get('test_cmd'):
        return [
            'There is no test command (test_cmd). Nothing could tell a good change from a bad one. '
            'Name the command that runs your tests, or let set-up write a small starter project with one.'
        ]
    with tempfile.TemporaryDirectory(prefix='factory-proof-') as tmp:
        clean = Path(tmp) / 'clean'
        try:
            _copy(root, clean, not any(g['setup_cmd'] for g in gateprofile.gates_of(cfg)))  # an install step is proved
        except NoRoom as e:  # not made, and said so: the owner may accept that the tests are not shown to catch a fault
            out(str(e))
            return [not_made(g['name'], str(e)) for g in gateprofile.gates_of(cfg)]
        if cfg.get('project') != 'new':  # a new project's starter is not saved yet: it is what is proved
            proofnotice.clean(clean, cfg['main'])  # the default branch as saved: an untracked helper proves nothing
            (warning := proofnotice.unsaved(root)) and out(warning)
        names = sorted(set(cfg.get('gate_servers') or []).union(*(g['servers'] for g in gateprofile.gates_of(cfg))))
        if names:
            out('Starting the servers your tests need ...')
        try:
            with servers.up(root, cfg, '', names, at=clean, read=root):
                return _prove(cfg, clean, out, took)
        except servers.NotStarted as e:
            return prove_words(e)
        except (
            TreeLink
        ) as e:  # a command of the project left a link out of the copy: the proof stops, nothing is written
            return [
                words.say(
                    str(e),
                    'A test command must not leave a link that leaves the folder',
                    'Take the link out, then run set-up again',
                )
            ]
        except FactoryError as e:
            return [words.say(str(e), 'So its servers cannot be started', 'Fix the pack, then run set-up again')]


def _prove(cfg, clean, out, took=None):
    """Every gate is proved alone: its set-up and command run clean, then a fault goes into the source it guards (three
    areas one at a time, then every other area in ONE run) and its command must fail. A gate proved is not another's."""
    from .mergejob import matches

    gates = gateprofile.gates_of(cfg)
    left, areas = [], areas_of(clean)
    for command in filter(None, (cfg.get('grade_setup_cmd'), cfg.get('fast_check_cmd'))):  # as a grade begins
        code, seconds, text = _run_tests(dict(cfg, test_cmd=command), clean)
        if code != 0:
            return [redwords.why_red(cfg, code, seconds, text, command == cfg.get('grade_setup_cmd'))]
    for gate in gates:
        out('Running the tests%s on the project as it is ...' % (' of the %s gate' % gate['name'] if gates[1:] else ''))
        gcfg = dict(cfg, test_cmd=gate['cmd'], test_timeout_minutes=gate['timeout_minutes'])
        for command in filter(
            None, (gate['setup_cmd'] * (gate['setup_cmd'] != cfg.get('grade_setup_cmd')), gate['cmd'])
        ):
            code, seconds, text = _run_tests(dict(gcfg, test_cmd=command), clean)
            took is None or took.append(seconds)  # the measured clean run: the time question is asked from it
            if code != 0:
                return [redwords.why_red(gcfg, code, seconds, text, command != gate['cmd'])]
        mine = [(a, [p for p in fs if matches(p.relative_to(clean).as_posix(), gate['paths'])]) for a, fs in areas]
        mine = [(a, fs) for a, fs in mine if fs]
        if not mine and not gates[1:]:
            return [
                'I could not find a source file to break on purpose. So I cannot show that your tests would catch a '
                'fault. Add the first source file and a test that uses it, then run set-up again.'
            ]
        # three areas one at a time (a fault in one is told apart from the next); then every other area in ONE run: the
        # tests may cover only some of a large project's areas, and a fault caught anywhere shows that they run
        rest = [(clean, [p for _, fs in mine[3:] for p in fs])] if len(mine) > 3 else []
        tried, originals, unseen, missed = [], {}, False, []
        for area, files in mine[:3] + rest:  # the next only if this one went unnoticed
            # a package's own runner stands in for the one command of a project with no `gates` (a workspace's
            # monolith); a gate named in `gates` is judged by its own command and nothing else
            own = find_test_cmd(area) if area != clean and not cfg.get('gates') else ''
            if own and _run_tests(dict(gcfg, test_cmd=own), area)[0] != 0:
                own = ''  # its runner must pass as it is (npm's default test script never does), else the gate's
            caught = False
            for part in [
                x for x in ([f for f in files if f.suffix in JVM], [f for f in files if f.suffix not in JVM]) if x
            ]:
                planted = 0  # each language is planted and judged alone: a JVM build that only failed to compile is
                for p in part:  # not a fault caught, and another language's failure is not the JVM fault's
                    text = tree_read(clean, p.relative_to(clean))
                    if (broken := with_fault(p, text)) is not None:
                        originals[p], planted = text, planted + 1
                        tree_write(clean, p.relative_to(clean), broken)
                if not planted:
                    continue  # not one file of this part takes a fault
                if not tried or tried[-1] != area:
                    tried.append(area)
                    out(
                        'Breaking your code on purpose%s in a scratch copy and running the tests again ...'
                        % (' in %s' % area.relative_to(clean) if area != clean else '')
                    )
                code, seconds, text = _run_tests(dict(gcfg, test_cmd=own), area) if own else (127, 0, '')
                if code == 127:  # no runner of its own, or it is not installed: the gate's own command
                    code, seconds, text = _run_tests(gcfg, clean)
                if why := links_out(
                    clean, DEPENDENCY_DIRS
                ):  # before anything is written back: a link planted by the run
                    return [why]
                for p in part:
                    if p in originals:
                        tree_write(clean, p.relative_to(clean), originals.pop(p))
                if code in (124, 127):  # too slow, or not run at all: that is not a fault caught
                    return [redwords.why_red(gcfg, code, seconds, text)]
                if code != 0 and ('planted fault' in text or part[0].suffix not in JVM):
                    caught = True
                    break
                unseen = unseen or code != 0
            if not tried or tried[-1] != area:
                continue  # not one file of this area takes a fault
            if caught:
                if missed:  # information only: the gate is proved, and these areas are not shown to be in its reach
                    out('The tests did not notice a fault in %s.' % ', '.join(missed))
                hit, tried, able, unrun = proofnotice.notice(gcfg, clean, files)  # the files of the area that caught it
                out(proofnotice.noticed(hit, tried, able, unrun))
                if hit * 100 < cfg.get('proof_notice_percent', 25) * tried:  # a thin suite fails the proof
                    left.append(proofnotice.thin(hit, tried, gate['name'], bool(gates[1:]), unrun))
                break  # caught
            missed += [area.relative_to(clean).as_posix()] * (area != clean)
        else:
            left.append(unproven(gate['name'], bool(tried), unseen, bool(gates[1:])))
        for p, text in originals.items():  # each gate is judged alone: an earlier one's fault is not in the next
            tree_write(clean, p.relative_to(clean), text)
    return [x for x in left if x.gate not in (cfg.get('gates_unproven_ok') or [])]


def _main_statuses(gh, cfg, main_sha):
    """The statuses on this version of main by the runner or the machine for the main test, newest first."""
    from .mergejob import MAIN

    return list(made_by(gh, main_sha, MAIN, makers(cfg)))


def main_passes(gh, cfg, main_sha):
    """True when the newest main status says the test passed on this version of main (a main that failed once and
    passed once counts as passing: it is the machine's own word, and the page says the gate is unstable)."""
    mine = _main_statuses(gh, cfg, main_sha)
    return bool(mine) and mine[0].get('state') == 'success'


def main_untested(gh, cfg, main_sha):
    """True when the newest main status says the test did not run (its servers did not start)."""
    mine = _main_statuses(gh, cfg, main_sha)
    return bool(mine) and mine[0].get('state') == 'pending'


def main_failing_since(gh, cfg, main_sha):
    """'' or when main alone has been failing its own tests: the time of the first failure on this version."""
    mine = _main_statuses(gh, cfg, main_sha)
    if not mine or mine[0].get('state') != 'failure':
        return ''
    failures = [s for s in mine if s.get('state') == 'failure']
    return str(failures[-1].get('created_at') or 'an unknown time')
