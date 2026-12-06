"""Which test tool a project's files show, and so which gate profile matches. Read by set-up, adoption and doctor (the
kit's core never guesses: it runs the profile the settings name)."""

import json
from pathlib import Path

from projectasks import testsfound
from readers import buildtools

from sfk.gateprofile import gates_of


def unit_tests(d):
    """Whether a test file of Python's unittest is in `d` (at most twenty are read)."""
    return any(
        'import unittest' in f.read_text(errors='replace', encoding='utf-8')
        for f in list(d.glob('test*/test_*.py'))[:20]
    )


def shows(folder):
    """The gate profiles that the test tools the files in `folder` show (vitest or jest in package.json, pytest or
    unittest, Maven, Gradle, sbt, the last also by its project/ folder alone) name: [] when they show none."""
    d = Path(folder)

    def text(f):
        return (d / f).read_text(errors='replace', encoding='utf-8') if (d / f).is_file() else ''

    try:
        pkg = json.loads(text('package.json') or '{}')
        tools = ' '.join(list(pkg.get('dependencies') or []) + list(pkg.get('devDependencies') or []))
        tools += ' ' + str((pkg.get('scripts') or {}).get('test', ''))
    except (ValueError, AttributeError, TypeError):
        tools = ''
    tools += ' ' + testsfound.member_tools(d)
    py = ' '.join(text(f) for f in ('pyproject.toml', 'requirements.txt', 'setup.cfg', 'tox.ini', 'pytest.ini'))
    found = {
        name
        for name, hit in (
            ('ts-vitest', 'vitest' in tools),
            ('ts-jest', 'jest' in tools and 'vitest' not in tools),
            *((t, buildtools.has_build(d, t)) for t in ('sbt', 'maven', 'gradle')),
            ('python-pytest', 'pytest' in py or (d / 'conftest.py').is_file()),
            ('python-unittest', 'pytest' not in py and ('unittest' in py + text('Makefile') or unit_tests(d))),
        )
        if hit
    }
    return sorted(found)


def detect_profile(folder):
    """The gate profile that matches the test tool the files in `folder` show, or '' when they show none or more than
    one: nothing is guessed (`shows` says which, for the words that tell an owner it could not tell)."""
    found = shows(folder)
    return found[0] if len(found) == 1 else ''


def profile_mismatches(cfg, root):
    """Sentences for each gate (or the whole project) whose profile is not the one its files show."""
    out = []
    for g in gates_of(cfg):
        folder = Path(root) / g['paths'][0].removesuffix('**').rstrip('/') if g['paths'] else Path(root)
        want, have = detect_profile(folder), g.get('profile') or cfg.get('gate_profile') or 'python-unittest'
        if want and want != have:
            out.append('the %s gate uses the profile %s, but its files show %s' % (g['name'], have, want))
    return out


def assumptions(cfg, root):
    """Sentences for each gate whose profile expects what its folder does not show: its build file, or a wrapper script
    of the project that the profile's bare launcher would pass over (the gate's `launcher` names it)."""
    out = []
    for g in gates_of(cfg):
        name = g.get('profile') or cfg.get('gate_profile') or 'python-unittest'
        want = (cfg.get('_profiles') or {}).get(name, {}).get('expects')
        if not want:
            continue
        folder = Path(root) / g['paths'][0].removesuffix('**').rstrip('/') if g['paths'] else Path(root)
        if not any(any(folder.glob(f)) for f in want['files']):  # a name or a glob: sbt may build from project/ alone
            out.append(
                "the %s gate uses the profile %s, which expects %s in %s, and it is not there: set the gate's "
                '`paths` to the folder that holds the build, or name the profile of the tool it really uses in '
                "the gate's `profile`" % (g['name'], name, ' or '.join(want['files']), folder)
            )
        wrapper = buildtools.launcher(folder, name, root) or next(  # the repository's own, else a pack profile's
            (w for w in want.get('wrappers', []) if (Path(root) / w).is_file() or (folder / w).is_file()), ''
        )
        if wrapper and not g.get('launcher'):
            out.append(
                'the %s gate uses the profile %s, which starts the bare `%s`, but the project has its own wrapper '
                "script (%s): set the gate's `launcher` to it"
                % (g['name'], name, (cfg['_profiles'][name].get('launcher') or name), wrapper)
            )
    return out
