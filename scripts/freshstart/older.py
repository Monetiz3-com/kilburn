"""An older install, or a settings file that is not the kit's own: named, and never read as the owner's answers."""

import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path

from chatstart import endings
from hostos import textio
from setupguard import guard

from sfk import approvals, common, setupstops
from sfk.common import DEFAULTS, FactoryError
from sfk.common import run as run_command

from . import surfacenames

NAMED = 8  # the names `readers` and `facts` give before they say "and more"
INSTRUCTIONS = surfacenames.PATTERN  # the names of the files that instruct an agent: the one list of the gate
CHECK_DIRS = ('test', 'tests', 'spec', 'specs', '__tests__', 'scripts', '.github/workflows')  # where the checks live
CHECK_FILES = ('Makefile', 'GNUmakefile', 'justfile', 'package.json', 'tox.ini', 'noxfile.py', 'Rakefile', '*.mk')
NOTES = ('timed_job_runs', 'timed_job_why', 'timed_outside')  # what `facts` says beside the hazards, not as one
MERGE_HOOKS = (  # the git hooks that act when work is committed, merged, pulled, checked out or sent
    'prepare-commit-msg commit-msg post-checkout post-rewrite post-commit post-merge pre-merge-commit pre-push '
    'reference-transaction'
).split()


def digest(cfg):
    """The stamp: a digest of the file's own content without the stamp field, so a stamp cannot be copied onto
    another file's values."""
    body = {k: v for k, v in cfg.items() if k != 'kit_setup'}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def kept_path(root):
    """Where set-up keeps its copy of the digest, where the settings file cannot write: inside the git folder, else
    the records folder beside the project."""
    git_dir = run_command(['git', '-C', str(root), 'rev-parse', '--absolute-git-dir']).stdout.strip()
    folder = Path(git_dir) if git_dir else Path(root).parent / '.factory-records' / Path(root).resolve().name
    return folder / 'kit-setup-digest'


def keep(root, body):
    """Set-up's copy of the digest of the file it wrote: a hint that a set-up was started here, trusted for nothing
    (anything that runs as the owner can write it). Where the owner is at a terminal, their yes also confirms the
    address `origin` has (`confirm`)."""
    guard.write(kept_path(root), digest(body) + '\n')  # and into the marker
    if sys.stdin and sys.stdin.isatty():
        try:
            approvals.keyed(body, root)  # the owner's key first (never replaced), so the yes can be sealed with it
            confirm(root, Path(root) / body['approval_store'])
        except (FactoryError, KeyError, OSError):
            pass  # no key yet, or an agent's run: the address is confirmed at the next set-up


def sign(root, body):
    """A settings body as set-up writes it: stamped, and the digest kept."""
    keep(root, stamp(body))
    return body


def address(root):
    """The address `origin` has here (an agent can rewrite it, so it is checked against what the owner confirmed)."""
    return run_command(['git', '-C', str(root), 'remote', 'get-url', 'origin']).stdout.strip()


HOSTING = ('github.com', 'gitlab.com', 'bitbucket.org', 'codeberg.org')  # their ssh and https ports differ


def normal(url):
    """host/owner/name in lower case: a slash, `.git`, https, ssh or the scp form of one repository are the same. The
    port is kept for a host that is not a well-known hosting service (two services on one host differ)."""
    url = re.split(r'[?#]', url.strip())[0]
    scheme = re.match(r'[a-z][a-z0-9+.-]*://', url, re.I)
    auth, _, path = (url[scheme.end() :] if scheme else url.replace(':', '/', 1)).partition('/')
    host = auth.rsplit('@', 1)[-1].lower()
    host = host.split(':')[0] if host.split(':')[0] in HOSTING else host
    return re.sub(r'(?:\.git)?/*$', '', '%s/%s' % (host, path)).lower()


def shown(url):
    """An address as it is said to the owner: no login, no query string, no fragment."""
    return common.hide_login(re.split(r'[?#]', url)[0])


def anchor(root):
    """(the confirmed-addresses file beside the owner's key, the project's real path, the address's fingerprint)."""
    top = str(Path(root).resolve())
    return (
        approvals.key_file(top).parent / 'origins.json',
        top,
        hashlib.sha256(normal(address(root)).encode()).hexdigest(),
    )


def _seal(key, *parts):
    return hmac.new(Path(key).read_bytes(), '\0'.join(parts).encode(), 'sha256').hexdigest()


def confirm(root, store):
    """The owner's yes to the address `origin` has, sealed with the owner's key (that of `store`) and kept beside it."""
    common.refuse_inside_agent('origin address')
    file, top, found = anchor(root)
    key, text = approvals.key_file(store), shown(address(root))
    if not key.is_file():
        raise FactoryError(approvals.NO_KEY)
    data = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}
    data[top] = {
        'store': str(Path(store).resolve()),
        'address': found,
        'shown': text,
        'mark': _seal(key, top, found, text),
    }
    file.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(file, json.dumps(data))


CONFIRM = 'run set-up again and say yes at its question'


def default_store(root):
    """Where set-up keeps the approval records of a project, unless the owner names another place."""
    top = Path(root).resolve()
    return top.parent / '.factory-records' / top.name / 'approvals'


def address_problem(root):
    """'' when `origin` has the address the owner confirmed (or none is confirmed and no key exists yet: the first
    set-up); else the sentence. Only the file beside the owner's key is read."""
    file, top, here = anchor(root)
    now = shown(address(root))
    try:
        got = json.loads(file.read_text(encoding='utf-8')).get(top)
    except (OSError, ValueError, AttributeError):
        got = None
    if got is None:
        return (
            'the address of origin, %s, was never confirmed: %s' % (now, CONFIRM)
            if approvals.key_file(default_store(root)).is_file()
            else ''
        )
    try:
        ok = hmac.compare_digest(
            _seal(approvals.key_file(got['store']), top, got['address'], got['shown']), got['mark']
        )
    except (OSError, KeyError, TypeError):
        ok = False
    if ok and got['address'] == here:
        return ''
    return 'origin is %s, and you confirmed %s: %s' % (
        now,
        got.get('shown') if ok else 'an address that cannot be read',
        CONFIRM,
    )


def repo_question(root, named):
    """The sentence set-up asks where the owner named `owner/name`, or a refusal (nothing asked) if `origin` differs."""
    if normal(address(root)).partition('/')[2] != named.strip().strip('/').lower():
        raise FactoryError(
            'origin is %s, and you named %s: not the same repository, so nothing was asked or written. If the address '
            'is the one you mean, %s' % (shown(address(root)), named, CONFIRM)
        )
    return 'Your remote is %s. Is this the repository you mean? (type y or n)' % shown(address(root))


def remote_head(root):
    """(name, tip) of the origin's default branch as the remote itself says it, or (None, None) when the remote cannot
    be asked or the local `origin/HEAD` says another branch: a local ref is something an agent can repoint."""
    if sys.stderr and sys.stderr.isatty():
        print(
            'asking the remote at %s ...' % shown(address(root)) if address(root) else 'this folder has no remote',
            file=sys.stderr,
        )
    got = run_command(['git', '-C', str(root), 'ls-remote', '--symref', 'origin', 'HEAD'], timeout=20)
    found = re.search(r'^ref: refs/heads/(\S+)\tHEAD\n(\w+)\tHEAD$', got.stdout, re.M) if got.returncode == 0 else None
    if not found or '..' in found.group(1) or not re.fullmatch(r'[\w][\w./-]*', found.group(1)):
        return None, None
    name, tip = found.groups()
    local = run_command(['git', '-C', str(root), 'symbolic-ref', '-q', 'refs/remotes/origin/HEAD']).stdout.strip()
    return (None, None) if local and local != 'refs/remotes/origin/' + name else (name, tip)


def trunk(root):
    """The origin's default branch as the remote says it, never from the file judged; None when not sure."""
    return remote_head(root)[0]


def written_here(root, cfg):
    """True when set-up on this computer wrote this very file (the kept copy agrees): a hint for an undo that asks
    first, never a reason to believe the file."""
    try:
        return cfg.get('kit_setup') == digest(cfg) == kept_path(root).read_text(encoding='utf-8').strip()
    except OSError:
        return False


def stamped(root, cfg, path):
    """True when the file is the kit's own: its stamp is the digest of its content, `origin` has the address the owner
    confirmed, and the tip of the origin's default branch (as the remote says it) holds the identical file. A copy of
    the digest kept on this computer is trusted for nothing."""
    from sfk import tasks  # at the call: `tasks` reads settings that this module's callers load

    mine = cfg.get('kit_setup')
    if not isinstance(mine, str) or mine != digest(cfg):
        return False
    if address_problem(root):
        return False  # `origin` was repointed since the owner confirmed it
    name, tip = remote_head(root)
    if not name:
        return False
    here = run_command(['git', '-C', str(root), 'rev-parse', '--verify', '-q', 'refs/remotes/origin/' + name])
    try:
        rel = str(Path(path).resolve().relative_to(Path(root).resolve()))
        theirs = json.loads(tasks.show(root, 'refs/remotes/origin/' + name, rel) or '')
    except ValueError:
        return False
    same = isinstance(theirs, dict) and theirs.get('kit_setup') == mine and digest(theirs) == mine
    return same and here.stdout.strip() == tip


def readers(root, path):
    """The project's own tracked files that name the settings file's path (its scripts, its tests, its workflows), and
    "and more" when the list was cut."""
    try:
        rel = str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        raise FactoryError(
            'The folder of your settings, %s, is a link to somewhere outside the project, so I did not read it: make '
            'it a real folder inside the project and run set-up again' % path
        ) from None
    found = grep(root, surfacenames.ere(rel), exclude=(rel, '.factory/'))
    return found[:NAMED] + ['and more'] * (len(found) > NAMED)


def grep(root, pattern, within=(), exclude=()):
    """The tracked files that hold the pattern (an extended expression), sorted: one search, so a big project is read
    whole and no file is opened here."""
    spec = ['--', *(within or ('.',)), *(':(exclude)' + x for x in exclude)]
    out = run_command(['git', '-C', str(root), 'grep', '-l', '-z', '-I', '-E', '-e', pattern, *spec]).stdout
    return sorted(x for x in out.split('\0') if x)


def hook_dirs(root):
    """The folders whose files git runs as hooks: the hooks folder of the common git folder (a linked work tree has
    its own git folder, the hooks are in the common one), the path in `core.hooksPath` read from the config files
    themselves, the project's and the user's own (the kit's git runner blanks the setting), `.githooks` and `.husky`.
    A path is expanded (`~`) and resolved from the work tree."""
    top = Path(root).resolve()
    common_dir = (top / run_command(['git', '-C', str(top), 'rev-parse', '--git-common-dir']).stdout.strip()).resolve()
    out = [common_dir / 'hooks']
    own = Path(os.environ.get('XDG_CONFIG_HOME') or '~/.config') / 'git' / 'config'
    for config in (common_dir / 'config', common_dir / 'config.worktree', Path('~/.gitconfig'), own):
        config = config.expanduser()
        got = run_command(['git', 'config', '--file', str(config), '--get', 'core.hooksPath']).stdout.strip()
        if got:
            out.append((top / os.path.expanduser(got)).resolve())
    return list(dict.fromkeys(out + [top / '.githooks', top / '.husky']))


def live(path):
    """A git hook file that git runs: a file with its execute bit set (git ignores one without it); husky's files are
    run by its own stub, whatever their bit."""
    return path.is_file() and (os.access(path, os.X_OK) or path.parent.name == '.husky')


def facts(root, cfg, older):
    """The named facts of the old way that this tool finds, for the call table: {name: what was found}, only the names
    found. `older_install`: a settings file that is not set-up's own; `timed_job_writes`: workflows on a timer that
    nothing shows harmless; `merge_hooks`: git hooks that act on a merge or a push; `checks_read_instruction_files`:
    the project's own tests, scripts, workflows and build files that name an instruction file."""
    from onboarding import setup

    from . import scripthop, timed

    writes, runs, whys = timed.split(root, cfg, [w for w, _ in setup.timed_mergers(root)])
    hooks = [h for h in MERGE_HOOKS if any(live(d / h) for d in hook_dirs(root))]
    where = [':(glob)**/%s/**' % d for d in CHECK_DIRS] + [':(glob)**/' + f for f in CHECK_FILES]
    hop = [':(literal)' + p for p in scripthop.followed(root)]  # the scripts a workflow or package script runs
    reads = sorted({*grep(root, INSTRUCTIONS, within=where), *(grep(root, INSTRUCTIONS, within=hop) if hop else ())})
    reads = reads[:NAMED] + ['and more'] * (len(reads) > NAMED)
    found = {
        'older_install': bool(older),
        'timed_job_writes': writes,
        'timed_job_runs': runs,
        'timed_job_why': whys,
        'timed_outside': timed.outside(root),
        'merge_hooks': hooks,
        'checks_read_instruction_files': reads,
    }
    return {k: v for k, v in found.items() if v}


def _main_says(root, current, name):
    """What the settings on main hold for a sandbox key, or None: the owner's recorded word is main's, not a file's."""
    from sfk import tasks

    raw = tasks.show(root, 'refs/remotes/origin/' + str(current.get('main') or 'main'), '.factory/config.json')
    try:
        return ((json.loads(raw).get('sandbox') or {}).get(name)) if raw else None
    except (ValueError, AttributeError):
        return None


def look(root, path, current, out):
    """(what the questions start from, the old values found and not used). A file that holds settings and is not
    stamped is an older install, or the project's own: its values are shown and never taken as answers."""
    if current and current.get('kit_setup'):  # the remote is asked below: say at which address, login hidden
        out('I am asking the remote at %s whether it holds this file' % shown(address(root)))
    if not current or stamped(root, current, path):
        return current, {}
    mine = {k: v for k, v in current.items() if k not in DEFAULTS or k == 'own_keys'}
    if isinstance(
        current.get('sandbox'), dict
    ):  # the container the owner named is kept; where it runs only as main says
        mine['sandbox'] = {k: v for k, v in current['sandbox'].items() if k != 'where'}
        if (here := current['sandbox'].get('where')) and here == _main_says(root, current, 'where'):
            mine['sandbox']['where'] = here
    old = {k: v for k, v in current.items() if k not in mine}
    who = readers(root, path)
    alone = set(facts(root, current, True)) - set(NOTES) == {'older_install'}
    out(
        'I found an existing project with settings of an older install, or of your own, in %s: they were not written '
        'by this set-up, so I do not take them as your answers (each is shown beside its question as found, not used)'
        % (path.name if hasattr(path, 'name') else path)
    )
    who and out(endings.old_tests(who)[0])
    if alone:
        out(
            'Nothing else of an older way is found beside it, so this is an upgrade in place: the project stays where '
            'it is, and its settings are asked again, never taken'
        )
    return mine, old


def beside(old, key):
    """The old value of a setting, said beside its question (never a value that looks like a secret)."""
    if key not in old:
        return ''
    value = old[key]
    if isinstance(value, list) and value and all(isinstance(x, str) for x in value) and re.search('cmd|command', key):
        value = ' '.join(
            x if re.fullmatch(r'[\w./=:@%+,-]+', x) else repr(x) for x in value
        )  # a command, as it is typed
    return ' (found, not used: %s)' % said(value, 60)


def holds_secret(value):
    """True when a value looks like a secret: it is never printed back, only its key."""
    from sfk import leaks

    return any(k == 'secret' for k, _ in leaks.scan_text(json.dumps(value, default=str), [], 'builtin'))


def sayable(value):
    """The value as it may be said: itself, or that it looks like a secret."""
    if holds_secret(value):
        return 'a value that looks like a secret, not shown'
    if isinstance(value, dict):  # in words, never as the program's own brackets and quotes
        return '; '.join('%s: %s' % (k, sayable(v)) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return ', '.join(sayable(v) for v in value)
    return str(value)


def said(value, room=200):
    """A value of an older settings file as one clean line: as `sayable` says it, a line break or a tab a space, any
    other control character as `\\xNN`, runs of white space one, the ends trimmed, and cut (at a word, with the number
    of characters left out) only after all that."""
    text = ''.join('\\x%02x' % ord(c) if ord(c) < 32 or ord(c) == 127 else c for c in ' '.join(sayable(value).split()))
    if len(text) <= room:
        return text
    kept = text[:room].rsplit(' ', 1)[0] or text[:room]
    return '%s ... (%d more characters)' % (kept, len(text) - len(kept))


def stamp(body):
    """The file set-up writes carries its stamp (the digest of its content), so a second run reads it as its own."""
    body['kit_setup'] = digest(body)
    return body


def restamp(body):
    """A settings body another writer changed (the settings pull request of adopt, a choice): stamped again when it
    carried a stamp, so that what the owner merges is still the kit's own file."""
    return stamp(body) if body.get('kit_setup') else body


def changes(old, body):
    """One line for each old setting that the file about to be written changes or leaves out: set-up never rewrites a
    value without saying the old one and the new one, and the write is asked."""
    lines = [
        '  %s: found %s, now %s' % ((k, *endings.around(said(v), said(body[k]) if k in body else 'the default')))
        if not (holds_secret(v) or holds_secret(body.get(k)))
        else '  %s: changed (a value that looks like a secret is not shown)' % k
        for k, v in old.items()
        if body.get(k) != v
    ]
    head = ['\nThese settings of the older file are changed by what I write (nothing is written until you say yes):']
    return head * bool(lines) + lines


def old_master(root):
    """The project's own file where the kit's master document goes, or None: the seam where a new home moves it to
    `docs/history/old-way/` (a later task); set-up in place never moves, replaces or writes at that path."""

    from sfk import plan

    return Path(root) / plan.PRD if plan.master_collision(root) else None


MASTER_LOOK = (
    'This project has its own file at docs/program/PRD.md, where the kit keeps its master requirements document: '
    'set-up shows the two marker lines it would add (at the end of the file, or under a heading you name), asks for '
    'one typed yes, writes them and goes on; nothing else in the file changes.'
)


def master_stop(root, out, ask=input):
    """Set-up's first check, before any question: a project's own file where the kit's master document goes gets two
    marker lines, one after the other, where the owner says (the end of the file, or under a heading named) after one
    typed yes. Nothing else changes but a line end the last line may lack; the file is written through the journal, so
    a later refusal takes it back, and beside itself then renamed, so that no failure leaves it cut short. A link, one
    marker alone or markers twice are refused, with no terminal nothing is written."""

    from chatstart import filesafe, planconvert
    from setupguard import guard

    from sfk import common, plan

    if not plan.master_collision(root):
        return
    facts = dict(planconvert.master_facts(root), adding=True)
    if common.master_write(facts, 2, False) == 'refuse':
        raise FactoryError(planconvert.refusal_words(facts))
    try:
        read = Path(root, plan.PRD).read_bytes()  # what the owner's file held when it was read
        text = read.decode('utf-8')
    except UnicodeDecodeError:
        raise FactoryError('%s is not UTF-8 text, so nothing was written: save it as UTF-8 first.' % plan.PRD) from None
    out('Your project has its own file at %s. Set-up adds these two lines to it, one after the other:' % plan.PRD)
    for line in (plan.REQ_BEGIN, plan.REQ_END):
        out('  ' + line)
    out('The requirement lines go between them; the kit writes them there, and reads nothing outside them.')
    common.need_terminal()
    heading = ask('Under which heading do they go? Press Enter for the end of the file: ').strip()
    lines = text.splitlines(keepends=True)
    at = len(lines)
    if heading:
        at = heading_at(lines, heading) + 1
    end = lines[at - 1][len(lines[at - 1].rstrip('\r\n')) :] if at else ''
    ending = end or next((x[len(x.rstrip('\r\n')) :] for x in lines if x.endswith(('\n', '\r'))), '\n')
    if not end and at:
        out('The last line of the file has no line end: it gets one, which changes that line.')
        lines[at - 1] += ending
    common.master_write(facts, 2, True)  # the owner's typed yes
    new = ''.join(lines[:at] + [plan.REQ_BEGIN + ending, plan.REQ_END + ending] + lines[at:])
    guard.before(Path(root, plan.PRD), text, yes=True)  # a refusal after this takes the file back; a good end keeps it
    guard.will(Path(root, plan.PRD), new)
    filesafe.write(root, plan.PRD, new, expect=read)  # a change while the owner answered is refused
    from . import madeby

    madeby.note_made(root, 'master_markers', True)  # the kit's record: `fresh uninstall` may take back these two lines
    out('Added the two lines to %s%s.' % (plan.PRD, ' under "%s"' % heading if heading else ''))
    out(
        'That file is yours: it is not in the settings pull request, and stays changed in your folder until you '
        'commit it.'
    )


def heading_at(lines, heading):
    """The index of the line of the heading the owner named (its words, or the number of its line), refused when it is
    not there, is inside a fenced block, or is on more than one line."""
    want = heading.lstrip('#').strip().lower()
    fenced, found, inside = False, [], []
    for i, x in enumerate(lines):
        if x.lstrip('\ufeff').lstrip().startswith(('```', '~~~')):
            fenced = not fenced
        elif x.lstrip('\ufeff').lstrip().startswith('#'):
            same = x.lstrip('\ufeff').lstrip('# ').strip().lower() == want or str(i + 1) == heading
            (inside if fenced else found).extend([i] * same)
    if len(found) > 1:
        raise FactoryError(
            'The heading "%s" is on lines %s: type the number of the line you mean, nothing was written.'
            % (heading, ' and '.join(str(i + 1) for i in found))
        )
    if not found:
        why = 'inside a fenced code block, where the kit would not read what it writes' if inside else 'not there'
        raise FactoryError('The heading "%s" is %s: nothing was written. Name one that is there.' % (heading, why))
    return found[0]


HISTORY = 3  # a project with more commits than this has a history: it is not a practice folder
BIG_TREE = 100_000_000  # bytes of tracked files from which the disk the work areas take is said before they are made
RUNS = 5  # the proof of a gate runs its tests clean, then once for each of up to three planted faults, then once more
NO_DEFAULT = (
    'This project already has a history, so set-up does not choose practice for you: practice mode runs the AIs under '
    'your own sign-in, on this computer, with nothing between them and your files. Answer practice only for work you '
    'could start again.'
)


def commits(root):
    """How many commits the repository holds over every ref, not only HEAD's (an orphan branch or a detached HEAD at
    the first commit hides the rest); a shallow clone has more than it shows, so it counts as more than any number.
    The one count, for `has_history` and for `init`; the core decides on the number."""
    if setupstops.shallow(root):
        return 10**9
    return int(run_command(['git', '-C', str(root), 'rev-list', '--all', '--count']).stdout.strip() or 0)


def has_history(root):
    """True when the repository holds more than a few commits (`commits`)."""
    return commits(root) > HISTORY


def history_words(root):
    """The sentence of a project with history: no practice default; and, for a shallow clone, why it counts."""
    more = ' This clone holds only part of its history, so it is taken to have one.' * setupstops.shallow(root)
    return NO_DEFAULT + more


SIZES = {}  # (folder, its tracked names) -> bytes: a very large tree is not measured at each of set-up's two cost lines


def costs(root, cfg):
    """What set-up costs before the owner says yes: how many times the tests run, and, for a very large project, the
    disk its work areas take (each is a copy of the tracked files). [] when there is nothing to say."""
    gates = max(1, len(cfg.get('gates') or []))
    out = []
    if cfg.get('test_cmd') or cfg.get('gates'):
        out.append(
            'Before the first card, set-up runs your tests up to %d times for each of %d check(s): once as the project '
            'is, then with a fault planted, about %d times as long as one run.' % (RUNS, gates, RUNS * gates)
        )
    if not out:
        out.append('The cost of running your tests is not known yet.')
    names = run_command(['git', '-C', str(root), 'ls-files', '-z']).stdout.split('\0')
    if (key := (str(root), hash(tuple(names)))) not in SIZES:  # the files are measured once, for both cost lines
        SIZES[key] = sum(f.stat().st_size for n in names if n and (f := Path(root) / n).is_file())
    size = SIZES[key]
    if size >= BIG_TREE:
        areas = int(cfg.get('parallel') or 2)
        out.append(
            "This project's files take %d MB. Each of up to %d work areas is a copy of them: about %d MB of disk in "
            'all, before any is made.' % (size // 10**6, areas, areas * size // 10**6)
        )
    return out


AGENT_STOPS = (  # said only when the project's own agent tool has hooks of its own
    "The old agent tool has hooks of its own (%s). They stop that tool's own agents; they do not stop the kit's merge "
    "job. What stops it is the branch's protection, the kit's guard and the project's own checks, and the owner's "
    "halt. The plan hides these hooks from the kit's agents: your engineer lists the commands they stopped in the "
    'setting agent_deny.'
)


def agent_stops(root):
    """The files of the old agent tools that hold hooks (a `hooks` entry in a settings file), as a list ([] if none)."""
    found = []
    top = Path(root)
    for path in sorted(top.glob('.claude/settings*.json')) + [top / '.codex' / 'hooks.json']:  # all the tool's own
        try:
            if json.loads(path.read_text(encoding='utf-8')).get('hooks'):
                found.append(path.relative_to(top).as_posix())
        except (OSError, ValueError, AttributeError):
            continue
    return found
