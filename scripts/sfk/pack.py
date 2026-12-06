"""Packs in the core: the change that carries a pack, its commands, what the owner reads on the page, and the checks and
proofs of a pack's parts (what is wrong with its files, and what a change to its profiles or servers must pass before
it lands). The packs themselves (the team's own skills, servers, test-runner profiles, conventions and glossary, on main
under `.factory/packs/<pack>/`) are read by `scripts/teampack/`. A pack changes only through a change of its own that
the owner approves (a pull request on a `task/<n>.l` branch whose card says `Pack: ...`); a task's pull request can
never touch it. What a pack asks the kit to run is shown to the owner in full."""

import json
import re
from pathlib import Path

from teampack import closed, glossary, profilecheck, rules
from teampack.reader import (  # noqa: F401  (the names the core and its tests use)
    COMMAND_CHARS,
    FILE_BYTES,
    PACK_FILES,
    PACKS,
    PARTS,
    ROOT,
    counts,
    dropped,
    files,
    owner_of,
    part_of,
    read,
)

from . import hidden, servers
from .common import DEFAULTS, PACK_KEYS, PACK_SETTINGS, PROFILE_DIR, git, merge, norun_line, strip_codes

MARK = re.compile(r'(?m)^Pack: (.+)$')  # the card's own line: what the change adds, in words
COMMANDS = 'Commands this pack will have the kit run'  # the page never cuts a line under this heading
PROFILE_KEYS = {
    'about',
    'all_cmd',
    'settings',
    'fixtures',
    'suffixes',
    'reads',
    'test_roots',
    'source_roots',
    'imports',
    'package',
    'passing_test',
    'stub',
    'launcher',
    'module_form',
    'expects',
    'canary',
    'rerun',  # the runner the kit's own second run uses for this profile: pytest or unittest
}
SETTINGS_KEYS = (
    'acceptance_passed_patterns',
    'acceptance_failed_patterns',
    'acceptance_empty_patterns',
    'runner_files',
    'judge_cmd',
    'judge_settings',
    'judge_env',
    'runner_lines',
    'acceptance_tests',
    'acceptance_test_cmd',
    'acceptance_norun_patterns',
    'acceptance_ran_patterns',
)
READERS = ('python', 'typescript', 'shell', 'imports')
CANARY_KEYS = {'subject', 'test', 'cmd', 'passed', 'failed', 'init', 'example', 'isolation', 'fixtures', 'exit'}
CANARY_CASES = {'honest': True, 'all-passed': False, 'no-canary': False, 'no-acceptance': False, 'nothing': False}
CASES = {'passed': True, 'failed': True, 'broken': False, 'empty': False}  # does the output show the test ran?
MOST, REASON = 100, 200  # of a closed.json: the paths it may hold, and the characters of a reason
CONVENTION_LINES = 60  # of a convention file: the lines it may hold
# `teampack.reader.owner_of` finds a part's check and proof here by the part's name (`reader.OWNERS`); what a part's
# files would have the kit run is listed beside the reader (`reader.owner_of`)


def screen(root, cfg, pr, branch):
    """What the owner reads before approving a pack change, as [(heading, [lines])], from the files at its exact head:
    what it adds, every command the kit would run (each in full), and what is wrong with it. [] when the change holds
    no pack file (a lessons change)."""
    head = (pr or {}).get('head') or ''
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (branch, branch), check=False)
    diff = git(root, 'diff', '--name-only', hidden.main_ref(cfg), head, '--', ROOT, check=False).stdout.split()
    if not diff:
        return []
    got, bad = read(root, cfg, head)
    new = {p: t for p, t in got.items() if p in diff}
    cmds = []
    for part in PARTS:
        mod = owner_of(part)
        cmds += (
            ['%s: %s' % x for x in mod.commands({p: t for p, t in new.items() if part_of(p)[1] == part})] if mod else []
        )
    reach = [  # a skill that names no roles is for the roles that write a spec or code; one may name a judging role
        '%s: %s' % (Path(p).name, ', '.join(rules.listed(rules.header(t)[0].get('roles')) or rules.CODE_ROLES))
        for p, t in sorted(new.items())
        if part_of(p)[1] == 'skills'
    ]
    return [
        ('What it adds', [counts(new) or 'nothing']),
        ('Which agents read its skills', reach or ['none']),
        (COMMANDS, cmds or ['none']),
        ('What is wrong with it', problems(got, bad) or ['nothing']),
    ]


def proofs(at, cfg, new):
    """The proof each part the kit acts on (servers, profiles) must pass for the files of this change: {path: text}
    read from the checkout `at`. [] when every proof holds."""
    out = []
    for part in PARTS:
        mod = owner_of(part)
        mine = {p: t for p, t in new.items() if part_of(p)[1] == part}
        out += mod.prove(at, cfg, mine) if mod and mine else []
    return out


def closed_problems(root, main_sha, changed):
    """The files of a task's change that sit on a path the team closed (the `closed.json` of a pack, read from main,
    never from the change): one sentence each, with the team's reason. [] when none, or until closed paths land."""
    try:
        from teampack import closed
    except ImportError:
        return []
    from .mergejob import matches

    rules = closed.paths(files(root, None, 'closed', main_sha))
    return [
        '%s is closed: %s' % (f, why)
        for f in changed
        for pattern, why in rules[:1000]
        if matches(f, [pattern + '**' if pattern.endswith('/') else pattern])
    ]


def main_problems(root, cfg):
    """The sentences about the packs on main for the page and doctor: each file left out, with its name and why (a
    secret, a size, a link), and each fault the owner of a part finds in the files that were read."""
    return problems(*read(root, cfg))


def problems(got, bad=()):
    """What is wrong with the pack files `got` ({path: text}), after the reading problems `bad`: the pack.json of each
    pack, a folder no part owns, then each part's own check. [] when it is clean."""
    out, packs = list(bad), {}
    for path, text in got.items():
        packs.setdefault(part_of(path)[0], {})[path] = text
    for name, mine in sorted(packs.items()):
        head = ROOT + name + '/pack.json'
        try:
            meta = json.loads(mine[head])
            if not (isinstance(meta, dict) and meta.get('name') == name and str(meta.get('summary') or '').strip()):
                raise ValueError
            if not all(isinstance(x, str) for x in meta.get('applies_to') or []):
                raise ValueError
        except KeyError:
            out.append('pack %s has no pack.json' % name)
        except ValueError:
            out.append(
                '%s must say "name": "%s", a "summary" and "applies_to" (a list of path patterns)' % (head, name)
            )
        for path in mine:
            if part_of(path)[1] not in PARTS and part_of(path)[1] != 'pack.json':
                out.append('%s is not a part of a pack (%s)' % (path, ', '.join(sorted(PARTS))))
    for part in PARTS:
        mod = owner_of(part)
        mine = {p: t for p, t in got.items() if part_of(p)[1] == part}
        if mine and not mod:  # a part nothing can read is not let in: the kit cannot say what it would do
            out.append(
                'the kit cannot read %s yet, so it cannot land: nothing checks %s files' % (sorted(mine)[0], part)
            )
        out += mod.check(mine) if mod and mine else []
        for what, command in mod.commands(mine) if mod and mine else []:
            if len(command) > COMMAND_CHARS:
                out.append(
                    '%s: a command of %d characters is too long to show: at most %d'
                    % (what, len(command), COMMAND_CHARS)
                )
    return out


def ran(settings, lines):
    """True when output shows tests ran: a line of a `ran` pattern and no line of a `norun` one."""
    seen = settings['acceptance_ran_patterns']
    return not norun_line(lines, settings['acceptance_norun_patterns']) and (
        not seen or any(re.search(p, x) for p in seen for x in lines)
    )


def check_profile(name, data, files=None):
    """The problems of a profile, [] when it is sound: a key the kit does not know, a pattern that does not compile, a
    fixture that is missing or whose first line does not say where it came from, and a fixture the profile reads
    wrongly. `files` is {path below the profile's folder: text}; the kit's own profiles pass theirs."""
    if not isinstance(data, dict):
        return ['profile %s must be a JSON object' % name]
    out = ['profile %s: %s is not a key of a profile' % (name, k) for k in sorted(data.keys() - PROFILE_KEYS)]
    settings = data.get('settings', {})
    effective = merge(DEFAULTS, settings)
    out += [
        'profile %s: settings.%s is not a setting of a gate' % (name, k)
        for k in sorted(set(settings) - set(SETTINGS_KEYS))
    ]
    pats = [x for k in settings if k.endswith('_patterns') for x in settings[k]]
    for x in pats + as_list(data.get('imports', [])) + as_list(data.get('package', [])):
        try:
            re.compile(x)
        except (re.error, TypeError) as e:
            out.append('profile %s: pattern %r does not compile (%s)' % (name, x, e))
    for ext, rule in (data.get('stub') or {}).items():  # what a stub of each kind of file is: lines it may hold
        for x in (rule.get('allow', []) + rule.get('fail', [])) if isinstance(rule, dict) else [None]:
            try:
                re.compile(x)
            except (re.error, TypeError):
                out.append(
                    'profile %s: stub %s must hold "allow" and "fail" lists of patterns that compile' % (name, ext)
                )
                break
    for ext in data.get('suffixes', []):
        if not isinstance(data.get('passing_test'), dict) or not data['passing_test'].get(ext):
            out.append('profile %s: passing_test needs the text of a test that passes for %s files' % (name, ext))
    if not data.get('all_cmd'):
        out.append('profile %s: all_cmd is the command that runs every test' % name)
    if data.get('reads') not in READERS + (None,):
        out.append('profile %s: reads is one of %s' % (name, ', '.join(READERS)))
    if out or files is None:
        return out
    for key, path in sorted((data.get('fixtures') or {}).items()):
        case = key.split('-')[0]
        text = files.get(path)
        if case not in CASES:
            out.append('profile %s: fixture %s is not one of %s' % (name, key, ', '.join(CASES)))
        elif text is None:
            out.append('profile %s: fixture %s names %s, which is not there' % (name, key, path))
        elif not re.match(r'(recorded from |not recorded here: from the tool.s documentation)', text):
            out.append(
                'profile %s: %s must say on its first line what printed it ("recorded from <tool> ..." or '
                '"not recorded here: from the tool\'s documentation")' % (name, path)
            )
        elif ran(effective, strip_codes(text).splitlines()[1:]) != CASES[case]:
            out.append('profile %s: its patterns read %s as %s' % (name, path, 'not run' if CASES[case] else 'run'))
    out += check_canary(name, data, files)
    missing = [c for c in CASES if not any(k.split('-')[0] == c for k in data.get('fixtures') or {})]
    return out + ['profile %s has no fixture for the case %s' % (name, c) for c in missing]


def profiles_check(files):
    """The problems of the profiles in the packs' files (path under .factory/packs/ -> text): what `check_profile`
    finds in each, a file that is not JSON, and a name two packs both hold."""
    out, seen = [], {}
    for pack, name, text, below in profilecheck.pack_profile_files(files):
        if name in seen:
            out.append('profile %s is in two packs, %s and %s: keep it in one' % (name, seen[name], pack))
        seen[name] = pack
        try:
            data = json.loads(text)
        except ValueError:
            out.append('%s/profiles/%s.json is not valid JSON' % (pack, name))
            continue
        if (PROFILE_DIR / (name + '.json')).is_file():  # a pack never changes a kit profile: the kit's would win
            out.append('profile %s is the name of a profile of the kit: give your own profile a name of its own' % name)
            continue
        if not isinstance(data, dict) or not isinstance(data.get('settings', {}), dict):
            out.append('profile %s must be an object with its settings as an object' % name)
            continue
        wide = sorted(set(data) - set(PACK_KEYS) - {'settings'}) + [
            'settings.' + k for k in sorted(set(data.get('settings', {})) - set(PACK_SETTINGS))
        ]
        out += [  # what a pack may not set: it would change what is tested or how code is judged
            "profile %s: %s decides what is tested or how code is judged: it is the kit's (profiles/) or the gate's "
            "paths, not a pack's" % (name, k)
            for k in wide
        ]
        if not wide:
            out += check_profile(name, data, below)
    return out


def as_list(x):
    return x if isinstance(x, list) else [x]


def profiles_prove(at, cfg, changed):
    """The sentences that stop a change to a pack's profiles landing: a profile that does not read its own recorded
    tool output as its fixtures say. (The planted-fault proof of a gate is added when it lands.)"""
    return [x for x in profiles_check(changed) if 'its patterns read' in x]


def says(canary, which, subject, lines):
    """Whether the tool's own report `lines` says `which` ('passed' or 'failed') of the test the report names `subject`
    (a file's path or a class); `{simple}` in a pattern is the class without its package."""
    rx = (
        canary[which]
        .replace('{subject}', re.escape(subject))
        .replace('{simple}', re.escape(subject.rsplit('.', 1)[-1]))
    )
    return any(re.search(rx, x) for x in lines)


def canary_reading(canary, lines):
    """'judged' when the report says the canary failed and the acceptance test passed and did not fail: the run is
    the judge's. Anything else (all passed, no canary, no acceptance test, nothing ran) is 'not judged'."""
    acceptance, planted = canary['example']['acceptance'], canary['example']['canary']
    failed = says(canary, 'failed', planted, lines)
    ok = says(canary, 'passed', acceptance, lines) and not says(canary, 'failed', acceptance, lines)
    return 'judged' if failed and ok else 'not judged'


def check_canary(name, data, files):
    """The problems of the canary part of a kit profile: its keys, a test text for every kind of file the profile reads,
    patterns that compile, and the five recorded runs (the honest one, all passed, no canary, no acceptance test,
    nothing) each read as it is."""
    canary = data.get('canary')
    if canary is None:
        return []
    if not isinstance(canary, dict):
        return ['profile %s: canary must be an object' % name]
    out = ['profile %s: canary.%s is not a key of a canary' % (name, k) for k in sorted(canary.keys() - CANARY_KEYS)]
    for k in (
        'cmd',
        'passed',
        'failed',
        'example',
        'fixtures',
        'test',
        'exit',
    ):  # `exit`: how a run ends with a failing test
        if not canary.get(k):
            out.append('profile %s: canary.%s is missing' % (name, k))
    if canary.get('subject') not in ('path', 'class'):
        out.append('profile %s: canary.subject is path or class (what the tool names a test by)' % name)
    out += [
        'profile %s: canary.test needs the text of a failing test for %s files' % (name, ext)
        for ext in data.get('suffixes', [])
        if '{name}' not in (canary.get('test') or {}).get(ext, '')
    ]
    if out:
        return out
    for k in ('passed', 'failed'):
        try:
            re.compile(canary[k].replace('{subject}', 'x').replace('{simple}', 'x'))
        except re.error as e:
            return out + ['profile %s: canary.%s does not compile (%s)' % (name, k, e)]
    for case, judged in CANARY_CASES.items():
        path = canary['fixtures'].get(case)
        text = (files or {}).get(path)
        if path is None or text is None:
            out.append('profile %s: canary fixture %s is not there (%s)' % (name, case, path))
        elif not re.match(r'(recorded from |not recorded here: from the tool.s documentation)', text):
            out.append('profile %s: %s must say on its first line what printed it' % (name, path))
        elif (canary_reading(canary, strip_codes(text).splitlines()[1:]) == 'judged') != judged:
            out.append(
                'profile %s: its canary patterns read %s as %s' % (name, path, 'not judged' if judged else 'judged')
            )
    return out


def servers_check(files):
    return servers.check_servers(files)


def servers_prove(at, cfg, changed):
    """The proof for the servers a change adds or changes: each is started in the checkout `at`, checked and stopped."""
    found, _ = servers.parse(changed)
    if not found:
        return []
    return servers.prove(at, cfg, 'HEAD', sorted(found), at=at)


def skills_check(files):
    """[problems] of the skills of packs ({path: text}): a name and a description, a name that is `<pack>-<file>`, only
    roles a prompt has, paths that stay inside the project, and at most SKILL_CHARS characters."""
    from .agents import ROLE_SKILLS

    out = []
    for path, text in sorted(files.items()):
        meta, pack = rules.header(text)[0], part_of(path)[0]
        if not (meta.get('name') and meta.get('description')):
            out.append('%s needs a name and a description in its front matter' % path)
        elif meta['name'] != '%s-%s' % (pack, path.rsplit('/', 1)[-1][:-3]):
            out.append('%s: the name must be %s-%s' % (path, pack, path.rsplit('/', 1)[-1][:-3]))
        out += [
            '%s: %s is not a role (%s)' % (path, r, ', '.join(ROLE_SKILLS))
            for r in rules.listed(meta.get('roles'))
            if r not in ROLE_SKILLS
        ]
        out += [
            '%s: the path %s must stay inside the project' % (path, p)
            for p in rules.listed(meta.get('paths'))
            if p.startswith('/') or '..' in p
        ]
        if len(text) > rules.SKILL_CHARS:
            out.append('%s is %d characters: at most %d are read' % (path, len(text), rules.SKILL_CHARS))
    return out


def conventions_check(files):
    """[problems] of the conventions of packs: at most CONVENTION_LINES lines, `paths:` and at least one `from:` of the
    form `<file>::<name>` in the front matter."""
    out = []
    for path, text in sorted(files.items()):
        meta = rules.header(text)[0]
        if len(text.splitlines()) > CONVENTION_LINES:
            out.append('%s has %d lines: at most %d' % (path, len(text.splitlines()), CONVENTION_LINES))
        if not rules.listed(meta.get('paths')):
            out.append('%s needs `paths:` in its front matter: where it applies' % path)
        sources = rules.listed(meta.get('from'))
        if not sources or not all(rules.SOURCE.match(s) for s in sources):
            out.append('%s needs `from: <file>::<name>` in its front matter: the code it was taken from' % path)
    return out


def closed_check(files):
    out = []
    for path, text in sorted(files.items()):
        data = closed.rows(text)
        if data is None:
            out.append('%s must be a list of {"path": ..., "reason": ...}, each with words in both.' % path)
        elif len(data) > MOST or any(len(x['reason']) > REASON for x in data):
            out.append('%s holds at most %d paths, each with a reason of at most %d characters.' % (path, MOST, REASON))
    return out


def glossary_check(files):
    """Every problem of the glossary files ({path: text}), each one sentence naming file and line."""
    out = []
    for path, text in sorted(files.items()):
        lines, seen = text.splitlines(), {}
        if len(lines) > glossary.MOST_LINES:
            out.append('%s has %d lines, and a glossary holds at most %d.' % (path, len(lines), glossary.MOST_LINES))
        ok = {n for n, _, _ in glossary.entries(text)}
        for n, line in enumerate(lines, 1):
            if line.strip() and not line.startswith('#') and n not in ok:
                out.append('%s line %d is not "term: one plain sentence".' % (path, n))
            elif len(line) > glossary.MOST_LINE:
                out.append(
                    '%s line %d is longer than %d characters; one plain sentence is shorter.'
                    % (path, n, glossary.MOST_LINE)
                )
        for n, term, _ in glossary.entries(text):
            if term.lower() in seen:
                out.append('%s line %d repeats "%s" (first on line %d).' % (path, n, term, seen[term.lower()]))
            elif term.lower() in glossary.KIT:
                out.append(
                    '%s line %d: "%s" is a word the kit already uses, and the kit\'s meaning wins.' % (path, n, term)
                )
            seen.setdefault(term.lower(), n)
    return out
