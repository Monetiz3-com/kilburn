"""`factory precheck`: what this computer has before set-up (each problem with its own sentence and remedy) and what
is measured of the folder the chat started in. It reads and words; it decides nothing about what lands. It runs with no
settings in the folder."""

import hashlib
import json
import os
import re
import shutil
import socket
import stat
import sys
from pathlib import Path

from . import skillclash

MIN_GIT = (2, 31)
MIN_DISK = 2 * 1024**3
LIMIT = 25  # seconds a tool has to answer its status command
HOST = ('github.com', 443)
SANDBOX_SIGNS = ('CODEX_SANDBOX_NETWORK_DISABLED',)  # a variable the chat's tool sets when it cuts the network
TOKEN_VARIABLES = ('GH_TOKEN', 'GITHUB_TOKEN')
NETWORK = re.compile(r'(?i)could not resolve|no such host|dial tcp|error connecting|network is unreachable|timed out')
KEYCHAIN = re.compile(r'(?i)keychain|keyring')
TOOLS = (
    ('Claude Code', 'claude', ['claude', 'auth', 'status'], 'https://code.claude.com/docs/en/setup', 'claude'),
    ('Codex', 'codex', ['codex', 'login', 'status'], 'https://github.com/openai/codex', 'codex login'),
)
WINDOWS = (
    'This is Windows. Kilburn needs WSL on Windows: open the Start menu, type "wsl" and open Ubuntu (if it is missing, '
    'run `wsl --install` in PowerShell as administrator and restart), then run Claude Code or Codex from there. '
    'Nothing further is checked here. Not yet shown on a real run.'
)


INSTRUCTION_FILES = (
    'AGENTS.md',
    'CLAUDE*.md',
    '.claude/CLAUDE*.md',
    '.codex/AGENTS.md',
    '.mcp.json',  # a project's tool-server file: loaded as the rest are
)  # a pattern takes each variant
SETTINGS_FILES = ('.claude/settings*.json',)


def above(root, home=None):
    """The folder, each folder above it and the home folder: where a chat's tool looks for its rules."""
    here = Path(root).resolve()
    return list(dict.fromkeys(list(here.parents)[::-1] + [here] + ([Path(home).resolve()] if home else [])))


def read_settings(path):
    """The settings file as a dict, or None when it cannot be read (not text, not JSON, not an object)."""
    try:
        got = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def settings_counts(got):
    """(hook commands, allow rules) a settings object holds."""
    events = got.get('hooks') if isinstance(got.get('hooks'), dict) else {}
    hooks = sum(
        len(g.get('hooks') or []) if isinstance(g, dict) else 0
        for groups in events.values()
        for g in (groups if isinstance(groups, list) else ())
    )
    perm = got.get('permissions') if isinstance(got.get('permissions'), dict) else {}
    return hooks, len(perm.get('allow')) if isinstance(perm.get('allow'), list) else 0


def file_rows(d, part='all'):
    """[(file, instruction files, hook commands, allow rules, could not read)] one folder holds: its top level (`top`),
    what its tools' own folders (`.claude`, `.codex`) hold (`tool`), or both (`all`)."""
    rows = []
    for n in INSTRUCTION_FILES:
        for f in sorted(d.glob(n)):
            if f.is_file() and part in ('all', 'tool' if '/' in n else 'top'):
                rows.append((f, 1, 0, 0, False))
    if part != 'top':
        for f in sorted(g for n in SETTINGS_FILES for g in d.glob(n)):
            got = read_settings(f)
            rows.append((f, 0, 0, 0, True) if got is None else (f, 0) + settings_counts(got) + (False,))
        rdir = d / '.codex' / 'rules'
        for f in sorted(rdir.glob('*.rules')) if rdir.is_dir() else ():
            rules = len(re.findall(r'(?m)^\s*prefix_rule\(', f.read_text(errors='replace')))
            rows.append((f, 0, 0, rules, False))
    return rows


def tree_rows(root, home=None):
    """[(kind, file, instruction files, hooks, rules, could not read)] the folder tree the chat started in loads: the
    folder (`in`) and every folder above it (`above`). The home folder's own tool folders are not in it: they load
    everywhere (`everywhere`)."""
    here, home = Path(root).resolve(), Path(home).resolve() if home else None
    return [
        ('in' if d == here else 'above',) + r for d in above(here) for r in file_rows(d, 'top' if d == home else 'all')
    ]


def folder(root, home=None):
    """(instruction files, hook commands, saved allow rules) the folder tree the chat started in loads."""
    rows = tree_rows(root, home)
    return tuple(sum(r[i] for r in rows) for i in (2, 3, 4))


def everywhere(home):
    """[(file as ~/..., instruction files, hooks, rules, could not read)] what the owner's own tool folders load in
    every folder."""
    if not home:
        return []
    home = Path(home).resolve()
    return [(shown(r[0], home),) + r[1:] for r in file_rows(home, 'tool') if any(r[1:])]


def shown(path, home=None):
    """A path the same way whether it is a file or a link (a link is not followed): under the home folder as
    `FILE in your home folder`, else as it is."""
    try:
        rel = Path(os.path.abspath(str(path))).relative_to(Path(home).resolve()).as_posix()
    except (ValueError, TypeError):
        return str(path)
    return 'your home folder' if rel == '.' else clean(rel) + HOME_WORDS


LIMITS = (  # (what is counted, the settings row that limits it, the value when the row is absent)
    ('instruction file(s)', 'chat_max_instruction_files', 3),
    ('hook command(s)', 'chat_max_hooks', 0),
    ('saved allow rule(s)', 'chat_max_allow_rules', 20),
)


def limits(root):
    """The three limits, read through the settings reader; a row that is missing or not a whole number takes its
    starting value, and a folder with no settings (or unreadable ones) takes all three."""
    from sfk import common

    try:
        cfg = common.load_config(root)
    except (common.FactoryError, OSError, ValueError):
        cfg = {}
    got = [cfg.get(row) for _, row, _ in LIMITS]
    return [g if isinstance(g, int) and not isinstance(g, bool) and g >= 0 else d for g, (_, _, d) in zip(got, LIMITS)]


def stated_loaded(text):
    """(files, hooks, rules) from the chat's own 'F,H,R'; None when it is not three whole numbers."""
    got = re.fullmatch(r'\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*', text or '')
    return tuple(int(x) for x in got.groups()) if got else None


def record_loaded(answers, text):
    """Put what the chat says its tool loaded into the answers as `chat_loaded`, marked stated; the counts, or None."""
    got = stated_loaded(text)
    if got:
        answers['chat_loaded'], answers['chat_loaded_by'] = list(got), 'stated'
    return got


def causes(rows, home=None, over=True):
    """The files behind a block, each with the remedy for where it sits."""
    out = []
    mine = [r for r in rows if r[0] == 'in' and any(r[2:5])]
    if mine:
        out.append(
            'Cause, in the folder: %s. Remedy: open a new chat in a new empty folder.'
            % ', '.join(shown(r[1], home) for r in mine)
        )
    up = [r for r in rows if r[0] == 'above' and any(r[2:5])]
    if up:
        out.append(
            'Cause, above the folder: %s. Remedy: open the chat in a folder that is not under %s, or the owner moves '
            'or renames the named file (a new empty folder beside this one is under the same parent and loads it '
            'again).'
            % (', '.join(shown(r[1], home) for r in up), ' or '.join(sorted({shown(r[1].parent, home) for r in up})))
        )
    return out


def blocked_lines(measured, stated, limit, rows=(), home=None):
    """The block: a sentence if the folder tree (or what the chat says it loaded) is over a limit, then each cause
    with its remedy; and a block for a settings file that could not be read, which no go-on lifts."""
    over = []
    for i, (what, row, _) in enumerate(LIMITS):
        n = max(measured[i], stated[i] if stated else 0)
        if n > limit[i]:
            over.append('%d %s (the limit is %d, the settings row `%s`)' % (n, what, limit[i], row))
    out = []
    if over:
        out.append(
            'BLOCKED (folder): this folder and the folders above it load more than set-up allows: %s. A chat with that '
            "much loaded may follow its own rules before the kit's pages." % '; '.join(over)
        )
        out += causes(rows, home) or [
            'Cause: what your tool says it loaded, and none of it is in this folder or above it that I can see, so a '
            'new empty folder would load the same. Remedy: ask the tool which files it loaded (they are in your home '
            "or the tool's own folder), take out what is not the project's, then run this again."
        ]
    bad = [shown(r[1], home) for r in rows if r[5]]
    if bad:
        out.append(
            'BLOCKED (could not read): %s could not be read, and a file the check could not read may hold hooks. The '
            'go-on does not lift this: the owner moves or fixes the file, or you open a new chat in a folder that does '
            'not load it.' % ', '.join(bad)
        )
    return out


NOT_LOOKED_AT = (
    "Not looked at: the chat tool's managed policy files in the system folder, the chat tool's commands folder, "
    "`.claude/rules` and files an instruction file imports with @, plugins' hooks and the other model tool's own hooks "
    'file.'
)


def everywhere_lines(home, go=False):
    """What the owner's own tool folders load in every folder: named with its file, not a block (a new chat elsewhere
    would load it too), but the owner hears it and says go on first."""
    rows = everywhere(home)
    out = [
        'EVERYWHERE: %s could not be read, so what it loads in every folder you open is not counted.' % r[0]
        if r[4]
        else 'EVERYWHERE: %s loads %d instruction file(s), %d hook command(s) and %d allow rule(s) in every folder you '
        'open.' % r[:4]
        for r in rows
    ]
    if rows and go:
        out.append(
            'The chat reports that the owner said go on to each of these: reported, not measured. The kit does not '
            'check who said it.'
        )
    elif rows:
        out.append(
            'NEEDS (the owner): read each of those files to the owner, one sentence for each hook and rule, and wait '
            'for the owner\'s own typed "go on"; then run this again with `--owner-says-go-on`. The kit does not check '
            'who types it, so pass it only after the owner said yes.'
        )
    return out


def folder_lines(root, home=None, loaded=None, go=False):
    rows = tree_rows(root, home)
    files, hooks, rules = (sum(r[i] for r in rows) for i in (2, 3, 4))
    out = [
        'In this folder and above it there are %d instruction file(s), %d hook command(s) and %d saved allow rule(s). '
        'This is measured from the files; it is not what your tool loaded.' % (files, hooks, rules),
        'State how many instruction files, hooks and allow rules your tool loaded. The kit cannot see that: your '
        'count is marked "stated", not measured. Run this again with `--loaded FILES,HOOKS,RULES`.',
    ]
    if loaded:
        out.append(
            'You state that your tool loaded %d instruction file(s), %d hook(s) and %d allow rule(s): recorded as '
            '"stated", not measured.' % loaded
        )
    blocks = blocked_lines((files, hooks, rules), loaded, limits(root), rows, home)
    return out + blocks + everywhere_lines(home, go) + [NOT_LOOKED_AT]


def reach():
    """True when github.com answers on its secure port."""
    try:
        socket.create_connection(HOST, timeout=4).close()
        return True
    except OSError:
        return False


def ask(argv, env):
    """(exit code, first line it said, every line, note) of one command; (None, '', [], '') when it is not installed.
    A line that looks like a secret is withheld, never shown (note 'withheld'); a tool that does not answer within the
    time limit has note 'timeout'."""
    from sfk import leaks
    from sfk.common import run

    if not shutil.which(argv[0], path=env.get('PATH')):
        return None, '', [], ''
    r = run(argv, env=env, timeout=LIMIT)
    if r.returncode == 124:
        return 124, '', [], 'timeout'
    lines = [x.strip() for x in ((r.stderr or '') + '\n' + (r.stdout or '')).splitlines() if x.strip()]
    kept = [x for x in lines if not leaks.scan_text(x, [], 'builtin')]
    return r.returncode, kept[0][:160] if kept else '', kept, 'withheld' if len(kept) < len(lines) else ''


def version_of(text):
    m = re.search(r'(\d+)\.(\d+)', text or '')
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


SAY = {  # one sentence and one remedy for each cause; none stands in for another
    'git missing': 'git is not installed. Install it (on a Mac run `xcode-select --install`) and run this again.',
    'git old': 'git is older than 2.31 (%s). Update it; 2.38 or newer keeps an approval across a merge of main.',
    'python': 'Python is %d.%d and Kilburn needs 3.9 or later. Install a newer one.',
    'gh missing': 'The GitHub tool `gh` is not installed. Install it from cli.github.com and run this again.',
    'gh in': 'gh is signed in as %s.',
    'gh nameless': 'gh is signed in, but its status does not name the account. Run `gh auth status` in your terminal.',
    'gh many': 'gh holds more than one account (%s). Which one is active is not guessed: run `gh auth status`.',
    'timeout': '%s did not answer in %d seconds. Run `%s` in your own terminal: if it answers there, the chat is slow.',
    'withheld': (
        '%s answered; the text was withheld because it looked like a secret, so whether it is signed in is not '
        'shown here. Run `%s` in your own terminal.'
    ),
    'gh network': 'gh could not reach GitHub (%s). That is the network, not your sign-in.',
    'gh keychain': (
        'gh keeps its sign-in in the Mac Keychain, which this chat may not reach. In your own terminal ask gh with '
        "the command (gh auth status): if it says you are logged in there, this chat's sandbox is what blocks it."
    ),
    'gh out': 'gh is not signed in. Run `gh auth login` in your own terminal, choose GitHub.com, and run this again.',
    'variable': (
        'A variable named %s is set and wins over your login: gh and git use it, not the account you signed in as. '
        'Unset it unless you set it on purpose. Its value is never shown.'
    ),
    'net ok': 'github.com answers.',
    'net sandbox': (
        "The network is off in this chat's sandbox (the tool says so), which is not the computer being offline. "
        'Allow the network for this chat, or run the command in your own terminal.'
    ),
    'net down': (
        "github.com does not answer: this computer is offline, or this chat's sandbox cuts the network. Open a web "
        'page in a browser on this computer: if it loads, the sandbox is the cause.'
    ),
    'tool missing': '%s is not installed. Install it from %s and run this again.',
    'tool in': '%s is signed in.',
    'tool network': '%s could not reach its service (%s): the network, not your sign-in.',
    'tool out': '%s is installed but not signed in. Run `%s` in your own terminal, then run this again.',
    'needed': '%s is not installed and %s needs it. Install it and run this again.',
    'disk': 'Less than 2 GB is free on this disk. Free some space: set-up and its copies need it.',
}


KEYCHAIN_SAYS = {  # a sign-in kept in the Keychain is not in the folder an agent is given: what the owner does
    # a command the owner types stands in parentheses, without backticks: the kit's rule for an owner's message
    'claude-code': (
        'On this computer Claude Code keeps its sign-in in the Keychain, which an agent is not given. In your own '
        'terminal make a long-lived token with the command (claude setup-token), then in the terminal where the '
        'runner runs type (export CLAUDE_CODE_OAUTH_TOKEN=<the token>). Never paste the token into a chat'
    ),
    'codex': (
        'On this computer Codex may keep its sign-in in the Keychain, which an agent is not given. In your own '
        'terminal, make the line (cli_auth_credentials_store = "file") the one in the file config.toml in the folder '
        '.codex of your home, then sign in again with the command (codex login). Not yet shown on a real run'
    ),
}


def keychain_says(tool, environ=None, platform=None):
    """The words for a model tool (its adapter class) that is signed in for its owner but has no sign-in an agent's own
    folder can hold (a Mac keeps it in the Keychain: no file to copy, no token given), or '' when an agent has one."""
    environ = os.environ if environ is None else environ
    if (platform or sys.platform) != 'darwin' or tool.name not in KEYCHAIN_SAYS or not tool.signin_file:
        return ''
    if environ.get(tool.signin_token_env or '') or tool.signin_source().is_file():
        return ''
    return KEYCHAIN_SAYS[tool.name]


def side_says(cfg, side, environ=None):
    """The Keychain words for the tool of a side of the settings, or '' (also when the side names no known tool)."""
    from sfk import adapters
    from sfk.common import FactoryError

    try:
        return keychain_says(type(adapters.for_model(cfg['models'][side])), environ)
    except (KeyError, FactoryError):
        return ''


def cfg_says(cfg, environ=None):
    """The Keychain words for the first side of the settings whose tool an agent is given no sign-in of, or ''."""
    return next((x for s in sorted(cfg.get('models') or {}) if (x := side_says(cfg, s, environ))), '')


def owner_in(tool, environ=None):
    """True when the tool's own status command says the owner is signed in, False when it says not (as the check before
    set-up asks it), None when it did not say (not installed, no answer in time, or an answer withheld)."""
    argv = next((a for _, key, a, *_ in TOOLS if tool.name.startswith(key) or key.startswith(tool.name)), None)
    code, _, _, note = ask(argv, dict(os.environ if environ is None else environ)) if argv else (None, '', [], '')
    return None if code is None or note else code == 0


def odd(name, command, note):
    """The sentence for a tool that did not answer in time, or whose answer was withheld."""
    if note == 'timeout':
        return SAY['timeout'] % (name, LIMIT, command)
    return SAY['withheld'] % (name, command)


def computer(root, env, platform=None, python=None, online=None):
    """The check as rows (name, state, sentence); state is ok, missing, signed out, network or other."""
    platform, python = platform or sys.platform, tuple((python or sys.version_info)[:2])
    if platform.startswith('win'):
        return [('system', 'other', WINDOWS)]
    rows = []
    if python < (3, 9):
        rows.append(('python', 'other', SAY['python'] % python))
    code, said, _, note = ask(['git', '--version'], env)
    if code is None:
        rows.append(('git', 'missing', SAY['git missing']))
    elif note:
        rows.append(('git', 'other', odd('git', 'git --version', note)))
    elif version_of(said) < MIN_GIT:
        rows.append(('git', 'other', SAY['git old'] % said))
    else:
        rows.append(('git', 'ok', said))
    code, said, lines, note = ask(['gh', 'auth', 'status'], env)
    names = list(dict.fromkeys(m.strip('()') for x in lines for m in re.findall(r'\b(?:account|as)\s+([\w.-]+)', x)))
    if code is None:
        rows.append(('gh', 'missing', SAY['gh missing']))
    elif note == 'timeout' or (note and code != 0):
        rows.append(('gh', 'other', odd('gh', 'gh auth status', note)))
    elif code == 0:
        said_who = SAY['gh in'] % names[0] if len(names) == 1 else SAY['gh many'] % ', '.join(names)
        rows.append(('gh', 'ok', said_who if names else SAY['gh nameless']))
    elif NETWORK.search(said):
        rows.append(('gh', 'network', SAY['gh network'] % said))
    elif KEYCHAIN.search(said):
        rows.append(('gh', 'signed out', SAY['gh keychain']))
    else:
        rows.append(('gh', 'signed out', SAY['gh out']))
    rows += [('variable', 'other', SAY['variable'] % v) for v in TOKEN_VARIABLES if env.get(v)]
    if reach() if online is None else online:
        rows.append(('network', 'ok', SAY['net ok']))
    elif any(env.get(v) for v in SANDBOX_SIGNS):
        rows.append(('network', 'network', SAY['net sandbox']))
    else:
        rows.append(('network', 'network', SAY['net down']))
    for name, tool, argv, where, login in TOOLS:
        code, said, _, note = ask(argv, env)
        if code is None:
            rows.append((tool, 'missing', SAY['tool missing'] % (name, where)))
        elif note == 'timeout' or (note and code != 0):
            rows.append((tool, 'other', odd(name, ' '.join(argv), note)))
        elif code == 0:
            from sfk import adapters  # at the call: this module is read by those that load first

            keep = keychain_says(adapters.RUNTIMES['claude-code' if tool == 'claude' else tool], env, platform)
            rows.append(
                (tool, 'other', '%s is signed in for you. %s' % (name, keep))
                if keep
                else (tool, 'ok', SAY['tool in'] % name)
            )
        elif NETWORK.search(said):
            rows.append((tool, 'network', SAY['tool network'] % (name, said)))
        else:
            rows.append((tool, 'signed out', SAY['tool out'] % (name, login)))
    for need, found in (('openssl', ''), ('npm', 'package.json'), ('docker', 'Dockerfile')):
        if (not found or (Path(root) / found).exists()) and not shutil.which(need, path=env.get('PATH')):
            rows.append(
                (need, 'missing', SAY['needed'] % (need, 'Kilburn' if not found else 'this folder (%s)' % found))
            )
    if shutil.disk_usage(str(root)).free < MIN_DISK:
        rows.append(('disk', 'other', SAY['disk']))
    return rows


def report(root, env, home=None, loaded=None, go=False, **given):
    """(lines, number of problems): the computer's rows, then what the folder holds. `given` stands in for the platform,
    the Python version and the network answer."""
    rows = computer(root, env, **given)
    lines = [('ok: ' if st == 'ok' else 'PROBLEM (%s): ' % st) + said for _, st, said in rows]
    bad = sum(1 for _, st, _ in rows if st != 'ok')
    lines.append('%d problem(s): fix each, then run this again.' % bad if bad else 'This computer is ready for set-up.')
    clashes = clash_lines(home) if home else []
    held = folder_lines(root, home, loaded, go)
    return lines + clashes + held, bad + len(clashes) + sum(1 for x in held if x.startswith(('BLOCKED', 'NEEDS')))


def clash_lines(home, kit=None, strict=True):
    """A line for each of the user's own skills (in either tool's folder under `home`) that clashes with a kit skill.
    With `strict` (set-up's check, which knows no project's formatter) a kit copy passes when it has the kit's words at
    the kit's version, and any other stamped copy under a kit name is "not the kit's current copy". `doctor` asks with
    it off: it knows the formatter, and judges the kit's copies itself, whole."""
    from onboarding import install  # at the call: install reads this module

    skills = install.kit_skills(Path(kit) if kit else Path(__file__).resolve().parent.parent.parent)
    return [
        ('PROBLEM (own skill): ' if x.startswith(('a skill of your own', 'your skill')) else 'PROBLEM (kit skill): ')
        + x
        for d, tool in (('.claude', 'claude-code'), ('.codex', 'codex'))
        for x in skillclash.report(Path(home) / d / 'skills', skills, tool=tool, strict=strict)
    ]


KIT_SAY = {
    'form': (
        'The address still holds its form (%r), not an address from the owner. Stop: ask the owner for the sentence '
        "with its commit, from the release notes or the repository's description."
    ),
    'not an address': (
        'The address %r is not of the form https://raw.githubusercontent.com/OWNER/REPOSITORY/COMMIT/'
        'INSTALL-FOR-CHATS.md, with the commit written as 40 lowercase letters and digits. Stop: ask the owner for the '
        'sentence.'
    ),
    'not a clone': (
        "The kit's folder is not a clone of its own (git finds none, or finds a repository above it). Stop: fetch the "
        'kit again as the page says.'
    ),
    'elsewhere': (
        'The kit here was cloned from %s, and the address you were given names %s. Stop: run nothing from it. Delete '
        'the folder and clone exactly the repository the address names.'
    ),
    'other': (
        'The kit here is at commit %s, not the commit you were given, %s. Stop: run nothing from it. Delete the folder '
        'and fetch that commit, then run this again.'
    ),
    'changed': 'These files differ from commit %s: %s. Stop: run nothing from it; fetch it again.',
    'hidden': (
        'These files are hidden from the check git does on its own (marked to be ignored or skipped): %s. Stop: run '
        'nothing from it; fetch it again.'
    ),
    'ignored': (
        'These files are ignored by git, so git does not list them (and the kit does not vouch for them): %s. Stop: '
        'run nothing from it; fetch it again.'
    ),
    'same': (
        'The kit is at the commit you were given, %s, cloned from %s, and every tracked file holds exactly what that '
        "commit holds. Not looked at: git's configuration outside this clone's own file (your user and system files, "
        "which the kit's git runner ignores on purpose), and anything outside this folder. This is the copy checking "
        'itself: it guards against local edits and mistakes; the plain `git rev-parse HEAD` line is the check that '
        'matters.'
    ),
    'second remote': 'This clone has a second remote (%s). Stop: run nothing from it; clone it again.',
    'push address': (
        'This clone pushes to %s but fetches from %s, so the two differ. Stop: run nothing from it; clone it again.'
    ),
    'alternates': (
        'This clone borrows objects from another folder (an alternates file names it). Stop: run nothing from it; '
        'clone it again.'
    ),
    'hook': 'This clone holds hook files in its git folder (%s), which git would run. Stop: run nothing from it.',
    'plain http': (
        'This clone was fetched over plain http (%s), which anyone on the way could change. Stop: clone it again over '
        'https.'
    ),
    'config': (
        "This clone's own configuration file sets %s, which can change what git runs or reads. Stop: run nothing from "
        'it; clone it again.'
    ),
    'no config': "This clone's own configuration file could not be read. Stop: run nothing from it; clone it again.",
    'both': 'Give `--kit ADDRESS` or `--kit-dev`, not both: one is a check and the other says there is none.',
    'dev': (
        'NOT VERIFIED: this copy of the kit is not a published version. Go on only if you are working on the kit '
        'itself; a chat '
        "setting up a project for an owner stops here and asks for the owner's sentence."
    ),
}
RAW = re.compile(
    r'https://raw\.githubusercontent\.com/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)/([0-9a-f]{40})/INSTALL-FOR-CHATS\.md'
)
REMOTE = re.compile(
    r'(?:https?://(?:[^@/]+@)?|ssh://(?:[^@/]+@)?|git@)(?P<host>[A-Za-z0-9.-]+)[:/](?:\d+/)?(?P<owner>[^/]+)/(?P<repo>[^/]+?)'
    r'(?:\.git)?/?'
)


def repository_of(url):
    """(host, owner, repository), lower case, of a git remote in its https, ssh or scp form; None if it is none."""
    got = REMOTE.fullmatch((url or '').strip())
    return tuple(got.group(k).lower() for k in ('host', 'owner', 'repo')) if got else None


def tracked_differences(kit, run):
    """The tracked files whose content is not what HEAD holds (read from the files, not from git's own stat check),
    the files marked to be skipped by that check, and the files git ignores."""
    tree = run(['git', 'ls-tree', '-r', '-z', 'HEAD'], cwd=str(kit)).stdout.split('\0')
    differ = []
    for entry in filter(None, tree):
        meta, path = entry.split('\t', 1)
        mode, kind, sha = meta.split()
        if kind != 'blob':
            continue
        f = kit / path
        try:
            data = os.readlink(str(f)).encode() if mode == '120000' else f.read_bytes()
        except OSError:
            differ.append(path)
            continue
        if hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() != sha:
            differ.append(path)
    flagged = [
        x[2:]
        for x in run(['git', 'ls-files', '-v', '-z'], cwd=str(kit)).stdout.split('\0')
        if x[:1].islower() or x[:1] == 'S'
    ]
    status = run(['git', 'status', '--porcelain', '-z', '--ignored'], cwd=str(kit)).stdout.split('\0')
    ignored = [x[3:] for x in status if x.startswith('!! ')]
    extra = [x[3:] for x in status if x[:2] != '!!' and len(x) > 3]  # added, removed or changed beside the above
    return differ, flagged, ignored, extra


CONFIG_OK = {  # what a plain clone's own configuration file holds; any other key can change what git runs
    'core': frozenset(
        'repositoryformatversion filemode bare logallrefupdates ignorecase precomposeunicode symlinks'.split()
    ),
    'remote "origin"': frozenset('url fetch pushurl'.split()),
    'branch': frozenset('remote merge'.split()),
}
SECTION = re.compile(r'\[\s*([A-Za-z0-9.-]+)(?:\s+"((?:[^"\\]|\\.)*)")?\s*\]\s*(.*)')


SHOW = '(`git config --global --list` shows it)'
SECTION_VALUE_OK = {'core.autocrlf': 'false'}  # a line-ending setting that leaves the files as they are
WAY_OUT = (  # (the keys, what to do about them), for what git or an installer writes into a clone on its own
    (
        ('remote.origin.promisor', 'remote.origin.partialclonefilter', 'extensions.partialclone'),
        'clone without `--filter` (a partial clone fetches more over the network when it is read), or remove the '
        'setting that adds it',
    ),
    (
        ('core.sparsecheckout', 'core.sparsecheckoutcone', 'index.sparse'),
        'clone without `--sparse` and without `git sparse-checkout`, or remove the setting that adds it ' + SHOW,
    ),
    (('submodule.',), 'clone without `--recurse-submodules` and without `git submodule init`'),
    (
        ('core.autocrlf', 'core.eol', 'core.safecrlf'),
        'clone with `git clone -c core.autocrlf=false` (that value is accepted), or remove the setting that adds it '
        + SHOW,
    ),
)


def way_out(keys):
    """What to do about the refused keys that git or an installer writes on its own; '' when none of them is one."""
    said = []
    for names, what in WAY_OUT:
        hit = [k for k in keys if any(k.lower().startswith(n) for n in names)]
        if hit:
            said.append('your own git settings may add %s to every clone: %s' % (', '.join(hit), what))
    return '; '.join(said)


def config_keys_beyond(text):
    """The keys (as section.key) of a git configuration file's text that a plain clone does not hold; a line that is
    not a section or a key is named as such."""
    out, allowed, label = [], frozenset(), ''
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in '#;':
            continue
        head = SECTION.fullmatch(line)
        if head:
            name, sub = head.group(1).lower(), head.group(2)
            label = name if sub is None else '%s.%s' % (name, sub)
            allowed = CONFIG_OK.get(name if sub is None else '%s "%s"' % (name, sub), frozenset())
            if name == 'branch' and sub is not None:
                allowed = CONFIG_OK['branch']
            if name == 'remote' and sub not in (None, 'origin'):
                label = ''  # another remote is refused by its own sentence, from git's list of remotes
            line = head.group(3).strip()
            if not line:
                continue
        pair = re.fullmatch(r'([A-Za-z][A-Za-z0-9-]*)\s*(?:=\s*(.*?))?', line)
        if not pair:
            out.append('a line it could not read (%s)' % line[:40])
            continue
        key = '%s.%s' % (label, pair.group(1).lower())
        if not label:
            continue
        if pair.group(1).lower() not in allowed and SECTION_VALUE_OK.get(key) != (pair.group(2) or '').strip().lower():
            out.append(key)
    return out


def config_refusal(kit):
    """A sentence for a clone's own configuration file (read as a file, before any git command that could fetch it),
    or ''."""
    gitdir = kit / '.git'
    if not gitdir.is_dir():
        return KIT_SAY['not a clone']
    try:
        beyond = config_keys_beyond((gitdir / 'config').read_text(errors='replace'))
    except OSError:
        return KIT_SAY['no config']
    if not beyond:
        return ''
    way = way_out(beyond)
    return KIT_SAY['config'] % ', '.join(beyond[:6]) + (' ' + way[0].upper() + way[1:] + '.' if way else '')


def clone_setup(kit, run, url):
    """A sentence for what is odd about the clone's own git setup, or '': a second remote, a push address that is not
    the fetch address, an alternates file, a hook file that is not a sample, an origin over plain http."""

    def git(*argv):
        return run(['git'] + list(argv), cwd=str(kit)).stdout.strip()

    remotes = git('remote').split()
    if remotes != ['origin']:
        return KIT_SAY['second remote'] % ', '.join(x for x in remotes if x != 'origin')
    push = git('remote', 'get-url', '--push', 'origin')
    if push != url:
        return KIT_SAY['push address'] % (push, url)
    if url.lower().startswith('http://'):
        return KIT_SAY['plain http'] % url
    if (kit / git('rev-parse', '--git-path', 'objects/info/alternates')).is_file():
        return KIT_SAY['alternates']
    hooks = (kit / git('rev-parse', '--git-dir')) / 'hooks'  # the clone's own, whatever core.hooksPath says
    real = (
        sorted(f.name for f in hooks.iterdir() if f.is_file() and not f.name.endswith('.sample'))
        if hooks.is_dir()
        else []
    )
    return KIT_SAY['hook'] % ', '.join(real) if real else ''


def kit_lines(address, kit=None, dev=False):
    """(lines, number of refusals): whether the kit's folder is the repository and the commit the owner's address
    names, with no tracked file changed. `kit` is the folder, by default the one this file is in; `dev` is the explicit
    word of someone working on the kit itself (no address is checked, and it is said so)."""
    from sfk.common import run

    if dev:
        return [KIT_SAY['dev']], 0
    if '<' in (address or '') or '>' in (address or ''):
        return [KIT_SAY['form'] % (address or '')[:80]], 1
    got = RAW.fullmatch(address or '')
    if not got:
        return [KIT_SAY['not an address'] % (address or '')[:80]], 1
    owner, repo, commit = got.groups()
    kit = Path(kit).resolve() if kit else Path(__file__).resolve().parent.parent.parent
    odd = config_refusal(kit)  # a file read first: no git command runs, so nothing can be fetched over the network
    if odd:
        return [odd], 1
    r = run(['git', 'rev-parse', '--show-toplevel', 'HEAD'], cwd=str(kit))
    head = (r.stdout or '').split()
    if r.returncode or len(head) != 2 or Path(head[0]).resolve() != kit:
        return [KIT_SAY['not a clone']], 1
    url = run(['git', 'remote', 'get-url', 'origin'], cwd=str(kit)).stdout.strip()
    want = (
        'github.com',
        owner.lower(),
        repo.lower().removesuffix('.git') if hasattr(repo, 'removesuffix') else repo.lower(),
    )
    if repository_of(url) != want:
        return [KIT_SAY['elsewhere'] % (url or 'no address', 'github.com/%s/%s' % (owner, repo))], 1
    if head[1] != commit:
        return [KIT_SAY['other'] % (head[1], commit)], 1
    odd = clone_setup(kit, run, url)
    if odd:
        return [odd], 1
    differ, flagged, ignored, extra = tracked_differences(kit, run)
    for key, names in (('hidden', flagged), ('changed', sorted(set(differ + extra))), ('ignored', ignored)):
        if names:
            said = ', '.join(names[:8]) + (' and more' if len(names) > 8 else '')
            return [KIT_SAY[key] % ((said,) if key != 'changed' else (commit, said))], 1
    return [KIT_SAY['same'] % (commit, 'github.com/%s/%s' % (owner, repo))], 0


REPORTED = '.factory/reported-go-on.txt'  # what the owner was read, as the chat reports it, in the project's records
PART = r'[A-Za-z0-9._-]{0,40}'  # the variable part of a name the kit lists: nothing a sentence could hide in
NAME = r'\.(?:claude|codex)/(?:settings%s\.json|CLAUDE%s\.md|AGENTS\.md|rules/%s\.rules) in your home folder' % (
    PART,
    PART,
    PART.replace('{0,40}', '{1,40}'),
)
LINE = re.compile(
    r'reported by the chat on (\d{4}-\d\d-\d\d) (\d\d:\d\d) UTC: the owner said go on to: (%s(?:; %s)*)' % (NAME, NAME)
)
NOT_PLAIN = 'the record of what the chat reported is not a plain file'
TOO_LARGE = "the record of what the chat reported is too large to be the kit's record"
SHOWN = 5  # the latest lines of the record that are returned


HOME_WORDS = ' in your home folder'


def cut(m):
    """The variable part of a name cut to the length the shape the reader takes allows."""
    return m.group(1) + m.group(2)[:40] + m.group(3)


def clean(name):
    """A name with everything outside letters, digits, dot, dash, underscore and slash made an underscore (a newline
    in a file's name, the list's own separator, a space), the kit's own closing words kept."""
    name = str(name)
    base, tail = (name[: -len(HOME_WORDS)], HOME_WORDS) if name.endswith(HOME_WORDS) else (name, '')
    base = re.sub(r'[^A-Za-z0-9._/-]', '_', base).strip()
    return re.sub(r'^(\.(?:claude|codex)/(?:settings|CLAUDE|rules/))(.*?)(\.json|\.md|\.rules)$', cut, base) + tail


MAX_BYTES = 1000000  # of the record: a larger one is not read


def plain_lines(folder, name):
    """The lines of file `name` in `folder`: [] when nothing is there, `'plain'` when anything but a plain file is (a
    link, a pipe, a folder, a device), `'large'` for one over the size cap. Opened without following a link and without
    waiting, a plain file by its own descriptor, read up to a stated size: the four properties the box's record is read
    with."""
    try:
        base = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | getattr(os, 'O_NOFOLLOW', 0))
    except FileNotFoundError:
        return []
    except OSError:
        return 'plain'
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0), dir_fd=base)
        try:
            data = b''
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return 'plain'
            while len(data) <= MAX_BYTES:
                chunk = os.read(fd, 65536)
                if not chunk:
                    return data.decode('utf-8', 'replace').splitlines()
                data += chunk
            return 'large'
        finally:
            os.close(fd)
    except FileNotFoundError:
        return []
    except OSError:
        return 'plain'
    finally:
        os.close(base)


def reported(root, now=None):
    """The latest few lines the kit wrote of what the chat reports the owner was read and said go on to: lines of the
    shape the kit writes (the fixed words, a time that is not in the future, names of the shape the kit lists), without
    repeats; the file is not a proof of who wrote them. Doctor shows them. Any other line is only counted ("N line(s)
    in this file were not written by the kit"); more than the latest five are only counted ("and N more"); a record
    that is not a plain file (a link, a pipe, a folder) or is too large is said in one line."""
    from datetime import datetime, timezone

    lines = plain_lines(str(Path(root) / '.factory'), Path(REPORTED).name)
    if isinstance(lines, str):
        return [TOO_LARGE if lines == 'large' else NOT_PLAIN]
    moment = (now or datetime.now(timezone.utc)).strftime('%Y-%m-%d %H:%M')
    seen = dict.fromkeys(x.strip() for x in lines if x.strip())
    mine = [x for x in seen if LINE.fullmatch(x) and ' '.join(LINE.fullmatch(x).group(1, 2)) <= moment]
    odd = len(seen) - len(mine)
    more = len(mine) - SHOWN
    return (
        mine[-SHOWN:]
        + (['and %d more' % more] if more > 0 else [])
        + (['%d line(s) in this file were not written by the kit' % odd] if odd else [])
    )


def record_reported(root, names, now=None):
    """Append what the chat reports it read to the owner and got a go-on for, with the time. Says what happened:
    `kept`, `none` (no `.factory` folder yet: set-up has not run), `link` (the folder or the file is a link or not a
    plain file, which is never followed or written), `large` (the record is over the size cap), `nothing` (nothing was
    listed: no line is written) or `again` (the same list was kept today)."""
    from datetime import datetime, timezone

    listed = [x for x in dict.fromkeys(clean(n) for n in names) if x]
    folder = Path(root) / '.factory'
    if os.path.islink(str(folder)):
        return 'link'
    if not folder.is_dir():
        return 'none'
    if not listed:
        return 'nothing'
    moment = now or datetime.now(timezone.utc)
    today, said = moment.strftime('%Y-%m-%d'), '; '.join(listed)
    gone = {NOT_PLAIN: 'link', TOO_LARGE: 'large'}
    if reported(root, now)[:1] and reported(root, now)[0] in gone:
        return gone[reported(root, now)[0]]
    for x in reported(root, now):
        got = LINE.fullmatch(x)
        if got and (got.group(1), got.group(3)) == (today, said):
            return 'again'
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0)
    try:
        base = os.open(str(folder), os.O_RDONLY | os.O_DIRECTORY | getattr(os, 'O_NOFOLLOW', 0))
        try:
            fd = os.open(Path(REPORTED).name, flags, 0o600, dir_fd=base)
            try:
                os.write(
                    fd,
                    (
                        'reported by the chat on %s UTC: the owner said go on to: %s\n'
                        % (moment.strftime('%Y-%m-%d %H:%M'), said)
                    ).encode(),
                )
            finally:
                os.close(fd)
        finally:
            os.close(base)
    except OSError:
        return 'link'
    return 'kept'


def doctor_lines(root):
    """(lines, problems) for doctor: what the chat reported to the owner, in the kit's own words; a record that is not a
    plain file or is too large is a problem (someone put a pipe or a link where it is), not a note."""
    out, bad = [], 0
    for x in reported(root):
        if x in (NOT_PLAIN, TOO_LARGE):
            out.append('PROBLEM %s: the owner looks at %s and removes what is there' % (x, REPORTED))
            bad += 1
        else:
            said = 'reported by the chat, not checked by the kit: ' if LINE.fullmatch(x) else ''
            out.append('info    ' + said + x)
    return out, bad
