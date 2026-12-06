"""`factory install --tool NAME`: the flow skills and a short map, in the form and place each model tool reads.

Each skill in the kit's `skills/flow/` is written to `<skills_dir>/<skill name>/SKILL.md` with a last line that names
the kit version and the hash of what the kit wrote. That line is how the kit tells its own untouched file (safe to
update) from one edited by hand or written by someone else (reported, never overwritten, unless asked). A map of at
most one hundred lines goes between markers in the tool's instruction file; text outside the markers is never changed.
The kit never deletes a file of its own making except to undo itself.

An existing project's own rules come first. Unless the owner has recorded the decision that opens them (a file on main,
named by `rules_decision` in the settings), the kit writes only its own new files: it never touches an existing
instruction file and puts the skills in the user-level folder. After writing, the project's own checks
(`project_checks`) are run; one that passed before and fails now undoes everything written. The user-level folder is
shared by every project on the computer, so each stamp names the project and the kit version, and a newer set that
another project wrote is replaced only when the owner asks (`--take-over`).
"""

import hashlib
import json
import os
import re
from pathlib import Path

from chatstart import filesafe
from freshstart import repo as repo_words
from freshstart import words as fresh_words
from hostos import procs, shell, textio
from planning.formatting import format_file
from setupguard import guard as held

from sfk import __version__, words
from sfk.adapters import INSTALL_TARGETS, guard
from sfk.common import FactoryError, clean_env, config_path, git, owner_asks, refuse_inside_agent, run, shown
from sfk.leaks import safe
from sfk.plan import MAP_BEGIN

from . import firstrun

END = '<!-- factory-kit:end -->'
MAP_LINES = 100
STAMP = re.compile(r'\n<!-- factory-kit (\S+)(?: project:(\S+))? sha256:([0-9a-f]{64})(?: src:([0-9a-f]{64}))? -->\n\Z')
STAMPED_THEN_EDITED = re.compile(STAMP.pattern[: -len(r'\Z')])  # the kit's stamp with a person's lines after it
NAME = re.compile(r'^name:[ \t]*([A-Za-z0-9][A-Za-z0-9._-]*)[ \t]*$', re.M)
DESCRIPTION = re.compile(r'^description:[ \t]*(.+)$', re.M)
KIT = Path(__file__).resolve().parent.parent.parent
KIT_FILE = '.factory/kit'  # this computer's path of the kit, in one file git never takes; no tracked file holds it
POINTER = '$(cat %s)' % KIT_FILE  # what a skill says where the kit's folder is, in a sentence: the same on every clone
RUN = (  # the command line a skill or the map gives: one line for either tool's shell; words when the file is missing
    'K=$(cat %s 2>/dev/null); python3 "${K:?run factory install --tool NAME in this folder first}"/scripts/factory.py'
    % KIT_FILE
)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def kit_skills(kit=KIT):
    """{skill name: source text} for every flow skill of the kit, with the pointer to the kit's folder where the text
    says `$KIT` (a chat's shell forgets what it exported between commands, so the pointer is read from a file)."""
    out = {}
    for p in sorted((Path(kit) / 'skills' / 'flow').glob('*.md')):
        text = p.read_text(encoding='utf-8').replace('python3 $KIT/scripts/factory.py', RUN).replace('$KIT', POINTER)
        m = NAME.search(text.split('---')[1] if text.startswith('---') else '')
        if not m:
            raise FactoryError('%s has no name in its front matter' % p.name)
        if not DESCRIPTION.search(text.split('---')[1]):
            raise FactoryError('%s has no description in its front matter: a tool will not read it' % p.name)
        out[m.group(1)] = text if text.endswith('\n') else text + '\n'
    return out


def stamped(body, project='', src=None):
    """`body` with its stamp: version, digest as written, and the digest of the kit text if a formatter changed it."""
    return '%s\n<!-- factory-kit %s%s sha256:%s%s -->\n' % (
        body,
        __version__,
        ' project:%s' % project if project else '',
        digest(body),
        ' src:' + digest(src) if src not in (None, body) else '',
    )


def project_name(root, cfg):
    return re.sub(r'[^A-Za-z0-9._/-]', '_', str(cfg.get('repo') or Path(root).resolve().name))


def version_of(text):
    return tuple(int(x) for x in re.findall(r'\d+', str(text))[:4])


def rules_open(root, cfg):
    """True when the owner's decision that opens the project's own rules to the kit is on main (never the working
    tree, so a change cannot open its own rules)."""
    path = cfg.get('rules_decision')
    if not isinstance(path, str) or not path:
        return False
    ref = 'refs/remotes/origin/%s:%s' % (cfg.get('main') or 'main', path)
    return git(root, 'show', ref, check=False).returncode == 0


def set_up_as_existing(root, cfg):
    """An existing project, as set-up recorded it, whose rules have not been opened."""
    return cfg.get('project') == 'existing' and not rules_open(root, cfg)


def said_new(root):
    """True only when the settings file itself says `project: new`: what set-up writes for a new project. An older
    settings file with no such word, or one that says anything else, is not that."""
    try:
        return json.loads(config_path(root).read_text(encoding='utf-8')).get('project') == 'new'
    except (OSError, ValueError, AttributeError):
        return False


def guessed_existing(root, cfg):
    """An instruction file already there, in a project that has not said it is new and has no recorded decision that
    opens its rules, is an existing project's: the kit leaves that file alone, whatever settings file exists."""
    if rules_open(root, cfg) or said_new(root):
        return False
    files = [Path(root) / t['instructions'] for t in INSTALL_TARGETS.values()]
    return any(
        f.is_file() and MAP_BEGIN not in f.read_text(encoding='utf-8') for f in files
    )  # our own map in it: ours, not theirs


def closed(root, cfg):
    """Where the kit writes only its own new files: an existing project whose rules have not been opened."""
    return set_up_as_existing(root, cfg) or guessed_existing(root, cfg)


def target(root, cfg, tool):
    """(skills folder, instruction file), from the table with the config's override. A relative path must stay inside
    the project; an absolute one must be in the home folder."""
    table = dict(INSTALL_TARGETS, **(cfg.get('install_targets') or {}))
    if tool not in table:
        raise FactoryError('unknown tool %r (known: %s)' % (tool, ', '.join(sorted(table))))
    paths = []
    for key in ('skills_dir', 'instructions'):
        raw = table[tool].get(key)
        home = os.environ.get(table[tool].get('home_env') or '')
        if key == 'skills_dir' and home and tool not in (cfg.get('install_targets') or {}):
            paths.append(Path(home) / 'skills')  # the operator moved the tool's folder with its own variable
            continue
        if not isinstance(raw, str) or not raw:
            raise FactoryError('install_targets.%s.%s must be a path' % (tool, key))
        p = Path(raw).expanduser()
        if p.is_absolute():
            if Path.home() not in p.parents:
                raise FactoryError('%s: an absolute path must be inside the home folder' % raw)
        elif '..' in p.parts:
            raise FactoryError('%s: a path must stay inside the project' % raw)
        paths.append(p if p.is_absolute() else Path(root) / p)
    user = table[tool].get('user_skills_dir')
    if user and tool not in (cfg.get('install_targets') or {}) and closed(root, cfg):
        paths[0] = Path(user).expanduser()  # the project's own folders stay as they are
    return paths[0], paths[1]


def clashes(root, cfg, tool, kit=KIT):
    """The user's own skills that clash with the kit's, one line each: in the tool's user-level folder and in the folder
    the kit writes to (for a tool with one folder, that is the same folder)."""
    from chatstart import skillclash  # at the call: chatstart reads this module

    user = dict(INSTALL_TARGETS, **(cfg.get('install_targets') or {}))[tool].get('user_skills_dir')
    found = []
    for folder in dict.fromkeys(([Path(user).expanduser()] if user else []) + [target(root, cfg, tool)[0]]):
        found += [
            x
            for x in skillclash.report(
                folder,
                kit_skills(kit),
                shapes=shapes(root, cfg, kit, folder),
                tool=tool,
                writes=target(root, cfg, tool)[0],
            )
            if x not in found
        ]
    return found


def shapes(root, cfg, kit=KIT, folder=None):
    """{skill name: the body install writes at `folder`}: the kit's text through the project's formatter, run at the
    skill's own path as `Journal.write` runs it (a formatter may go by the path), the file put back as it was. A skill
    that is not there gets the kit's text."""
    skills, cmd = kit_skills(kit), cfg.get('format_cmd') or ''
    return {
        n: format_file(root, cmd, Path(folder) / n / 'SKILL.md', src, keep=False)
        if cmd and folder and (Path(folder) / n / 'SKILL.md').is_file()
        else src
        for n, src in skills.items()
    }


def holds_text(text, source):
    """True when every non-blank line of the kit's text is in the copy, in order, whatever the spacing: a formatter
    reflows, it does not replace sentences, so a hand-written body under the kit's stamp is not taken for it."""
    have = iter(' '.join(x.split()) for x in text.splitlines())
    return all(any(line == got for got in have) for line in (' '.join(x.split()) for x in source.splitlines()) if line)


def added_lines(text, source):
    """The lines of a copy that the kit's text does not have (its stamp left out, the spacing ignored): what another
    project's formatter added, so a person can see it."""
    have = {' '.join(x.split()) for x in source.splitlines()}
    got = (' '.join(x.split()) for x in STAMP.sub('', text).splitlines())
    return [x for x in got if x and x not in have]


def state_of(text, source, done=None, project=None):
    """missing | current | older | edited | foreign | other, for the text of a skill file under a kit skill's name.
    CURRENT only when the whole text equals what this kit writes for it now (`done`: the body after the formatter); a
    stamp marks what the kit wrote and is no proof of origin, so no field it states about itself is trusted. OLDER: the
    digest holds but the text is not the kit's current text (an older version, or the kit's text changed under the same
    version, or a text under a stamp made by hand): reported as out of date, and install replaces it, which is how an
    update arrives. OTHER: it names a newer version (never replaced without the owner's yes). EDITED: the stamp's digest
    does not match the text: reported, replaced only with `--force`. FOREIGN: no stamp at all. With `project` (doctor's
    own), a copy another project's install wrote is CURRENT when it is made from this version's kit text, whatever
    that project's formatter did to it: the two projects would otherwise report each other's copies as out of date."""
    m = STAMP.search(text)
    if not m:
        return 'edited' if STAMPED_THEN_EDITED.search(text) else 'foreign'
    if digest(text[: m.start()]) != m.group(3):
        return 'edited'
    if version_of(m.group(1)) > version_of(__version__):
        return 'other'
    if project and m.group(2) not in (None, project) and version_of(m.group(1)) == version_of(__version__):
        if (m.group(4) or m.group(3)) == digest(source) and holds_text(text, source):
            return 'current'
    return 'current' if text == stamped(done or source, m.group(2) or '', source) else 'older'


def state(path, source, done=None, project=None):
    return state_of(path.read_text(encoding='utf-8'), source, done, project) if path.is_file() else 'missing'


def states(root, cfg, tool, kit=KIT):
    skills_dir, _ = target(root, cfg, tool)
    done = shapes(root, cfg, kit, skills_dir)
    who = project_name(root, cfg)  # a copy another project's install wrote is judged by what it is made from
    return {name: state(skills_dir / name / 'SKILL.md', src, done[name], who) for name, src in kit_skills(kit).items()}


def map_block(skills, skills_dir, root='.'):
    lines = [
        '# Kilburn',
        'Skills for each step of the flow are installed in `%s`. Read the one for your step before you act.'
        % shown(skills_dir, root),
        "In them, every `factory` command is run as `%s COMMAND`, in the project's folder "
        "(`%s` names the kit's folder on this computer: `factory install --tool NAME` writes it)." % (RUN, KIT_FILE),
        '',
    ]
    room = MAP_LINES - len(lines) - 1
    for name, src in list(skills.items())[:room]:
        d = DESCRIPTION.search(src)
        lines.append('- `%s`: %s' % (name, (d.group(1) if d else '').strip()[:150]))
    if len(skills) > room:
        lines.append('- and %d more in the skills folder' % (len(skills) - room))
    return '\n'.join([MAP_BEGIN] + lines + [END]) + '\n'


def map_state(root, cfg, path, read):
    """What the project's file `path`, a tool's instruction file, is to the kit: 'own' when it is exactly the map
    install writes there today (nothing outside the block); 'older' when it is the markers with nothing but white
    space outside them and other text inside (an older copy of the kit's map, or forged: install writes it again);
    'mixed' when there is other text outside the markers (the owner's own lines beside the map); '' when it holds no
    markers or `path` is no tool's instruction file. `read()` gives the text, and is called only for such a path."""
    table = dict(INSTALL_TARGETS, **(cfg.get('install_targets') or {}))
    tools = [t for t, v in table.items() if v.get('instructions') == path]
    if not tools or MAP_BEGIN not in (text := read()):
        return ''
    t = text.strip()
    if not (t.startswith(MAP_BEGIN) and t.endswith(END) and (text.count(MAP_BEGIN), text.count(END)) == (1, 1)):
        return 'mixed'
    try:
        now = any(t == map_block(kit_skills(), target(root, cfg, tool)[0], root).strip() for tool in tools)
    except FactoryError:
        now = False
    return 'own' if now else 'older'


def with_block(text, block, begin=MAP_BEGIN, end=END):
    """`text` with `block` (which starts with `begin` and ends with `end`) in place of the one between the markers,
    or appended when the text has none. Refuses a broken pair. Text outside the markers is never changed."""
    a, b = text.count(begin), text.count(end)
    if (a, b) == (0, 0):
        return text + ('\n' if text and not text.endswith('\n\n') else '') + block if text else block
    if (a, b) != (1, 1) or text.index(begin) > text.index(end):
        raise FactoryError('a file has a broken pair of %s ... %s markers; fix it by hand' % (begin, end))
    head, rest = text.split(begin)
    return head + block.rstrip('\n') + rest.split(end, 1)[1]


class Journal:
    """What was written, so a write can be taken back: each path with the text it had (None: it did not exist)."""

    def __init__(self, root='.', cmd=''):
        self.root, self.cmd = root, cmd  # the project's formatter (`format_cmd`): every file written goes through it
        self.before = {}
        self.made = []  # the folders this journal created, outermost first

    def note(self, path):
        """Write down what is at `path` now, before something else writes it: `undo` then puts exactly that back."""
        path = Path(path)
        if path not in self.before:
            self.before[path] = path.read_text(encoding='utf-8') if path.is_file() else None
            held.before(path, self.before[path])  # written down before the file, so a killed run leaves the list
        missing = [p for p in reversed(path.parents) if not p.exists()]
        self.made += [p for p in missing if p not in self.made]

    def write(self, path, text):
        path = Path(path)
        self.note(path)
        m = STAMP.search(text)  # a skill is formatted first and stamped after, so the stamp matches what is on disk
        raw = text[: m.start()] if m else text
        held.will(path, raw)  # the formatter writes the file first: that text's hash is down before it does
        done = format_file(self.root, self.cmd, path, raw, keep=False)
        final = stamped(done, m.group(2) or '', text[: m.start()]) if m else done
        held.will(path, final)  # its hash is written down before the file is
        filesafe.put(self.root, path, final)  # no link followed: a folder that is one is refused

    def undo(self):
        for path, old in self.before.items():
            if old is None:
                path.unlink(missing_ok=True)
            else:
                filesafe.put(self.root, path, old)
        for folder in reversed(self.made):  # only the folders it made, innermost first, while they are empty
            try:
                folder.rmdir()
            except OSError:
                pass
        self.before, self.made = {}, []
        held.undo()  # and what set-up wrote outside the journal (the digest, the exclude file)


def undone(journal, out, what):
    """A run that ended part way (an error, Ctrl-C, the terminate or the hang-up signal): everything it wrote is put
    back, and the owner is told in words that nothing was kept."""
    journal.undo()
    out(
        words.say(
            '%s was stopped part way' % what,
            held.nothing_kept('Nothing in your project was kept: your project is as it was before'),
            'Run it again when you are ready',
        )
    )


SAID = {}  # what each project check last printed: the words of a refusal show the end of it


def check_results(root, cfg):
    """{command: passed} for the project's own checks (`project_checks`)."""
    out = {}
    for cmd in cfg.get('project_checks') or []:
        r = run(
            shell.argv(cmd),
            cwd=str(root),
            env=clean_env(),
            timeout=float(cfg.get('test_timeout_minutes') or 30) * 60,
        )
        out[cmd] = r.returncode == 0
        SAID[cmd] = safe(' '.join(((r.stdout or '') + (r.stderr or '')).split()[-40:]), 300, markup=False)
    return out


def broken_checks(root, cfg, before):
    """The project's own checks that passed before and fail now and fail again when run once more: a check that passes
    the second time is a flaky check, and nothing here broke it."""
    now = check_results(root, cfg)
    red = [cmd for cmd, ok in before.items() if ok and not now.get(cmd, False)]
    again = check_results(root, dict(cfg, project_checks=red)) if red else {}
    return [cmd for cmd in red if not again[cmd]]


def put_back_message(broken, what):
    return (
        'The %s broke your own check "%s". I put everything back, so nothing was changed. '
        'Its last words were: %s. '
        'Fix that check or take it out of the list of your own checks, then run it again.'
        % (what, '", "'.join(broken), '; '.join(SAID.get(cmd) or 'nothing' for cmd in broken))
    )


def install(root, cfg, tool, force=False, kit=KIT, out=print, take_over=False, set_up=True):
    """Write what is missing or older; with `force`, also a skill the kit wrote and a person edited. A file the kit did
    not write is never touched. A project check that turns red undoes it all. Returns {skill name: what happened}."""
    where = target(root, cfg, tool)[0]
    repo_words.stop(root, cfg.get('repo') or '', '', out, True)  # which repository, and whether this is its folder
    firstrun.before_writing(root, where, set_up, out)  # no settings: refused; a folder outside the project: said
    out(fresh_words.folders_line([(where, Path(root).resolve() not in where.resolve().parents)]))
    with held.session(root, 'install', out):  # one at a time in a folder, and a list of what it writes
        return _guarded_install(root, cfg, tool, force, kit, out, take_over)


def _guarded_install(root, cfg, tool, force, kit, out, take_over):
    before = check_results(root, cfg)
    red = [cmd for cmd, ok in before.items() if not ok]
    if red:  # said once, up front: a check that was red before install cannot show whether install broke anything
        out(
            words.say(
                'Your own check "%s" was already failing before install' % '", "'.join(red),
                'So install cannot tell whether it broke that check',
                'Fix that check when you can; install goes on and still guards the checks that pass',
            )
        )
    journal = Journal(root, cfg.get('format_cmd') or '')
    try:
        with guard(lambda _: None, also=(procs.HANGUP,)):  # Ctrl-C, the terminate and the hang-up signal end it here
            done = _install(root, cfg, tool, force, kit, out, take_over, journal)
    except BaseException:  # an error part way (a full disk) leaves nothing half written
        undone(journal, out, 'Install')
        raise
    broken = broken_checks(root, cfg, before)
    if broken:
        journal.undo()
        raise FactoryError(put_back_message(broken, 'install'))
    written = list(done.values()).count('written')  # counts only once the checks have passed
    out('install %s: %d written, %d kept' % (tool, written, len(done) - written))
    return done


def exclude_locally(root, lines):
    """`lines` in the project's own `info/exclude` (never tracked, and read by git from now on): what install writes and
    must not be committed, before set-up has written the project's .gitignore."""
    r = git(root, 'rev-parse', '--git-path', 'info/exclude', check=False)
    path = Path(root) / r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    old = path.read_text(encoding='utf-8') if path and path.is_file() else ''
    new = [x for x in lines if x not in old.splitlines()]
    if path and new:
        path.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(path, old + '\n' * bool(old and not old.endswith('\n')) + '\n'.join(new) + '\n')
        from freshstart import madeby  # at the call: what the kit added, and only that, is what uninstall removes

        madeby.note_exclude(root, new)


def _install(root, cfg, tool, force, kit, out, take_over, journal):
    skills_dir, instructions = target(root, cfg, tool)
    skills = kit_skills(kit)
    project = project_name(root, cfg)
    leave_rules = closed(root, cfg)
    old = instructions.read_text(encoding='utf-8') if instructions.is_file() else ''
    new = old if leave_rules else with_block(old, map_block(skills, skills_dir, root))  # refuses a broken pair first
    done_as = shapes(root, cfg, kit, skills_dir)  # the text install writes at each path, to be compared whole
    found = {name: state(skills_dir / name / 'SKILL.md', src, done_as[name]) for name, src in skills.items()}
    others = sorted(n for n, s in found.items() if s == 'other')
    if others and not take_over:
        m = STAMP.search((skills_dir / others[0] / 'SKILL.md').read_text(encoding='utf-8'))
        raise FactoryError(fresh_words.newer_kept(others, m.group(2), m.group(1), skills_dir / others[0] / 'SKILL.md'))
    if others:  # the owner's typed yes, at a terminal, and never inside an agent's run
        refuse_inside_agent('install --take-over')
        owner_asks('replace the skills of a newer kit', 'take over')
    done = {}
    for name, src in skills.items():
        path, s = skills_dir / name / 'SKILL.md', found[name]
        if s in ('missing', 'older', 'other') or (force and s == 'edited'):
            journal.write(path, stamped(src, project))
            done[name] = 'written'
        else:
            done[name] = s
            if s == 'edited':
                out('kept    %s was edited by hand (--force replaces it)' % name)
            if s == 'foreign':
                out(fresh_words.yours_wins(name, skills_dir))
    here = Path(root) / KIT_FILE
    if (
        not here.is_file() or here.read_text(encoding='utf-8') != str(Path(kit).resolve()) + '\n'
    ):  # a second install changes nothing
        journal.write(here, str(Path(kit).resolve()) + '\n')
    mine = [
        Path(skills_dir / n).resolve().relative_to(Path(root).resolve())
        for n in skills
        if Path(root).resolve() in (skills_dir / n).resolve().parents
    ]
    exclude_locally(root, ['/' + KIT_FILE] + ['/%s/' % x for x in mine])  # ignored from the moment install writes
    if git(root, 'check-ignore', '-q', KIT_FILE, check=False).returncode:  # a rule of the project un-ignores it
        out(
            "Git would take %s, which holds this computer's path of the kit: a rule in your .gitignore un-ignores it. "
            "Add the line %s to the end of your .gitignore, then run install again; the kit's own scan before a post "
            'would also refuse a change that carries the path' % (KIT_FILE, KIT_FILE)
        )
    if leave_rules:
        if instructions.is_file():
            why = (
                'this looks like an existing project (nothing says it is new, and its rules are not open to the kit)'
                if guessed_existing(root, cfg)
                else "it is the project's own"
            )
            out('kept    %s is left alone: %s, so no map is added' % (instructions.name, why))
    elif new != old:
        journal.write(instructions, new)
    for line in clashes(root, cfg, tool, kit):
        out('PROBLEM ' + line)
    return done


def known_commands():
    """The names of the commands the kit has, read from where it defines them."""
    names = set()
    for where in ('scripts/factory.py', 'scripts/commandline/parser.py'):  # the parsers moved out of factory.py
        names.update(re.findall(r"add_parser\(\s*'([\w-]+)'", (KIT / where).read_text(encoding='utf-8')))
    return names


def leftovers(root, cfg, tool, kit, out):
    """What an older kit left behind: commands the instruction file names that the kit no longer has, and kit skills
    in the folder that are not in this set. Information only: the kit deletes nothing."""
    skills_dir, instructions = target(root, cfg, tool)
    if instructions.is_file():
        have = known_commands()
        named = re.findall(r'`factory(?:\.py)? ([a-z][a-z-]*)', instructions.read_text(encoding='utf-8'))
        for cmd in sorted(set(named) - have):
            out('warn    %s names the command `factory %s`, which the kit no longer has' % (instructions.name, cmd))
    if skills_dir.is_dir():
        ours = set(kit_skills(kit))
        for p in sorted(skills_dir.glob('*/SKILL.md')):
            if p.parent.name not in ours and STAMP.search(p.read_text(encoding='utf-8')):
                out(
                    'warn    %s: skill %s is from an older set of the kit and is not in this one'
                    % (tool, p.parent.name)
                )


def other_folders(root, cfg, tool):
    """Every other folder this tool reads skills from: the project's own and the user's, besides the one the kit
    writes to now."""
    table = dict(INSTALL_TARGETS, **(cfg.get('install_targets') or {}))[tool]
    here = target(root, cfg, tool)[0]
    found = []
    for raw, base in (
        (table.get('skills_dir'), Path(root)),
        (table.get('project_skills_dir'), Path(root)),
        (table.get('user_skills_dir'), None),
    ):
        if not isinstance(raw, str) or not raw:
            continue
        p = Path(raw).expanduser()
        p = p if p.is_absolute() or base is None else base / p
        if p != here and p not in found:
            found.append(p)
    return found


def older_elsewhere(root, cfg, tool, kit, out):
    """Skills of an older kit in another folder this tool reads: it would take guidance from both. Returns the number
    reported, each as a problem in words."""
    n = 0
    sources = kit_skills(kit)
    for folder in other_folders(root, cfg, tool):
        done_as = shapes(root, cfg, kit, folder)
        for p in sorted(folder.glob('*/SKILL.md')) if folder.is_dir() else []:
            src = sources.get(p.parent.name)
            m = STAMP.search(p.read_text(encoding='utf-8'))
            if m and (src is None or state(p, src, done_as.get(p.parent.name)) == 'older'):
                n += 1
                out(
                    words.problem(
                        "An older set of the kit's skills is in %s, a folder %s reads (skill %s)"
                        % (folder, tool, p.parent.name),
                        'That tool takes guidance from it that no longer matches this kit',
                        'Install the current set for %s with the take-over choice, then run doctor again' % tool,
                    )
                )
    return n


def doctor(root, cfg, out=print, kit=KIT):
    """One report per tool; returns the number of problems."""
    bad = 0
    for tool in sorted(dict(INSTALL_TARGETS, **(cfg.get('install_targets') or {}))):
        skills_dir, instructions = target(root, cfg, tool)
        leftovers(root, cfg, tool, kit, out)
        bad += older_elsewhere(root, cfg, tool, kit, out)
        mapped = instructions.is_file() and MAP_BEGIN in instructions.read_text(encoding='utf-8')
        clash = clashes(root, cfg, tool, kit)
        bad += len(clash)
        for line in clash:
            out('PROBLEM ' + line)
        stamped = skills_dir.is_dir() and any(
            STAMP.search(p.read_text(errors='replace', encoding='utf-8')) for p in skills_dir.glob('*/SKILL.md')
        )
        if not stamped and not mapped:  # a folder of the owner's own skills only is not the kit's
            out('info    %s: kit skills not installed (run `factory install --tool %s`)' % (tool, tool))
            continue
        st = states(root, cfg, tool, kit)
        for name, s in sorted(st.items()):
            if s in ('missing', 'older'):
                bad += 1
                out(
                    words.problem(
                        'The %s skill %s for %s is %s'
                        % ('kit', name, tool, 'missing' if s == 'missing' else 'out of date'),
                        'That tool will not have the guidance for its step',
                        "Install the kit's skills for %s (set-up offers it), then run doctor again" % tool,
                    )
                )
        who, src = project_name(root, cfg), kit_skills(kit)
        for name, s in sorted(st.items()):  # a copy another project wrote counts as current: what it added is shown
            path = skills_dir / name / 'SKILL.md'
            m = s == 'current' and path.is_file() and STAMP.search(path.read_text(errors='replace', encoding='utf-8'))
            if (
                m
                and m.group(2) not in (None, who)
                and (extra := added_lines(path.read_text(errors='replace', encoding='utf-8'), src[name]))
            ):
                from freshstart.newhome import plain  # what a file holds is never printed as it came

                out(
                    'info    %s: the copy of %s that project %s installed holds %d line(s) the kit does not: %s'
                    % (tool, name, plain(m.group(2))[:40], len(extra), '; '.join(plain(x[:80]) for x in extra[:3]))
                )
        others = sorted(n for n, s in st.items() if s == 'other')
        if others:
            out(
                'info    %s: %d skills in this shared folder were put there by a newer version of the kit, perhaps for '
                'another project: update the kit, or install here with --take-over to replace them'
                % (tool, len(others))
            )
        if not clash and set(st.values()) == {'current'}:
            out('ok      %s: %d skills in place at kit %s' % (tool, len(st), __version__))
    return bad
