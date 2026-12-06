"""What a project's own files hold of a JVM build tool: its build files, and the launcher that starts it. Read by set-up
(the gate it proposes), by adoption and by doctor; the profile a gate runs is `toolprofile`'s, the launcher is found
here from what the repository holds and never from a list the kit keeps of the project's own scripts."""

import json
import os
import re
import shlex
from pathlib import Path

BUILD_FILES = {  # the files that show a build of the tool: any of them (an sbt build may live under project/ alone)
    'sbt': ('build.sbt', 'project/build.properties', 'project/*.sbt', 'project/*.scala'),
    'maven': ('pom.xml',),
    'gradle': ('build.gradle', 'build.gradle.kts', 'settings.gradle', 'settings.gradle.kts'),
}
LAUNCHERS = {'sbt': ('sbtw', 'sbt'), 'maven': ('mvnw', 'mvn'), 'gradle': ('gradlew', 'gradle')}  # wrapper first
NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*')  # an sbt id, or a part of a launcher's path: no space, quote or `;`
PLACES = ('', 'bin', 'build')  # where a launcher may be: beside the build files, or in a bin/ or build/ folder there


def has_build(folder, tool):
    """Whether `folder` holds a build of `tool`: one of its build files, a glob of them included."""
    return any(any(Path(folder).glob(pattern)) for pattern in BUILD_FILES.get(tool, ()))


def module_dirs(folder):
    """The folders (relative to `folder`) the builds there declare as modules of their own, whichever tools hold build
    files: Maven's `<module>` lines, Gradle's `include` names, sbt's sub-projects, the npm, yarn and pnpm workspaces."""
    folder, found = Path(folder), set()
    text = lambda *names: ' '.join(  # noqa: E731
        (folder / n).read_text(errors='replace', encoding='utf-8') for n in names if (folder / n).is_file()
    )
    found.update(re.findall(r'<module>\s*([^<\s]+?)\s*</module>', text('pom.xml')))
    gradle = re.findall(r'(?m)^[ \t]*include\b(.*)$', text('settings.gradle', 'settings.gradle.kts'))
    found.update(x.strip(':').replace(':', '/') for line in gradle for x in re.findall(r"""['"]([^'"]+)['"]""", line))
    found.update(f for _, f in sbt_projects(folder))
    # npm and yarn workspaces (a list, or {"packages": [...]}) and pnpm's file: globs of the folders that are packages
    try:  # the top level's "workspaces": a list, or {"packages": [...]}; a file that does not parse gives none
        ws = json.loads(text('package.json') or 'null').get('workspaces')
    except (ValueError, RecursionError, AttributeError):
        ws = None
    ws = ws.get('packages') if isinstance(ws, dict) else ws
    space = [x for x in ws if isinstance(x, str)] if isinstance(ws, list) else []
    space += re.findall(r"(?m)^[ \t]*-\s*['\"]?([^'\"\s#]+)", text('pnpm-workspace.yaml').split('packages:', 1)[-1])
    from projectasks import testsfound  # at the call: it reads this module too

    found.update(testsfound.folders(folder, [x for x in space if not x.startswith('!')]))  # only folders under this one
    return {Path(x).as_posix() for x in found if x and x != '.'}


def launcher(folder, tool, root=None):
    """The launcher of `tool` that the repository holds, as a path from its root (`./mvnw`, `./bin/sbt`): an
    executable file named for the tool in the folder of the build, in the root of the repository, or in a bin/ or
    build/ folder of either, the project's own wrapper before the bare name. '' when it holds none (the tool is then
    started by its bare name, as the profile says)."""
    root = Path(root or folder)
    for base in dict.fromkeys([Path(folder), root]):
        for name in LAUNCHERS.get(tool, ()):
            for place in PLACES:
                f = base / place / name
                rel = f.relative_to(root).as_posix() if f.is_relative_to(root) else ''
                if f.is_file() and os.access(f, os.X_OK) and rel and all(NAME.fullmatch(x) for x in rel.split('/')):
                    return './' + rel
    return ''


def sbt_projects(folder):
    """[(id, folder)] of the sub-projects the sbt build files in `folder` declare (the reader's)."""
    from readers import sbt

    folder = Path(folder)
    files = [folder / 'build.sbt', *sorted(folder.glob('project/*.sbt')), *sorted(folder.glob('project/*.scala'))]
    return [p for f in files if f.is_file() for p in sbt.projects(f.read_text(errors='replace', encoding='utf-8'))]


def sbt_modules(folder):
    """(module, [ids]) for the sbt build in `folder`, from the sub-projects its build files declare (the reader's:
    each one's id and folder): the ids of those that hold tests, and `module`, the one id to name in the gate when
    exactly one does and the build's own folder holds none (that project is the one its acceptance tests run in).
    ('', []) for a build with no sub-project, or whose own folder holds the tests."""
    folder = Path(folder)
    ids = [i for i, f in sbt_projects(folder) if NAME.fullmatch(i) and (folder / f / 'src/test/scala').is_dir()]
    own = (folder / 'src' / 'test' / 'scala').is_dir()  # the build's own folder holds the tests: no module to name
    return ('', []) if own else ((ids[0] if len(ids) == 1 else ''), ids)


def setup_command(folder):
    """(the command that installs the packages a fresh copy of the project in `folder` needs before its tests can start,
    what could not be told: '' when all is clear, 'jvm' when the build tool fetches what it needs itself, 'unknown' when
    the files show packages but no way to install them). Read from the lock files; nothing is guessed."""
    d, cmds, note = Path(folder), [], ''

    def has(*names):
        return any((d / n).is_file() for n in names)

    def text(f):
        return (d / f).read_text(errors='replace', encoding='utf-8') if (d / f).is_file() else ''

    if has('package.json'):
        for lock, cmd in (
            ('package-lock.json', 'npm ci'),
            ('pnpm-lock.yaml', 'pnpm install --frozen-lockfile'),
            ('yarn.lock', 'yarn install --frozen-lockfile'),
        ):
            if has(lock):
                cmds.append(cmd)
                break
        else:
            cmds.append('npm install')
    requirements = sorted(p.name for p in d.glob('requirements*.txt'))
    if requirements:
        cmds.append('python3 -m pip install ' + ' '.join('-r ' + shlex.quote(r) for r in requirements))  # data
    elif has('poetry.lock'):
        cmds.append('poetry install')
    elif has('uv.lock'):
        cmds.append('uv sync --frozen')
    elif has('Pipfile.lock'):
        cmds.append('pipenv sync')
    elif 'dependencies' in text('pyproject.toml') or has('Pipfile'):
        note = 'unknown'  # packages are named, with no lock and no list to install them from
    if any(has_build(d, t) for t in ('sbt', 'maven', 'gradle')) and not cmds:  # (sbt: project/ alone too)
        note = 'jvm'
    return ' && '.join(cmds), note


JVM_TOOLS = (('sbt', '{} test'), ('maven', '{} -B verify'), ('gradle', '{} test --rerun-tasks'))  # the tool, its tests


def build_tool(d, root=None):
    """(name, test command, set-up command) of the build tool whose files are in folder `d`, or None. A JVM tool is
    started by the launcher the repository holds (`buildtools.launcher`), else by its bare name."""
    for tool, cmd in JVM_TOOLS:
        if has_build(d, tool):
            found = launcher(d, tool, root or d)
            use = os.path.relpath(str(Path(root or d) / found), str(d)) if found else ''
            return (
                tool,
                cmd.format(('./' + use if not use.startswith('.') else use) if use else LAUNCHERS[tool][-1]),
                '',
            )
    try:
        scripts = json.loads((d / 'package.json').read_text(encoding='utf-8')).get('scripts') or {}
    except (OSError, ValueError, AttributeError):
        scripts = {}
    if scripts.get('test'):
        return 'npm', 'npm test', setup_command(d)[0]
    if (d / 'pytest.ini').is_file() or '[tool.pytest' in (
        (d / 'pyproject.toml').read_text(errors='replace', encoding='utf-8') if (d / 'pyproject.toml').is_file() else ''
    ):
        return 'python', 'python3 -m pytest -q', setup_command(d)[0]


def one_test_cmd(root, one):
    """The command for a project of one build tool: the one its files show (`find_test_cmd`), with the launcher the
    repository holds instead of the tool's bare name when the gate found one (`one` is the gate `find_gates` made)."""
    from sfk.gates import find_test_cmd

    found = find_test_cmd(root)
    if one and (not found or one[0].get('launcher') and found.split(' ')[0] in ('sbt', 'mvn', 'gradle')):
        return one[0]['cmd']
    return found
