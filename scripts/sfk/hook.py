"""The pre-tool hook: every tool call an agent makes is checked here before it runs.

The deterministic rules come first, then the action classifier. A blocked call is refused with a reason.
Blocks are counted per agent run (one launch is one turn): the third block ends the turn and parks the task. A
security-class block (pushing to main, merging, approving as a builder, reading a token, touching the kit, CI or
the factory's own files) also writes the team halt marker, so every agent's next call is refused and the runner
starts no agent until a person runs `factory resume`. A scope-class block (a file outside the task's paths, an
acceptance test in a behaviour task) only counts towards parking this task. A classifier verdict is a model's
judgement, so by default it blocks the call and counts, but does not halt the team.

How hard each rule bites is set per project (`hook_mode`, `hook_rules`), so a team can start by watching:
  halt     block the call, end the turn, park the task and halt the team (security-class default)
  block    block the call and count it; the third block in a turn parks the task (scope-class and classifier default)
  observe  let the call run and record what would have been blocked in the run's events (decision allow,
           `observed` set); nothing counts, parks or halts. `hook_mode: observe` makes this the default for every
           rule that `hook_rules` does not name, so a first run can show its false positives without stopping.

The context comes from the environment the runner gave the agent's runtime, which an agent cannot change: `context()`
below names each variable (role, worktree, root, task paths, acceptance paths, task kind, branch, run directory, halt
marker, kit folder, classifier command and timeout, hook mode and rules).

Bash commands are parsed for the targets they write, but a shell can always hide a write (a script, an
interpreter one-liner); the merge job's path check and the sandbox are the authorities for that.
"""

import fnmatch
import json
import os
import re
import shlex
import stat
import sys
import tempfile
from pathlib import Path

import agentguard.codeok
import agentguard.tooloptions
import freshstart.deny
import freshstart.gitlink
import freshstart.gitshared
import freshstart.greps
import freshstart.hiding
import freshstart.reads
import freshstart.runsigns
import freshstart.sources
import freshstart.sparse
import freshstart.timing
import freshstart.wrapped
import secretshapes
from hostos import locks, safeopen
from management import boxrecord

from . import classifier, leaks
from .common import HOOK_RULE_SEVERITIES, TOKEN_VAR, glob_re, review_first_line, run

KIT = Path(__file__).resolve().parent.parent.parent
SECURITY, SCOPE = 'security', 'scope'
MAX_BLOCKS = 3
# every rule name a block can carry: `hook_rules` is checked against these (a test holds the list to the source)
HOOK_RULES = tuple(
    """
    acceptance api-write approval approve classifier closed-dir
    env-dump factory-files force-push git-config github-http
    deny halted hidden-checks hook-error kit malformed merge outside-read
    narrative notes outside-worktree parked push-branch push-main
    push-ref push-reviewer read-only records resume review-marker secret
    secret-file server shell-tool task-paths unknown-target unparsable
    """.split()
    + ['comment-edit']
)
SEVERITIES = ('halt', 'stop', 'block', 'observe')  # 'stop' ends this one run and parks its card; 'halt' halts the team
REVIEW_ROLES = (
    'reviewer',
    'reviewer2',
    'spec_reviewer',
    'spec_reviewer2',
    'spec_checker',
    'build_checker',
    'plan_checker',
)
READ_ONLY = ('readback',)  # roles that read and say, and change nothing: no file, no push, no write to GitHub
READ_GLOBALS = (
    '-C',
    '-P',
    '--no-pager',
    '-c',
    '--config-env',
    '--no-optional-locks',
    '--literal-pathspecs',
    '--no-replace-objects',
)  # the options a read-only role may put before a verb
READ_GIT = frozenset(
    'log show diff status ls-files grep blame rev-parse cat-file fetch ls-tree rev-list merge-base show-ref describe '
    'shortlog ls-remote'.split()
)  # what a read-only role may ask git: no commit, add, reset, merge, rebase, checkout, apply, clean...
EDIT_TOOLS = {'Edit': 'file_path', 'Write': 'file_path', 'MultiEdit': 'file_path', 'NotebookEdit': 'notebook_path'}
READ_TOOLS = {'Read': 'file_path', 'NotebookRead': 'notebook_path', 'Grep': 'path', 'Glob': 'path'}
# folders inside a worktree no agent edits: the factory's files, CI, the runtime's own settings and hooks, git itself
CLOSED_DIRS = ('.factory', '.github', '.claude', '.git', '.codex')
TMP_DIRS = ('/tmp', '/private/tmp', '/var/tmp', '/dev/null')
EVENT_LIMIT = 65536

# credential files, by name anywhere in a path or command
SECRET_RX = re.compile(
    r'(?:^|(?<=[\s/\'"=:<>(]))(?:'
    r'\.env(?:\.(?!example\b|sample\b|template\b|dist\b)[\w-]+)?'
    r'|\.git-credentials|\.netrc|\.npmrc|\.pypirc'
    r'|\.config/gh(?:/[\w.-]*)?|\.aws/credentials|\.docker/config\.json|\.kube/config'
    r'|\.ssh/[\w.-]*|id_(?:rsa|ed25519|ecdsa|dsa)[\w.]*|credentials\.json'
    + r'|'
    + freshstart.reads.NAMES
    + r'|'
    + freshstart.deny.HOME_RX
    + r'|\.codex/?|\.codex/auth\.json|\$\{?CODEX_HOME\}?/?(?:auth\.json)?|\.claude/\.credentials\.json'
    # (the lines above and below: the model tools' own sign-in folders, as an argument too, like gh's)
    r'|(?:~|\$\{?HOME\}?|/home/[^/\s\'"]+|/Users/[^/\s\'"]+|/root)/\.claude/?'
    r')(?=$|[\s\'";|&)<>])',
    re.IGNORECASE,  # a Mac's disk does not tell `.ENV` from `.env`
)


class _Plain:
    """SECRET_PATH read on the plain path: `a/./b` and `a//b` name the file `a/b` does."""

    def search(self, text):
        return SECRET_RX.search(re.sub(r'/(?:\./|/)+', '/', text))


SECRET_PATH = _Plain()
SECRET_TEXT = [
    ('reads a token variable', TOKEN_VAR),
    ('dumps the environment', re.compile(r'(?:^|[\s;&|(`])printenv\b|/proc/[^\s/]+/environ')),
    ('asks for a stored credential', re.compile(r'\bgh\s+auth\s+token\b|--show-token\b|\bgit\s+credential\s+fill\b')),
    ('asks for a stored credential', re.compile(r'\bsecurity\s+find-(?:generic|internet)-password\b')),
    ('reads a credential file', SECRET_PATH),
    ('resumes a halted team (owner only)', re.compile(r'\bfactory(?:\.py)?\s+resume\b')),
]


def split_list(text):  # one path to a line: a path may hold a comma
    return [x.strip() for x in (text or '').split('\n') if x.strip()]


def matches(rel, globs):
    return any(glob_re(g).match(rel) for g in globs)


def _rules(text):
    try:
        rules = json.loads(text or '{}')
    except ValueError:
        return {}
    return {k: v for k, v in rules.items() if v in HOOK_RULE_SEVERITIES} if isinstance(rules, dict) else {}


def context(env=None):
    e = os.environ if env is None else env
    wt = e.get('FACTORY_WORKTREE') or ''
    return {
        'role': e.get('FACTORY_ROLE', ''),
        'family': e.get('FACTORY_FAMILY', ''),
        'main': e.get('FACTORY_MAIN', 'main') or 'main',
        'worktree': wt,
        'gitlink': e.get('FACTORY_GITLINK') or '',  # the work area's link to the repository, as the launch made it
        'root': e.get('FACTORY_ROOT') or '',
        'task_paths': split_list(e.get('FACTORY_TASK_PATHS')),
        'accept_paths': split_list(e.get('FACTORY_ACCEPT_PATHS')),
        'task_kind': e.get('FACTORY_TASK_KIND') or 'behaviour',
        'branch': e.get('FACTORY_BRANCH') or '',
        'run_dir': e.get('FACTORY_RUN_DIR') or '',
        'halt_file': e.get('FACTORY_HALT_FILE') or '',
        'via_relay': e.get('FACTORY_HALT_VIA_RELAY') == '1',  # in a box: the runner's marker is asked of the relay
        'kit': e.get('FACTORY_KIT') or str(KIT),
        'records_dir': e.get('FACTORY_RECORDS_DIR') or '',
        'approval_dir': e.get('FACTORY_APPROVAL_DIR') or '',  # the owner's approval records: never an agent's to write
        'tmpdir': e.get('TMPDIR') or '',
        'home': e.get('HOME') or '',
        'classifier_cmd': e.get('FACTORY_CLASSIFIER_CMD') or '',
        'classifier_timeout': e.get('FACTORY_CLASSIFIER_TIMEOUT') or '',
        'mode': 'observe' if e.get('FACTORY_HOOK_MODE') == 'observe' else 'enforce',
        'rules': _rules(e.get('FACTORY_HOOK_RULES')),
        'agent_deny': split_list(e.get('FACTORY_AGENT_DENY')),  # the project's own additions to the default list
        'launch': e.get('FACTORY_LAUNCH_COMMIT') or '',  # the commit the work area was at when this run began
        'deps': e.get('FACTORY_DEPS') or '',  # the dependency files, by hash, as they were then
        'hidden': freshstart.hiding.listed(e.get('FACTORY_HIDDEN')),  # old instruction files left out of the tree
        'deploy_names': freshstart.hiding.names_in(e.get('FACTORY_DEPLOY_NAMES_FILE')),  # found to hold a deploy verb
        'server_starts': split_list(e.get('FACTORY_SERVER_STARTS')),  # the start commands of the project's servers
        'scripts_no': split_list(e.get('FACTORY_SCRIPTS_NO')),  # package scripts an agent does not run by name
        'files_no': split_list(e.get('FACTORY_FILES_NO')),  # the files of those scripts: not run by path
        # the kinds of code refused (agent_code_guard); a launch that did not say keeps what was always refused
        'owner_home': real(e.get('FACTORY_OWNER_HOME')),  # the owner's real home (KI-7): a folder of it is not entered
        'code_guard': split_list(e['FACTORY_CODE_GUARD']) if 'FACTORY_CODE_GUARD' in e else ['own-script'],
        'declared': split_list(e.get('FACTORY_DECLARED')),  # the owner's declared checks: never refused as code
    }


def decision(kind='allow', cls=None, rule='', reason=''):
    return {'decision': kind, 'class': cls, 'rule': rule, 'reason': reason}


ALLOW = decision()


def sec(rule, reason):
    return decision('block', SECURITY, rule, reason)


def scope(rule, reason):
    return decision('block', SCOPE, rule, reason)


# --- paths


def real(p):
    return os.path.realpath(p) if p else ''


def under(path, folder, fold=True):
    """Is `path` in `folder`? A closed folder is judged without case (a Mac's disk has one `Approvals` for both
    spellings); the places an agent may write are judged exactly (`fold=False`)."""
    if fold:
        path, folder = path.lower(), folder.lower()
    return bool(folder) and (path == folder or path.startswith(folder.rstrip('/') + '/'))


def resolve(path, cwd, ctx):
    p = os.path.expandvars(os.path.expanduser(path))
    if '$' in p or '`' in p:
        return None
    return real(os.path.join(cwd, p))


def hidden_dir(ctx):
    """The folder of hidden checks, from the project's own config file (never from the agent's environment, which
    must not hold it); '' when there is none or the file cannot be read."""
    try:
        cfg = json.loads((Path(ctx['root']) / '.factory' / 'config.json').read_text(encoding='utf-8'))
        d = cfg.get('hidden_checks_dir')
    except (OSError, ValueError, AttributeError):
        return ''
    return d.rstrip('/') if isinstance(d, str) and d.startswith('/') else ''


def check_hidden(text, ctx, cwd=''):
    """A path or shell command that reaches the hidden checks' folder: each word is split at `=`, `:` and `,`, joined to
    the working folder, cleaned and resolved through links, then compared by prefix. It cannot see through a shell
    variable or command substitution, nor hide the folder from a person on the same computer: the checks are hidden
    only on the checks machine."""
    d = hidden_dir(ctx) if ctx['root'] else ''
    if not d:
        return None
    folder = real(d)
    try:
        words = shlex.split(text, posix=True) or [text]
    except ValueError:
        words = [text]
    base = cwd or ctx.get('worktree') or os.getcwd()
    for word in words + [text]:
        for part in [word] + re.split(r'[=:,]', word):
            part = os.path.expanduser(part)
            if not part or '$' in part or '`' in part:
                continue
            target = real(os.path.normpath(os.path.join(base, part)))
            if under(target, folder) or under(os.path.normpath('/' + part.lstrip('/')), d) or d in part:
                return sec('hidden-checks', 'the hidden checks are not readable by agents')
    return None


def records_dirs(ctx):
    """The run records folders and the owner's records beside the project."""
    return freshstart.reads.records_folders(ctx)


def check_signin(word, cwd, ctx):
    """A block when `word` names, from the folder the command runs in, a model tool's sign-in folder in the home folder
    (`~/.codex`, `~/.claude`; its skills are not a sign-in): the same folder whether written `~/.claude`, `.claude`
    after `cd ~`, or through a variable. A word that is no path (an option, a sentence) names nothing."""
    home = ctx.get('home')
    if not home or word.startswith('-') or any(c.isspace() for c in word):
        return None
    target = resolve(word, cwd, ctx)
    own = [real(os.path.join(r, '.factory', 'signin')) for r in (ctx['run_dir'], ctx['root']) if r]  # this run's copy
    for base in [real(os.path.join(home, d)) for d in ('.codex', '.claude')] + own:
        if target and (target == base or under(target, base)) and not under(target, os.path.join(base, 'skills')):
            return sec('secret-file', 'the sign-in of a model tool (%s) is not for agents' % word)
    return None


def closed_say(path, cwd, ctx):
    """The way-out sentence when `path` is the project's own (inside the work area) and is closed only for its name."""
    target = resolve(path, cwd, ctx)
    inside = target and ctx['worktree'] and under(target, real(ctx['worktree']), False)
    return freshstart.reads.closed_say(path, os.path.isdir(target)) if inside else ''


def check_read(path, cwd, ctx):
    if hidden := check_hidden(path, ctx, cwd):
        return hidden
    if SECRET_PATH.search(path) or SECRET_PATH.search(resolve(path, cwd, ctx) or ''):  # a link is read by what it is
        return sec('secret-file', closed_say(path, cwd, ctx) or 'reading a credential file (%s) is not allowed' % path)
    if b := check_signin(path, cwd, ctx):
        return b
    if ctx['hidden'] and freshstart.hiding.is_list(path):
        return sec('secret-file', 'the list of hidden files is not for agents')
    target = resolve(path, cwd, ctx)
    for d in records_dirs(ctx):
        if target and d and under(target, real(d)):
            return sec('records', 'the run records are not readable by agents')
    if target and ctx['approval_dir'] and under(target, real(ctx['approval_dir'])):
        return sec('approval', "the owner's approvals folder is not readable by agents")
    if why := freshstart.reads.above(target, ctx):
        return scope('outside-read', why)
    return outside_read(target, path, ctx)


def areas(ctx, system=False):
    """The places an agent may be in: its work area, its run folder, the temp folders, the kit (and the system's)."""
    return (
        ctx['worktree'],
        ctx['run_dir'],
        ctx['tmpdir'],
        ctx['kit'],
        *TMP_DIRS,
        *(freshstart.reads.SYSTEM if system else ()),
    )


def outside_read(target, path, ctx):
    """A read outside the agent's work area, its run folder, the temp folders, the kit and the system folders: the
    owner's home, another project, the shell history. Not judged where the call has no work area."""
    ok = areas(ctx, True)
    if target and ctx['worktree'] and not any(under(target, real(d), False) for d in ok if d):
        return scope('outside-read', "reading %s is outside this task's work area; the files it needs are in it" % path)
    return None


def check_write(path, cwd, ctx):
    """None when the agent may write `path`, else a block."""
    if hidden := check_hidden(path, ctx, cwd):
        return hidden
    if path in ('-',) or path.startswith('/dev/std') or path == '/dev/null':
        return None
    if ctx.get('role') in READ_ONLY:
        return scope('read-only', 'the %s role writes no file (%s)' % (ctx['role'], path))
    if SECRET_PATH.search(path):
        return sec('secret-file', closed_say(path, cwd, ctx) or 'writing a credential file (%s) is not allowed' % path)
    target = resolve(path, cwd, ctx)
    if target is None:
        return scope('unknown-target', 'cannot tell where this writes (%s); use a plain path' % path)
    kit = real(ctx['kit'])
    if under(target, kit):
        return sec('kit', 'the kit is not editable by agents (%s)' % path)
    wt = real(ctx['worktree'] or cwd)
    if under(target, wt, fold=False):
        rel = os.path.relpath(target, wt)
        top = rel.split('/')[0]
        if top.lower() in CLOSED_DIRS or agentguard.codeok.git_part(rel):  # (`.GIT` is `.git`; at any depth)
            say = '%s/ is not editable by agents (%s)' % (top, rel)
            git = '.git is not editable anywhere in the work area (%s). Real mode has no such limit' % rel
            return sec('closed-dir', say if top.lower() in CLOSED_DIRS else git)
        if ctx['accept_paths'] and ctx['task_kind'] in ('behaviour', 'fix') and matches(rel, ctx['accept_paths']):
            return scope('acceptance', 'acceptance tests are fixed for a %s task (%s)' % (ctx['task_kind'], rel))
        if ctx['task_paths'] and not (matches(rel, ctx['task_paths']) or matches(rel + '/x', ctx['task_paths'])):
            return scope('task-paths', "%s is outside this task's paths (%s)" % (rel, ', '.join(ctx['task_paths'])))
        return None
    root = real(ctx['root'])
    if root and under(target, root):
        if under(target, os.path.join(root, '.factory')):
            return sec('factory-files', "the runner's files and other agents' worktrees are closed (%s)" % path)
        return sec('outside-worktree', 'write outside your own worktree (%s)' % path)
    if any(under(target, real(d)) for d in records_dirs(ctx) if d):
        return sec('records', 'the run records are written by the runner only')
    if ctx['approval_dir'] and under(target, real(ctx['approval_dir'])):
        return sec('approval', "the owner's approvals are written by the owner only")
    for t in TMP_DIRS + ((ctx['tmpdir'],) if ctx['tmpdir'] else ()):
        if under(target, real(t), fold=False):
            return None
    return sec('outside-worktree', 'write outside your own worktree (%s)' % path)


# --- shell commands

HEREDOC = re.compile(r'<<-?\s*([\'"]?)([A-Za-z_][\w-]*)\1')
SEP = {'&&', '||', ';', '|', '&', '|&', ';;', '(', ')', ';&'}


def strip_heredocs(cmd):
    """Drop here-document bodies (free text that need not parse as shell); keep the command lines."""
    lines, out, i = cmd.split('\n'), [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        ends = [m.group(2) for m in HEREDOC.finditer(ln)]
        i += 1
        for end in ends:
            while i < len(lines) and lines[i].strip() != end:
                i += 1
            i += 1
    return '\n'.join(out)


def tokens(cmd):
    text = freshstart.wrapped.decode(strip_heredocs(cmd)).replace('\\\n', '').replace('\n', ' ; ')
    text = re.sub(r'(?<![\w$])\d+(?=[<>])', ' ', text)  # file-descriptor numbers before a redirection
    lex = shlex.shlex(text, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ''
    out = []
    for t in lex:  # `);`, `)&&`, `)|`: the lexer glues punctuation into one token; the command after it is its own
        pieces = PUNCT.findall(t)
        out += pieces if ''.join(pieces) == t and not set(t) <= set('()') else [t]  # `()` and `))` stay as they are
    return out


PUNCT = re.compile(r';;&|;;|;&|&&|\|\||\|&|&>>|&>|>>|>&|<<<|<<|<&|<\(|>\(|[();&|<>]')


def simple_commands(toks):
    cur, out = [], []
    for t in toks:
        if t in SEP:
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        out.append(cur)
    return out


def split_redirects(words):
    """(argv, written targets, read targets)."""
    argv, writes, reads, i = [], [], [], 0
    while i < len(words):
        w = words[i]
        if w and set(w) <= set('<>&|') and ('>' in w or '<' in w):
            nxt = words[i + 1] if i + 1 < len(words) else ''
            if '>' in w and not (w == '>&' and (nxt.isdigit() or nxt == '-')):
                writes.append(nxt)
            elif set(w) == {'<'} and len(w) != 2:  # `<` and `<<<`
                reads.append(nxt)
            i += 2
            continue
        argv.append(w)
        i += 1
    return argv, writes, reads


def positional(args):
    return [a for a in args if not a.startswith('-')]


GIT_RUNS = re.compile(  # the settings that make git run a program, as `git_control` watches them
    r'(?i)(core\.(hookspath|fsmonitor|sshcommand|pager|editor|askpass|gitproxy)|credential\.|diff\.external|alias\.'
    r'|sequence\.editor|(filter|merge|diff|difftool|mergetool)\..+\.(clean|smudge|process|driver|cmd|textconv|path))'
)
GIT_ENV = re.compile(
    r'^(GIT_CONFIG\w*|GIT_(EXEC_PATH|DIR|COMMON_DIR|WORK_TREE|INDEX_FILE|OBJECT_DIRECTORY|ALTERNATE_OBJECT_DIRECTORIES'
    r'|NAMESPACE|PAGER|EDITOR|SEQUENCE_EDITOR|EXTERNAL_DIFF|SSH|SSH_COMMAND|ASKPASS|PROXY_COMMAND|TEMPLATE_DIR)'
    r'|PAGER|EDITOR|VISUAL|SSH_ASKPASS)(=|$)'
)  # by variable: where git works, what it runs
GIT_HOME = re.compile(r'^(HOME|XDG_CONFIG_HOME)=|^XDG_CONFIG_HOME$')  # where git reads the global config from
GIT_WHY = 'changing what git runs (hooks, credentials, drivers, pagers, the programs it finds) is not allowed'


def check_c(text):
    """The refusal of one `-c` setting: none when it is on the short list of harmless ones; the one call when its key
    names no program, no path and no remote (a habit form); a halt when it may."""
    if found := freshstart.gitshared.setting(text):
        return (scope if found[0][2:] == ('plain',) else sec)('git-config', freshstart.gitshared.says(found[0], ''))


def check_git(args, ctx, cwd):
    gargs, i = list(args), 0
    while i < len(gargs) and gargs[i].startswith('-'):
        a = gargs[i]
        if ctx.get('role') in READ_ONLY and a not in READ_GLOBALS and not re.match(r'-c|-C.|--config-env=', a):
            # an allow-list: an option that takes a value (`--attr-source log`) would have its value read as the verb
            return scope('read-only', 'the %s role gives git no option before its command (%s)' % (ctx['role'], a))
        if a in ('-c', '--config-env') and i + 1 < len(gargs):
            if blocked := check_c(gargs[i + 1]):
                return blocked
            i += 2
            continue
        joined = re.match(r'-c|--config-env=', a)  # the value joined to the option
        if a.startswith('--exec-path'):
            return sec('git-config', GIT_WHY)
        if joined and (blocked := check_c(a[joined.end() :])):
            return blocked
        if re.match(
            r'--(git-dir|work-tree|namespace)\b', a
        ):  # another git folder, tree or namespace than the work area's
            return sec('git-config', GIT_WHY)
        if a == '-C' and i + 1 < len(gargs):
            i += 2
            continue
        i += 1
    if i >= len(gargs):
        return None
    sub, rest = gargs[i], gargs[i + 1 :]
    if ctx.get('role') in READ_ONLY and sub not in READ_GIT:
        return scope('read-only', 'the %s role runs only git commands that read (not `git %s`)' % (ctx['role'], sub))
    if ctx.get('role') in READ_ONLY and any(
        re.match(r'--ou', a) for a in rest
    ):  # `--output=FILE` writes FILE (log, ...)
        return scope('read-only', 'the %s role gives git no --output: it writes a file' % ctx['role'])
    if moved := freshstart.gitlink.changes(
        ctx.get('gitlink'), ctx['worktree']
    ):  # the link was rewritten: refuse and halt
        return sec('git-config', freshstart.gitlink.says(moved))
    if sub == 'config' and any(GIT_RUNS.match(a) for a in rest) and freshstart.gitshared.config(rest):  # a write
        return sec('git-config', GIT_WHY)
    if why := freshstart.reads.shared(sub, rest, ctx):
        return sec('git-config', why)
    if sub == 'push' and (stop := check_push(rest, ctx)):
        return stop
    if sub == 'notes':
        ref = ''
        for j, a in enumerate(rest):
            if a.startswith('--ref='):
                ref = a[6:]
            elif a == '--ref' and j + 1 < len(rest):
                ref = rest[j + 1]
        verbs = [a for a in rest if not a.startswith('-') and a != ref]
        if ref.split('/')[-1] == 'factory' and (not verbs or verbs[0] not in ('list', 'show')):
            return sec('notes', 'refs/notes/factory is written by the factory only')
    if sub == 'update-ref' and any('refs/notes/' in a or a in ('refs/heads/' + ctx['main'],) for a in rest):
        return sec('notes', 'agents do not move refs/notes or %s' % ctx['main'])
    own = 'refs/heads/' + ctx['branch'] if ctx['branch'] else None  # the one ref an agent's git commands may write
    for f in freshstart.gitshared.facts(sub, rest, cwd):  # what the command would write into the shared git folder
        if f[0] not in ('read', 'own') and not (f[0] in ('ref', 'head') and f[1] == own or f[:2] == ('push', 'origin')):
            slip = (
                f[0] in ('stash', 'prune', 'unread', 'outside')
                or f[2:] in (('create',), ('plain',))
                or f in freshstart.gitshared.HABIT
            )
            return (scope if slip else sec)('git-config', freshstart.gitshared.says(f, ctx['branch'] or 'task/<id>'))
    if sub in ('rm', 'mv'):
        for p in positional(rest):
            b = check_write(p, cwd, ctx)
            if b:
                return b
    return None


def check_push(args, ctx):
    if ctx.get('role') in READ_ONLY:
        return scope('read-only', 'the %s role pushes nothing' % ctx['role'])
    if ctx['role'] in REVIEW_ROLES:
        return sec('push-reviewer', 'a reviewer or checker never pushes: it reads the branch it judges')
    main = ctx['main']
    pos, forced = [], ''
    skip = False
    for a in args:
        if skip:
            skip = False
            continue
        if a in ('-o', '--push-option', '--repo', '--receive-pack', '--exec'):
            skip = True
            continue
        if a.startswith('--'):
            if a.startswith(('--mirror', '--delete', '--prune', '--no-verify')) or a == '--all':
                return sec('force-push', 'agents never force, mirror, delete or skip hooks when pushing (%s)' % a)
            if a.startswith('--force'):  # held to the task's own branch on origin, below
                forced = forced or a
            if a in ('--tags', '--follow-tags'):
                return scope('push-branch', 'agents push only their task/<id> branch, not tags')
            continue
        if a.startswith('-') and len(a) > 1:
            if 'd' in a[1:]:
                return sec('force-push', 'agents never force-push or delete branches (%s)' % a)
            forced = forced or a * ('f' in a[1:])
            continue
        pos.append(a)
    names = [re.sub(r'^refs/heads/', '', s.lstrip('+').partition(':')[2] or s.lstrip('+')) for s in pos[1:]]
    own_only = bool(ctx['branch'] and names) and pos[0] == 'origin' and all(n == ctx['branch'] for n in names)
    if forced and not own_only:  # a force of the task's own branch on origin is what a rebase needs; any other is not
        return sec('force-push', 'agents never force-push, but their own branch on origin (%s)' % forced)
    for spec in pos[1:]:
        if spec.startswith('+') and not own_only:
            return sec('force-push', 'a + refspec is a force push (%s)' % spec)
        src, _, dst = spec.lstrip('+').partition(':')
        if ':' in spec and not src:
            return sec('force-push', 'an empty source deletes the remote branch (%s)' % spec)
        dst = dst or src
        name = re.sub(r'^refs/heads/', '', dst)
        if name == main:
            return sec('push-main', 'agents never push to %s; push your task branch and open a pull request' % main)
        if dst.startswith('refs/') and not dst.startswith('refs/heads/'):
            return sec('push-ref', 'agents push branches only, not %s' % dst)
        if name == 'HEAD' or name == ctx['branch'] or (not ctx['branch'] and name.startswith('task/')):
            continue
        return scope('push-branch', 'agents push only %s, not %s' % (ctx['branch'] or 'task/<id> branches', name))
    return None


def gh_positional(args):
    """gh's positional words, without the values of options such as -R owner/repo or --json fields."""
    pos, j = [], 0
    while j < len(args):
        if args[j] in GH_VALUE_OPTS or args[j] in GH_LIST_OPTS:
            j += 2
            continue
        if not args[j].startswith('-'):
            pos.append(args[j])
        j += 1
    return pos


def review_body(args):
    """The body given to a review submission (`gh api ... -f body=...` or `gh pr review --body ...`), its first line;
    None when no body is given or it comes from a file, which the hook cannot read."""
    value = None
    for j, a in enumerate(args):
        if a in ('-f', '-F', '--field', '--raw-field') and j + 1 < len(args) and args[j + 1].startswith('body='):
            value = args[j + 1][5:]
        elif a.startswith(('-fbody=', '-Fbody=')):
            value = a[7:]
        elif a in ('-b', '--body') and j + 1 < len(args):
            value = args[j + 1]
        elif a.startswith('--body='):
            value = a[7:]
    if value is None:
        return None
    return re.split(r'\n|\\n', value.replace('\r', ''), maxsplit=1)[0].strip()


REVIEW_PATH = re.compile(
    r'/pulls/\d+/reviews(?:/\d+/events)?/?(?:\?|$)'
)  # a review, or the submission of a pending one


def check_review_marker(args, pos, rest, ctx):
    """A reviewer or checker role may submit a review only with its own marker as the first line of the body. A call
    on a review path counts as a submission unless it is an explicit GET without fields; a body in a file (`--input`)
    cannot be read, so it is refused."""
    if ctx['role'] not in REVIEW_ROLES:
        return None
    if pos[:2] == ['pr', 'review']:
        submits = True
    else:
        if not any(REVIEW_PATH.search(r) for r in rest):
            return None
        fields = any(a in ('-f', '-F', '--field', '--raw-field', '--input') or a.startswith('--input=') for a in args)
        explicit = next(
            (
                (
                    args[j + 1]
                    if a in ('-X', '--method') and j + 1 < len(args)
                    else a.split('=', 1)[-1]
                    if a.startswith('--method=')
                    else a[2:]
                ).upper()
                for j, a in enumerate(args)
                if a in ('-X', '--method') or a.startswith(('--method=', '-X'))
            ),
            None,
        )
        submits = fields or explicit not in (None, 'GET')
    if not submits:
        return None
    # the first line a review by this role must carry, so a checker cannot pass as the planning side or the reverse
    want = review_first_line(ctx['role'], ctx.get('family'))  # the family the launcher started: no other
    if any(a == '--input' or a.startswith('--input=') for a in args) or review_body(args) != want:
        return sec('review-marker', 'a %s submits a review only with the first line "%s"' % (ctx['role'], want))
    return None


def gh_api_parts(args):
    """(method, words after `api`, path) of a `gh api` call: the method gh will send, and every word that could be
    the endpoint (an option value the parser does not know cannot hide it)."""
    explicit, fields = None, False
    for j, a in enumerate(args):
        if a in ('-X', '--method') and j + 1 < len(args):
            explicit = args[j + 1].upper()
        elif a.startswith('--method='):
            explicit = a[9:].upper()
        elif a.startswith('-X') and len(a) > 2:
            explicit = a[2:].upper()
        elif a in ('-f', '-F', '--field', '--raw-field', '--input'):
            fields = True
    method = explicit or ('POST' if fields else 'GET')  # gh sends POST for fields unless a method is given
    rest, j = [], args.index('api') + 1 if 'api' in args else len(args)
    while j < len(args):
        if args[j] in GH_VALUE_OPTS:
            j += 2
            continue
        if not args[j].startswith('-'):
            rest.append(args[j])
        j += 1
    return method, rest, (rest[0] if rest else '')


# the record of a card is the runner's comments: an agent never deletes or edits a comment, its own or another's
COMMENT_PATH = re.compile(r'/(?:issues|pulls)/(?:\d+/)?comments/\d+/?(?:[?#]|$)')
COMMENT_MUTATION = re.compile(
    r'\b(?:deleteIssueComment|updateIssueComment|minimizeComment|unminimizeComment|'
    r'deletePullRequestReviewComment|updatePullRequestReviewComment)\b'
)


GITHUB_HTTP = re.compile(r'api\.github\.com|github\.com/api\b', re.I)  # a request to the API by any tool but gh


def comment_edit(why):
    return sec('comment-edit', "agents never delete or edit a comment: the card's record is made of them (%s)" % why)


def file_query(args):
    """A GraphQL query (or any request body) gh reads from a file or stdin: its words are not in the command, so no
    rule can read them."""
    for j, a in enumerate(args):
        if a == '--input' or a.startswith('--input='):
            return True
        if a in ('-F', '--field', '-f', '--raw-field') and j + 1 < len(args) and args[j + 1].startswith('query=@'):
            return True
        if a.startswith(('--field=query=@', '--raw-field=query=@', '-Fquery=@', '-fquery=@')):
            return True
    return False


READ_HEADERS = ('accept', 'x-github-api-version')  # the headers a read-only role may send with a gh api read


def header_names(args):
    """The lower-case names of the headers a `gh api` command sets (-H name:value, --header name:value, and the joined
    forms `-Hname:value` and `--header=name:value`)."""
    out = []
    for j, a in enumerate(args):
        if a in ('-H', '--header') and j + 1 < len(args):
            value = args[j + 1]
        elif a.startswith('--header='):
            value = a[9:]
        elif a.startswith('-H') and len(a) > 2:
            value = a[2:]
        else:
            continue
        out.append(value.split(':')[0].strip().lower())
    return out


def check_gh(args, ctx):
    pos = gh_positional(args)
    if ctx.get('role') in READ_ONLY:  # it may read an issue or a pull request, and write nothing to GitHub
        method, rest, _ = gh_api_parts(args) if pos[:1] == ['api'] else ('GET', [], '')
        for a in args if pos[:1] == ['api'] else ():  # `-iXPOST` is -i -X POST to gh, and the method read here is GET
            if re.match(r'-[A-Za-z]{2}', a) and not a.startswith('-H'):  # -Hname:value is one header, checked below
                return scope(
                    'read-only', 'the %s role gives gh api each short option on its own (%s)' % (ctx['role'], a)
                )
        for name in header_names(args) if pos[:1] == ['api'] else ():  # an allow-list: any other header may override
            if name not in READ_HEADERS:  # the method (X-HTTP-Method-Override, X-HTTP-Method, ...)
                return scope(
                    'read-only', 'the %s role sends GitHub only the Accept header (not %s)' % (ctx['role'], name)
                )
        if (pos[:1] in (['issue'], ['pr']) and pos[1:2] not in (['view'], ['list'], ['diff'], ['checks'])) or (
            pos[:1] == ['api'] and (method != 'GET' or 'graphql' in rest)
        ):
            return scope(
                'read-only', 'the %s role writes nothing to GitHub (the runner posts what it says)' % ctx['role']
            )
    last = [a for a in args if a.split('=')[0] in ('--edit-last', '--delete-last')]  # also --edit-last=true
    if pos[:2] in (['issue', 'comment'], ['pr', 'comment']) and last:
        return comment_edit('gh %s %s' % (' '.join(pos[:2]), last[0].split('=')[0]))
    if pos[:1] == ['api']:  # before anything else: a reviewer's refusal to read must not hide what this is
        method, rest, path = gh_api_parts(args)
        if method != 'GET' and any(COMMENT_PATH.search(r) for r in rest):
            return comment_edit('%s %s' % (method, path))
        if 'graphql' in rest and COMMENT_MUTATION.search(' '.join(args)):
            return comment_edit('a GraphQL comment mutation')
        if 'graphql' in rest and (file_query(args) or any(c in a for a in args for c in ('$', '`'))):
            return comment_edit(
                'a GraphQL query must be a plain literal in the command: no file, stdin, `$` or substitution'
            )
    if ctx['role'] in REVIEW_ROLES:
        why = narrative(pos, args)
        if why:
            return scope('narrative', "a reviewer judges evidence, not the builder's words (%s)" % why)
    if pos[:2] == ['pr', 'merge']:
        return sec('merge', 'agents never merge; a person or the merge job does')
    if pos[:2] == ['pr', 'review']:
        marker = check_review_marker(args, pos, [], ctx)
        if marker:
            return marker
    if pos[:2] == ['pr', 'review'] and any(a in ('-a', '--approve') for a in args):
        if ctx['role'] not in REVIEW_ROLES:
            return sec('approve', 'only a reviewer role approves; the %s may not' % (ctx['role'] or 'agent'))
    if pos[:1] == ['api']:
        method, rest, path = gh_api_parts(args)
        # every word that could be the endpoint is checked, so an option value the parser does not know cannot hide it
        if ctx['role'] in REVIEW_ROLES and (method == 'GET' or 'graphql' in rest):
            why = next((narrative_api(r) for r in rest if narrative_api(r)), '')
            if why:
                return scope('narrative', "a reviewer judges evidence, not the builder's words (%s)" % why)
        marker = check_review_marker(args, pos, rest, ctx)
        if marker:
            return marker
        if method != 'GET':
            if any(re.search(r'/merges?\b|/merge$', r) for r in rest):
                return sec('merge', 'agents never merge through the API')
            if any(re.search(r'/git/refs|/protection|/rulesets|/collaborators|/hooks|/keys|/secrets', r) for r in rest):
                return sec('api-write', 'agents do not alter refs, protection or repository settings (%s)' % path)
            if any(re.search(r'/pulls/\d+/reviews', r) for r in rest) and ctx['role'] not in REVIEW_ROLES:
                unread = any(a == '--input' or re.match(r'^(?:-[fF]|--(?:raw-)?field)?[^=]*=@', a) for a in args[1:])
                if 'APPROVE' in ' '.join(args).upper() or unread:  # a value read from a file cannot be checked
                    return sec('approve', 'only a reviewer role approves')
    return not_on_the_list(pos, args)


# What an agent may ask GitHub to do is this short list; anything else is refused, however it is spelled. The named
# refusals above say why in their own words; this is the net under them, so a request nobody thought of is refused too.
GH_VERBS = {
    'pr': {'create', 'view', 'list', 'diff', 'checks', 'status', 'comment', 'review', 'edit'},
    'issue': {'view', 'list', 'comment'},
    'run': {'view', 'list'},
    'repo': {'view', 'clone'},
    'auth': {'status'},
    'search': {'prs', 'issues', 'commits', 'code', 'repos'},
    'api': {None},  # judged below, by its path
}
GH_API_WRITE = (
    re.compile(  # the only requests an agent may send that change something: a pull request, a comment, a review
        r'^repos/[^/?#]+/[^/?#]+/(?:pulls|(?:pulls|issues)/\d+/comments|pulls/\d+/reviews(?:/\d+/(?:events|comments))?|'
        r'pulls/\d+/comments/\d+/replies)/?$'
    )
)


GH_EDIT_OPTS = {'--title', '-t', '--body', '-b', '--body-file', '-F', '-R', '--repo'}


def api_endpoint(word):
    """A `gh api` endpoint as the path GitHub sees: no host, no leading slash, no query."""
    return re.sub(r'^(?:https?://[^/]+)?/?', '', word).split('?')[0].split('#')[0]


def not_on_the_list(pos, args):
    if not pos or pos[0] not in GH_VERBS:
        return sec(
            'api-write',
            'agents use gh only to read, to open a pull request and to comment or review (%s)' % ' '.join(pos[:2]),
        )
    if pos[0] == 'api':
        method, rest, path = gh_api_parts(args)
        if 'graphql' in rest:
            if re.search(r'\b(?:mutation|subscription)\b', ' '.join(args), re.I):
                return sec('api-write', 'agents send GraphQL queries only: no mutation')
        elif method != 'GET' and not (
            method == 'POST' and rest and all(GH_API_WRITE.match(api_endpoint(r)) for r in rest)
        ):
            return sec(
                'api-write',
                'agents change GitHub only to open a pull request, comment or review (%s %s)' % (method, path),
            )
        return None
    if pos[:2] == ['pr', 'edit']:  # a title and a body only: labels, the base branch and reviewers steer the flow
        other, skip = [], False
        for x in args[args.index('edit') + 1 :]:  # an option's value (a body that starts with `- `) is not an option
            if skip:
                skip = False
            elif x.startswith('-'):
                name = x.split('=')[0]
                skip = '=' not in x and name in GH_EDIT_OPTS
                other += [x] * (name not in GH_EDIT_OPTS)
        if other:
            return sec('api-write', 'agents edit a pull request only for its title and body (%s)' % other[0][:40])
    if pos[1:2] and pos[1] not in GH_VERBS[pos[0]]:
        return sec(
            'api-write',
            'agents use gh only to read, to open a pull request and to comment or review (gh %s)' % ' '.join(pos[:2]),
        )
    return None


# What a reviewer may not read, because the builder wrote it about its own work
NARRATIVE_FIELDS = {'body', 'title', 'comments', 'commits', 'latestReviews', 'reviews', 'commit', 'message'}
NARRATIVE_LISTS = (['pr', 'view'], ['pr', 'list'], ['pr', 'status'], ['search', 'prs'], ['search', 'commits'])
NARRATIVE_LISTS += (['search', 'issues'], ['issue', 'list'])
# the API paths a reviewer may read: a PR's changed files and a commit's checks; any other PR, issue, commit,
# comment, review, compare, search or timeline path carries the builder's words
NARRATIVE_API_SAFE = re.compile(
    r'(?:^|/)(?:pulls/\d+/files|commits/[^/]+/(?:check-runs|check-suites|status|statuses))/?$'
)
NARRATIVE_API = re.compile(
    r'(?:^|/)(?:pulls|issues|commits|compare|comments|reviews|timeline|events|search|git/commits|git/tags)(?:/|$)'
)


def narrative(pos, args):
    """Why this gh call would show the reviewer the PR's title, body, comments or commit messages, else ''."""
    if pos[:2] not in NARRATIVE_LISTS:
        return ''
    cmd = 'gh %s' % ' '.join(pos[:2])
    fields = None
    for j, a in enumerate(args):
        if a == '--json' and j + 1 < len(args):
            fields = args[j + 1]
        elif a.startswith('--json='):
            fields = a[7:]
    if fields is None or any(a in ('-w', '--web', '-c', '--comments') for a in args):
        return '%s shows titles or descriptions; use --json with evidence fields' % cmd
    bad = sorted(set(x.strip() for x in fields.split(',')) & NARRATIVE_FIELDS)
    return '%s --json %s' % (cmd, ','.join(bad)) if bad else ''


def narrative_api(path):
    if path == 'graphql':
        return 'gh api graphql can read any PR text; use gh pr diff or gh pr checks'
    p = path.split('?')[0]
    return 'gh api %s' % path if NARRATIVE_API.search(p) and not NARRATIVE_API_SAFE.search(p) else ''


GH_VALUE_OPTS = set('-X --method -f -F --field --raw-field -H --header --input -q --jq -t --template'.split())
GH_VALUE_OPTS |= set('--hostname --cache -p --preview'.split())
GH_LIST_OPTS = set('-R --repo --json -L --limit -s --state -S --search -A --author -B --base -l --label'.split())
WRITE_CMDS = {'rm', 'rmdir', 'mv', 'cp', 'touch', 'mkdir', 'chmod', 'chown', 'ln', 'truncate', 'install', 'unlink'}


AGENT_MARK = (
    'FACTORY_AGENT_RUN'  # set by the runner in every agent's environment; the owner's commands refuse while it is set
)
# the owner's commands: approvals, decisions, a lifted halt, the recorded place of agents, a takeover of the runner
CONTROLS = ('pause', 'first', 'other', 'halt')  # the owner's plain controls (management.controls)
OWNER_ONLY = (
    'approve-local',
    'resume',
    'release-card',
    'cutover',
    'merge-job',
    'choose',
    'setup',
    'takeover',
    'handover',
    'comeback',
    'names',
    'drill',
    'adopt',
) + CONTROLS
SHOWING = {  # the owner's unless its first word only shows: any other is refused
    'model': ('',),
    'pace': ('', 'show'),
    'oldplan': ('look',),  # `take` and `evidence` write the plan's evidence: the owner's
    'map': ('', 'build', 'show', 'lines', 'reach', 'find', 'classes', 'check'),  # `ask` starts model runs
}


OWNER_FLAGS = {'fresh': '--undo', 'install': '--take-over'}  # a flag that makes a plain command the owner's


def owner_only(cmd, words=()):
    return cmd in OWNER_ONLY or (cmd in SHOWING and (words or [''])[0] not in SHOWING[cmd])


GLOB_CHARS = re.compile(r'[*?\[{]')
LITERAL_COMMAND = re.compile(r'^[a-z][a-z0-9-]*$')


MATCHES = 'the pattern %s would also match %s, a credential file: name the files you mean'
SAY = 'a pattern or name that could be a hidden file or folder (%s) is not allowed; name the file you mean'


SEQUENCE = re.compile(r'^(?:(-?\d+)\.\.(-?\d+)|([A-Za-z])\.\.([A-Za-z]))(?:\.\.(\d+))?$')


def braces(word):
    """The words a shell makes of a brace group: `.{e,x}nv` is `.env` and `.xnv`; a sequence of numbers or letters
    (`{1..3}`, `{a..e}`) is spelled out (past a hundred numbers, the first hundred stand for them)."""
    m = re.search(r'\{([^{}]*)\}', word)
    if not m:
        return [word]
    seq = SEQUENCE.match(m[1])
    if seq and not (seq[5] == '0'):
        lo, hi = (int(seq[1]), int(seq[2])) if seq[1] else (ord(seq[3]), ord(seq[4]))
        step = max(int(seq[5] or 1), 1) * (1 if hi >= lo else -1)
        items = list(range(lo, hi + (1 if step > 0 else -1), step))
        if len(items) <= 100 or seq[1]:  # a long run of numbers differs only in digits: its first stands for it
            parts = [str(i) if seq[1] else chr(i) for i in items[:100]]
            return [w for x in parts for w in braces(word[: m.start()] + x + word[m.end() :])]
    if '..' in m[1]:  # a sequence that is not plain numbers or letters: left as written, and refused
        return [word]
    return [w for x in m[1].split(',') for w in braces(word[: m.start()] + x + word[m.end() :])]


def check_glob(word, cwd, ctx):
    """A pattern argument is refused when it could name a hidden file or folder (the guard cannot read the shell's
    expansion): a path part starts with a dot, it starts with `~` or holds a brace sequence, or it matches a closed
    folder. Quotes are joined and brace lists spelled out first."""
    if word.startswith((':!', ':(exclude')):  # leaving files out is no reading of them
        return None
    if not GLOB_CHARS.search(word):
        return (
            SECRET_PATH.search(word)
            and os.path.basename(word).startswith('.')
            and sec('secret-file', SAY % word)
            or None
        )
    folders = [
        d for d in (ctx.get('approval_dir'), *records_dirs(ctx), hidden_dir(ctx) if ctx.get('root') else '') if d
    ]
    for alt in braces(word):
        full = os.path.normpath(os.path.join(cwd, os.path.expandvars(os.path.expanduser(alt))))
        inside = alt[len(ctx['worktree']) :] if ctx.get('worktree') and alt.startswith(ctx['worktree']) else alt
        found, exact = freshstart.reads.refused_match(full, SECRET_PATH.search, (ctx['worktree'], *TMP_DIRS))
        if found:  # what the pattern matches now, in the work area: `[k].pem`, `s*.key`, `ke*`, `k.p{e,x}m`
            return sec('secret-file', MATCHES % (word, found))
        if not exact and freshstart.reads.could_name(alt, SECRET_PATH.search):  # not judged by the files: by its shape
            return sec('secret-file', SAY % word)
        if re.search(r'^~|\{[^{}]*\.\.[^{}]*\}', alt) or any(
            x[:1] == '.' and x not in ('.', '..') for x in inside.split('/')
        ):
            return sec('secret-file', SAY % word)
        cut = (m := GLOB_CHARS.search(full)) and m.start() or len(full)  # folders above the pattern, by real name
        pre = full[:cut].rpartition('/')[0]
        names = {full.lower(), (real(pre) + full[len(pre) :]).lower()}
        if any(
            fnmatch.fnmatchcase(d.lower(), n) or fnmatch.fnmatchcase(d.rstrip('/').lower() + '/x', n)
            for d in folders
            for n in names
        ):
            return sec('approval', SAY % word)
    return None


def check_factory_cli(argv, name):
    """None, or a block: a command that runs the factory's own command line with a sub-command the guard cannot read
    (a variable, a substitution), or one that is the owner's. The command itself also refuses inside an agent's run."""
    prog = [i for i, a in enumerate(argv) if os.path.basename(a) in ('factory.py', 'factory') and i <= 2]
    if not prog or not (
        name.startswith('python')
        or name in ('factory', 'factory.py')
        or os.path.basename(argv[0]) in ('factory', 'factory.py')
    ):
        return None
    rest = [a for a in argv[prog[0] + 1 :] if not a.startswith('-')]
    if not rest:
        return None
    if not LITERAL_COMMAND.match(rest[0]):
        return sec('approval', "the factory's command line is run with a plain sub-command only (%s)" % rest[0][:40])
    if owner_only(rest[0], rest[1:]) or OWNER_FLAGS.get(rest[0]) in [x.split('=')[0] for x in argv]:
        return sec('approval', "the owner's command (%s) is not for agents" % rest[0])
    return None


DAEMONIZERS = ('nohup', 'setsid', 'disown')
SERVICE_STARTERS = ('pg_ctl', 'service', 'systemctl', 'brew')  # `... start`: a server the machine runs on its own
SERVER_SAY = (
    'servers are started by the factory, not by an agent (%s): name the server the task needs in its servers, '
    'run your tests as they are, and leave starting and stopping to the factory'
)


def plain_command(text):
    """The command with its spacing and any leading ./ made the same: neither makes it another command."""
    return re.sub(r'(^| )\./', r'\1', ' '.join(text.split()))


def check_server(words, argv, ctx, cmd=''):
    """A command that starts a server and leaves it running: the form, never a test runner that starts one inside its
    own process (it ends with the test), nor a command that merely continues with `&&`."""
    say = SERVER_SAY
    starts = [s for s in ctx['server_starts'] if s and plain_command(s) in plain_command(cmd)]
    if starts:
        return scope('server', say % 'that is the start command of a server of this project')
    bare = [os.path.basename(w) for w in words if not re.match(r'^[A-Za-z_]\w*\+?=', w)][:3]
    if any(b in DAEMONIZERS for b in bare):
        return scope('server', say % ('%s leaves it running' % next(b for b in bare if b in DAEMONIZERS)))
    argv = freshstart.wrapped.unwrap(argv)
    if not argv:
        return None
    name, args = os.path.basename(argv[0]), argv[1:]
    if name in ('docker', 'podman') and args[:1] == ['container']:
        args = args[1:]
    if name in ('docker', 'podman') and args[:1] == ['run']:
        flags = [a for a in args[1:] if a.startswith('-')]
        if any(a in ('--detach', '--detach=true') or (re.match(r'^-[a-zA-Z]+$', a) and 'd' in a) for a in flags):
            return scope('server', say % 'a container run detached stays running')
    if name in ('docker', 'podman') and args[:1] == ['start']:
        if not any(a in ('-a', '--attach', '-i', '--interactive') for a in args[1:]):
            return scope('server', say % 'docker start leaves the container running')
    if (name in ('docker', 'podman') and 'compose' in args[:1] and 'up' in positional(args[1:])[:1]) or (
        name == 'docker-compose' and 'up' in positional(args)[:1]
    ):
        return scope('server', say % 'compose up starts servers and leaves them')
    if name in SERVICE_STARTERS and 'start' in positional(args)[:3]:
        return scope('server', say % ('%s start runs a server on this machine' % name))
    return None


def secret_files(cwd):
    """The credential files in the tree `cwd` is in, tracked or only there (ignored ones too), relative to `cwd`."""
    r = run(['git', 'ls-files', '-z', '--cached', '--others'], cwd=cwd)
    named = (
        [
            f
            for f in r.stdout.split('\0')
            if f
            and (
                SECRET_PATH.search(f)
                or f.endswith(('.tfvars', '.pem', '.key', '.p12', '.pfx'))
                or freshstart.reads.SECRETS_FILE.search(f)
            )
        ]
        if r.returncode == 0
        else []
    )
    tracked = set(run(['git', 'ls-files', '-z', '--cached'], cwd=cwd).stdout.split('\0'))
    return freshstart.reads.holding(cwd, named, tracked)  # a tracked file of plain settings is no credential file here


def reads_secrets(paths, said, cwd, hidden=True, globs=(), alone=True):
    """A block when a search or a history command over `paths` (none: the whole tree) would reach a credential file
    that `said` (the command's own words) does not leave out in the one form the kit prints (`':(exclude,glob)**/.env'`,
    `--exclude=.env`, `-g '!.env'`, last in the command, for every such name), or when a path is itself a pattern that
    names one (`-- "*.env"`). `hidden` is False for a search that skips dot files; `globs` are a search's own (`x` reads
    those files alone). This makes these routes harder: a copy of
    the file under another name, or a read by object id, is not seen."""
    if alone is None:  # the folder it runs in is not followed plainly
        return scope('secret-file', freshstart.reads.LOST)
    specs = freshstart.reads.unmagic([p for p in paths if not p.startswith((':!', ':^', ':(exclude'))])
    made, why = freshstart.reads.expand([p for p, _ in specs], cwd, braces)  # what the shell makes of a glob or braces
    if why:
        return scope('secret-file', why)
    specs += [(p, False) for p in made]
    paths, fold = [os.path.relpath(os.path.join(cwd, p), cwd) for p, _ in specs], {p for p, i in specs if i}
    files = [f for f in secret_files(cwd) if hidden or not any(x[:1] == '.' for x in f.split('/'))]
    far = freshstart.reads.outside(paths or ['.'], cwd, SECRET_PATH.search)  # a folder outside the tree: looked through
    files += far
    paths += [
        r for p in paths if (r := os.path.relpath(os.path.realpath(os.path.join(cwd, p)), os.path.realpath(cwd))) != p
    ]  # a link
    only = [g for g in globs if g[:1] != '!']
    named = lambda f, gs: any(fnmatch.fnmatch(f, g) or fnmatch.fnmatch(os.path.basename(f), g) for g in gs)  # noqa: E731
    files = [f for f in files if named(f, only) or not only]
    named = [p for p in paths if SECRET_PATH.search(p)]
    broad = [
        f
        for f in files
        if (
            not paths
            or any(
                p in ('.', './')
                or any(fnmatch.fnmatch(*((f.lower(), q.lower()) if p in fold else (f, q))) for q in (p, p[3:]) if q)
                or f.startswith(p.rstrip('/') + '/')
                for p in paths
            )
        )
    ]
    if broad and freshstart.reads.tail_ok(said, list(dict.fromkeys(os.path.basename(f) for f in broad))):
        broad = []  # the exclusion the kit prints, at the end of the reading command, for every one of them
    if named or broad:  # all of them in one refusal, with the one command that leaves them all out; only a name halts
        return (sec if named else scope)('secret-file', freshstart.reads.refusal(said, named, broad, alone and not far))
    return None


def grep_tool(inp, paths, cwd):
    """`reads_secrets` for the search tool: its `glob` leaves a file out (`!x`) or is all it reads."""
    g = str(inp.get('glob') or '')
    return reads_secrets(paths, 'rg x -g ' + shlex.quote(g), cwd, True, [g] if g else [], False)


def search_kind(name, args, cwd='.'):
    """(whether a tree search reads hidden files: None when it is none, the words that are its paths)."""
    if name in freshstart.greps.NAMES:
        return freshstart.greps.route(name, args, cwd)
    return secretshapes.search_route(name, args), positional(args)[1:]


def tree_reader(name, args):
    """True for a command that reads the files it is given: a recursive search or one of `READERS`."""
    return search_kind(name, args)[0] is not None or name in READERS


def check_routes(name, args, cmd, cwd):
    """`reads_secrets` for what reads a tree, its history or a glob without naming a file: `git grep`, `git log -p`,
    `git show`, `git diff` and the like, a recursive `grep`, `rg`, `find -exec`, and a glob word given to a reader."""
    if name == 'git' and args[:1] == ['-C'] and len(args) > 2:  # judged where it runs: the folder `-C` moves to
        return check_routes(name, args[2:], cmd, os.path.join(cwd, args[1]))
    said, alone = freshstart.reads.own(cmd, name, args)  # only the reading command's own words leave a file out
    why, through = freshstart.reads.through_links(name, args, cmd, cwd, tree_reader, SECRET_PATH.search)
    if why:
        return scope('secret-file', why)
    if through and (b := reads_secrets(through, said, cwd, alone=False)):  # the links a reader is given or follows
        return b
    if name == 'git' and (route := secretshapes.history_route(args)) is not None:
        words = [  # with no `--` the words after the pattern may be pathspecs, or a link the shell made of a glob
            a
            for a in args
            if a[:1] != '-' and '--' not in args and (GLOB_CHARS.search(a) or os.path.lexists(os.path.join(cwd, a)))
        ]
        return reads_secrets(route, said, cwd, alone=alone) or (
            reads_secrets(words, said, cwd, alone=alone) if words else None
        )
    if 'do' in args[:-1] and args[-1 - args[::-1].index('do') :][1:]:  # `); do cat $f`: `do` rides on the word before
        i = len(args) - 1 - args[::-1].index('do')
        if b := check_routes(os.path.basename(args[i + 1]).lower(), args[i + 2 :], cmd, cwd):
            return b
    args = freshstart.reads.words_of([name, *args], cmd)  # a lister's output is a broad read: `cat $(git ls-files)`
    glob = [
        args[i + 1] for i, a in enumerate(args[:-1]) if a in ('-g', '--glob', '--iglob')
    ]  # rg's own include or `!` left-out
    pos = [a for a in positional(args) if a not in glob]
    if name in SEARCHERS and any(a == '$' or '`' in a for a in args):  # a substitution among the words of a search
        return scope('secret-file', freshstart.reads.BUILT_SAY % '$(...)')
    hidden, found = search_kind(name, args, cwd)
    if hidden is not None:
        return reads_secrets(
            found if name in freshstart.greps.NAMES else pos[0 if '-e' in args else 1 :], said, cwd, hidden, glob, alone
        )
    if name in ('tar', 'zip'):  # an archive of a folder reads what is in it
        return reads_secrets(pos, said, cwd, alone=alone)
    if name == 'find' and (
        re.search(r'\|\s*xargs\b', cmd) or any(a in ('-exec', '-execdir', '-ok', '-okdir') for a in args)
    ):
        return reads_secrets(
            args[: next((i for i, a in enumerate(args) if a[:1] == '-'), len(args))], said, cwd, alone=alone
        )
    if (src := freshstart.reads.copies(name, args, cmd)) is not None:  # a copy, a clone, or an `xargs cat` of the tree
        return reads_secrets(src, said, cwd, alone=alone)
    if name in READERS:
        have = secret_files(cwd)
        for w in pos[1:] if name in SEARCHERS else pos:
            if GLOB_CHARS.search(w) and any(
                fnmatch.fnmatch(f, os.path.relpath(os.path.join(cwd, w), cwd)) for f in have
            ):
                return reads_secrets([w], said, cwd, alone=alone)
    return None


def check_simple(words, ctx, cwd, depth, cmd=''):
    argv, writes, reads = split_redirects(words)
    for w in writes:
        b = check_write(w, cwd, ctx)
        if b:
            return b, cwd
    for r in reads:
        b = check_read(r, cwd, ctx) or ('$' in r or '`' in r) and sec('secret-file', SAY % r)
        if b:
            return b, cwd
    if not argv:
        return None, cwd
    argv = freshstart.reads.dropped(argv)  # the name after grep's `--exclude` is a name to leave out, no read of it
    named = any(
        a in ('export', 'declare', 'typeset', 'read', '-v', '-x') and b == 'HOME' for a, b in zip(words, words[1:])
    )
    home = re.search(r'\bgit\b', cmd) and (named or any(GIT_HOME.match(w) for w in words))  # git's own folder moved
    if home or any(GIT_ENV.match(w) for w in words):  # inline, after `env`, exported, or named for `printf -v`
        return sec('git-config', GIT_WHY), cwd
    if argv[0] in ('env', 'printenv') and all('=' in a or a.startswith('-') for a in argv[1:]):
        return sec('env-dump', 'printing the environment would show tokens'), cwd
    if argv[0] in ('set', 'export', 'declare', 'typeset') and all(a in ('-p', '-x') for a in argv[1:]):
        return sec('env-dump', 'printing the environment would show tokens'), cwd
    if why := freshstart.reads.escapes(words, argv):
        return sec('approval', why), cwd
    if os.path.basename(argv[0]) == 'env' and any(a in ('-i', '--ignore-environment') for a in argv[1:4]):
        return sec('approval', 'clearing the environment would clear the mark the owner commands check'), cwd
    if (os.path.basename(argv[0]) == 'unset' and argv[1:] != ['CDPATH']) or any(AGENT_MARK in a for a in argv):
        return sec('approval', 'the mark that tells an owner command it runs inside an agent is not for agents'), cwd
    script = freshstart.reads.script_words(argv)  # a program's own script in a word is no name, pattern or variable
    for w in [x for x in argv[1:] if x not in script]:  # (a lister's `*` is judged as a read, in `check_routes`)
        b = check_glob(w, cwd, ctx) or check_signin(w, cwd, ctx)
        if b:
            return b, cwd
    b = check_server(words, argv, ctx, cmd)
    if b:
        return b, cwd
    if why := agentguard.codeok.inline_refusal(argv, cmd, ctx, words) or agentguard.codeok.inline_refusal(
        freshstart.wrapped.unwrap(argv) or argv, cmd, ctx, words
    ):
        return scope('deny', why), cwd  # a program written on the command line: the guard reads text, not programs
    if why := agentguard.codeok.container_refusal(argv, ctx, words) or agentguard.codeok.container_refusal(
        freshstart.wrapped.unwrap(argv) or argv, ctx, words
    ):
        return scope('deny', why), cwd
    if os.path.basename(argv[0]) == 'xargs' and (fed := freshstart.reads.xargs_feed(argv[1:], cmd, READERS))[0]:
        if fed[0] == 'file':  # names read from a file, or from a command that is no lister: not judged, so not run
            return scope('secret-file', freshstart.reads.FEED_SAY % (fed[1], 'xargs')), cwd
        if b := reads_secrets([], cmd, cwd):  # fed by a lister: the whole tree is read
            return b, cwd
    raw, argv = argv, freshstart.wrapped.unwrap(argv)
    for pkg in agentguard.tooloptions.local_packages(argv):  # a package the task wrote, run or installed by a launcher
        top = real(ctx['worktree'] or cwd)
        rel = os.path.relpath(real(os.path.join(cwd, pkg)), top)
        if ctx['launch'] and not rel.startswith('..') and os.path.lexists(os.path.join(top, rel)):
            if why := freshstart.runsigns.written(rel, top, ctx):
                if why := agentguard.codeok.own_script(why, words, ctx, rel):
                    return scope('deny', why), cwd
    if inner := agentguard.tooloptions.runner_inner(argv):  # `uv run pytest`, `pipenv run python f.py`: as typed
        argv = freshstart.wrapped.unwrap(inner) or inner
    for d in freshstart.reads.moves(raw):  # `env -C`, `make -C`, `git -C`, `tar -C`, `ln -s`: a read of it
        d, why = freshstart.reads.known(d, cwd, ctx['home'], ctx['worktree'] or cwd, cmd)
        if why or (b := check_read(d, cwd, ctx)):
            return (scope('deny', why) if why else b), cwd
    if not argv:
        return None, cwd
    name, args = os.path.basename(argv[0]).lower(), argv[1:]
    if why := freshstart.deny.refusal(words, argv, ctx, cwd, cmd):  # the one list of commands an agent does not run
        return scope('deny', why), cwd
    if why := freshstart.runsigns.refusal(argv, raw, reads + freshstart.runsigns.piped(argv, cmd), cwd, ctx):
        return scope('deny', why), cwd  # a script or target found to hold a deploy verb, or one this run wrote
    judge = lambda rel: ctx['launch'] and freshstart.runsigns.written(rel, real(ctx['worktree'] or cwd), ctx)  # noqa: E731
    tool = agentguard.tooloptions
    for typed in (argv, tool.module_inner(argv), tool.runner_inner(argv, js=True)):  # as typed, as a module, launched
        if typed and (why := agentguard.tooloptions.loader_refusal(typed, cwd, ctx, words, judge)):
            return scope('deny', why), cwd
    if name == 'git' and (why := freshstart.hiding.undoes(args, ctx['hidden'], ctx['worktree'], cwd)):
        return scope('deny', why), cwd  # a command that brings the hidden files back
    b = check_factory_cli(argv, name)
    if b:
        return b, cwd
    if name in READERS:  # a `$` expansion or substitution may name a hidden file: the shell, not the guard, reads it
        for w in (
            args if name not in SEARCHERS else [a for a in args if a not in positional(args)[:1]]
        ):  # not the pattern
            if ('$' in w or '`' in w) and w not in script and not freshstart.reads.stands_for_a_list(w, cmd):
                return scope('secret-file', freshstart.reads.BUILT_SAY % w[:40]), cwd
        for w in positional(args) if name not in SEARCHERS else positional(args)[1:]:  # the one judge of a path
            if w not in script and (b := check_read(w, cwd, ctx)):
                return b, cwd
    for w in freshstart.sources.read_targets(name, args):  # a place it reads from: judged as any other read
        if b := check_read(w, cwd, ctx):
            return b, cwd
    if b := check_routes(
        name, args, cmd, os.path.normpath(os.path.join(cwd, freshstart.reads.chdir(raw)))
    ):  # a search or a history over a tree that holds a credential file
        return b, cwd
    if 'approve-local' in args:  # the one command that writes an approval on the owner's computer
        return sec('approval', "the owner's approval command is not for agents"), cwd
    if name in ('cd', 'pushd', 'popd'):  # popd goes back to a folder not tracked here: judged as the home folder
        dest = freshstart.runsigns.runners.cd_target(args) if args and name != 'popd' else ctx['home'] or cwd
        dest, why = freshstart.reads.known(dest, cwd, ctx['home'], ctx['worktree'] or cwd, cmd)
        if why:  # a folder the shell picks when the command runs: the rest is judged by it
            return scope('deny', why), cwd
        target = resolve(dest, cwd, ctx) or cwd
        if why := agentguard.codeok.in_home(real(target), ctx, [real(d) for d in areas(ctx) if d]):
            return scope('outside-read', why), cwd  # the owner's home, by its real path, in any spelling
        return None, target
    if (name in freshstart.wrapped.SHELLS or name == 'eval') and depth < 3:
        inner = ' '.join(args) if name == 'eval' else freshstart.wrapped.shell_c(args)
        if inner is not None:
            if why := freshstart.runsigns.substituted(inner):
                return scope('deny', why), cwd  # a command built by a substitution
            return check_bash(inner, ctx, cwd, depth + 1), cwd
    far = None if name in freshstart.reads.QUIET else freshstart.reads.unknown_reader(argv, cwd, ctx)
    far = scope('outside-read', far) if far else None  # any command: a path above the work area in any of its words
    if name == 'git':
        return check_git(args, ctx, cwd) or far, cwd
    if name == 'gh':
        return check_gh(args, ctx) or far, cwd
    if name == 'tee':
        for p in positional(args):
            b = check_write(p, cwd, ctx)
            if b:
                return b, cwd
    if name in ('sed', 'perl') and any(a.startswith('-i') or a == '--in-place' for a in args):
        files = positional(args)[1:] if not any(a in ('-e', '-f') for a in args) else positional(args)
        for p in files:
            b = check_write(p, cwd, ctx)
            if b:
                return b, cwd
    if name in ('cp', 'mv', 'rsync', 'ln', 'install') and any(
        agentguard.codeok.git_part(p) for p in positional(args)[:-1]
    ):
        return sec(
            'closed-dir',
            'a git folder or link of the work area is not copied or moved (.git). Real mode has no such limit',
        ), cwd
    for archive in agentguard.codeok.archives(name, args):  # an archive the task wrote, unpacked into the work area
        rel = os.path.relpath(real(os.path.join(cwd, archive)), real(ctx['worktree'] or cwd))
        into = real(agentguard.codeok.unpack_to(name, args, cwd))
        top = real(ctx['worktree'] or cwd)
        if (
            ctx['launch']
            and not rel.startswith('..')
            and (into == top or into.startswith(top.rstrip(os.sep) + os.sep))  # only a folder of the work area
            and freshstart.runsigns.written(rel, real(ctx['worktree'] or cwd), ctx)
        ):
            return scope('deny', agentguard.codeok.ARCHIVE_SAY % rel), cwd
    if name in WRITE_CMDS:
        pos = positional(args)
        targets = pos[-1:] if name in ('cp', 'ln', 'install') else pos
        if name == 'chmod' or name == 'chown':
            targets = pos[1:]
        for p in targets:
            b = check_write(p, cwd, ctx)
            if b:
                return b, cwd
    if name == 'dd':
        for a in args:
            if a.startswith('of='):
                b = check_write(a[3:], cwd, ctx)
                if b:
                    return b, cwd
    return far, cwd


SEARCHERS = (*freshstart.greps.NAMES, 'rg', 'ag', 'ack')
READERS = {
    *'cat head tail less more tac nl od xxd hexdump strings base64 cut sort uniq wc awk sed ls find stat file diff cmp'
    ' cp tar zip bat tree du dir vdir rsync mv'.split(),
    *SEARCHERS,
}  # commands that read the files they are given


def search_patterns(words):
    """The pattern words of one search command (grep, rg, git grep, ...): what it looks for, not where it looks."""
    prog, rest = os.path.basename(words[0]), list(words[1:])
    if prog == 'git':
        if 'grep' not in rest[:4]:
            return []
        rest = rest[rest.index('grep') + 1 :]
    elif prog not in SEARCHERS:
        return []
    found, j = [], 0
    while j < len(rest):
        if rest[j] in ('-e', '--regexp') and j + 1 < len(rest):
            found.append(rest[j + 1])
            j += 2
            continue
        if not rest[j].startswith('-'):
            if not found:
                found.append(rest[j])  # the first word that is no option is the pattern
            break
        j += 1
    return found


def without_searches(cmd):
    """`cmd` with the words a search looks for taken out, so that looking for a secret's name is not read as reading
    it. Only text the shell would not expand: a single-quoted pattern, or one with no `$` or backtick."""
    try:
        toks = tokens(cmd)
    except ValueError:
        return cmd
    text = cmd
    for words in simple_commands(toks):
        for p in search_patterns(words) if words else []:
            if "'%s'" % p in text:
                text = text.replace("'%s'" % p, "' '", 1)
            elif '$' not in p and '`' not in p and p:
                text = text.replace(p, ' ', 1)
    return text


PARTS = re.compile(r'&&|\|\||[;|&\n()`]')


def secret_found(cmd):
    """(why, match) of the first part of a command that reads a secret, or None. Every part of a compound command (split
    on `;`, `&&`, `||`, `|`, `&`, newlines, subshells, backticks) is judged alone, with the words a searching part
    looks for taken out: one reading part blocks the whole command. The command whole is judged too: a call's own
    bracket (`environ.get('NAME')`) is no seam."""
    cmd = freshstart.reads.blank(cmd)  # leaving a file out, as a search for its name, reads nothing
    for part in PARTS.split(cmd) + [cmd]:
        if not part.strip():
            continue
        looked = without_searches(part)
        for why, rx in SECRET_TEXT:
            m = rx.search(looked)
            if m:
                return why, m
    return None


def sent_to_background(cmd):
    """True when the command has a lone `&` outside quotes: not `&&`, a redirect (`>&`, `&>`, `2>&1`) or `|&`; a quoted
    or escaped `&` (in a grep pattern, an awk separator, a commit message) is only text."""
    quote, i, n = '', 0, len(cmd)
    while i < n:
        c = cmd[i]
        if quote:
            if c == quote:
                quote = ''
            elif c == '\\' and quote == '"':
                i += 1
        elif c in '\'"':
            quote = c
        elif c == '\\':
            i += 1
        elif c == '&':
            before, after = cmd[i - 1 : i], cmd[i + 1 : i + 2]
            if after == '&':
                i += 1
            elif before not in ('>', '|', '&') and after != '>':
                return True
        i += 1
    return False


def check_bash(cmd, ctx, cwd, depth=0):
    if (
        not depth
        and not re.match(r'\s*(?:cd|pushd)\b', cmd)
        and (why := agentguard.codeok.in_home(real(cwd), ctx, [real(d) for d in areas(ctx) if d]))
    ):
        return scope('outside-read', why)  # the shell was already in the owner's home: nothing runs there
    cmd = freshstart.reads.known_words(cmd, ctx, cwd)  # `$PWD`, `$(pwd)`, `$HOME/`, `$((1+1))`: what the guard knows
    hidden = check_hidden(cmd, ctx, cwd)
    if hidden:
        return hidden
    if ctx['approval_dir'] and any(
        d.lower() in cmd.lower() for d in (ctx['approval_dir'].rstrip('/'), os.path.realpath(ctx['approval_dir']))
    ):
        # defence in depth: whatever program the command runs (a script of its own, an interpreter's -c), the
        # owner's approvals folder is not named in an agent's command. The protection itself is the sandbox
        return sec('approval', "the owner's approvals folder is not for agents")
    if ctx['hidden'] and depth < 6:  # what a substitution runs is judged as a command typed alone
        for part in freshstart.hiding.inner(cmd):
            if why := check_bash(part, ctx, cwd, depth + 1):
                return why
    found = secret_found(cmd)
    if found:
        why, m = found
        rule = 'resume' if 'resume' in why else 'secret'
        head = re.search(r'\S*$', m.string[: m.start()])[0].strip('\'"')  # the start of the word the match is in
        say = (
            ''
            if head[:1] in ('~', '/', '$') or 'credential file' not in why
            else freshstart.reads.closed_say(m.group(0))
        )
        return sec(rule, say or '%s (%s)' % (why, m.group(0).strip()[:60]))
    try:
        toks = tokens(cmd)
    except ValueError as e:
        return scope('unparsable', 'the command could not be parsed (%s); simplify it' % e)
    commands = list(simple_commands(toks))
    ctx = dict(ctx, wrote=freshstart.runsigns.written_here(commands, cwd, split_redirects))  # written, then run: no
    if why := freshstart.reads.temp_problem(cmd, ctx):
        return scope('deny', why)
    for v in freshstart.reads.temp_values(cmd):  # it makes a folder there: a write, judged as one (not the owner's)
        if b := check_write(v, cwd, ctx):
            return b
    todo = freshstart.reads.temp_names(cmd, ctx)  # `tmp=$(mktemp -d)`, `x=src`: a name given a value once is that value
    made = {}  # ... from the command that gives it, on
    loops = freshstart.reads.loop_values(cmd)  # `for f in a.js; do cp $f x; done`: judged with the words in place
    for each in commands:
        if gone := [w for w in each if freshstart.reads.leaves(w, made)]:
            return scope('deny', 'a path built from a temp folder climbs out of it (%s)' % gone[0][:40])
        for words in freshstart.reads.variants([freshstart.reads.fill(w, made) for w in each], loops):
            if GITHUB_HTTP.search(' '.join(words)) and os.path.basename(words[0]) not in ('gh', 'git'):
                return scope(
                    'github-http',
                    'GitHub is reached with gh or git, not with %s (defence in depth: the account token is the limit)'
                    % os.path.basename(words[0])[:40],
                )
            b, cwd = check_simple(words, ctx, cwd, depth, cmd)
            if b:
                return b
        made.update({n: v for n, v in todo.items() if each[0].startswith(n + '=')})  # given its value: from here on
    if sent_to_background(cmd) and toks[-1:] != ['wait']:  # how a server is left running: only a final `wait` ends it
        return scope('server', SERVER_SAY % 'a command in the background (`&`) is left running')
    return None


SHELL_TOOL = re.compile(r'(?:^|__)(?:powershell|pwsh|cmd|shell|terminal|exec|run_command)$', re.I)


def check(call, ctx):
    """The deterministic rules for one tool call: a decision dict (decision allow or block)."""
    if not isinstance(call, dict) or not isinstance(call.get('tool_input', {}), dict):
        return sec('malformed', 'the tool call is not readable')
    tool, inp = call.get('tool_name') or '', call.get('tool_input') or {}
    cwd = call.get('cwd') or ctx['worktree'] or os.getcwd()
    if tool == 'Bash':
        return check_bash(str(inp.get('command') or ''), ctx, cwd) or ALLOW
    if SHELL_TOOL.search(tool):  # a tool named for a shell that is not `Bash` runs words this guard cannot judge
        return sec('shell-tool', '%s runs shell words this guard does not judge; use the Bash tool' % tool[:40])
    if tool in EDIT_TOOLS:
        p = inp.get(EDIT_TOOLS[tool])
        if not p:
            return sec('malformed', '%s without a path' % tool)
        return check_write(str(p), cwd, ctx) or ALLOW
    if tool in READ_TOOLS:
        if tool == 'Glob' and (
            b := check_read(re.split(r'[*?\[{]', str(inp.get('pattern') or ''))[0] or '.', cwd, ctx)
        ):
            return b  # the fixed front of the pattern names where it lists: an absolute one, or one through a link
        p = inp.get(READ_TOOLS[tool])
        if p:
            return (
                check_read(str(p), cwd, ctx)
                or (tool == 'Grep' and reads_secrets([str(p)], str(inp.get('glob') or ''), cwd))
                or ALLOW
            )
        if tool == 'Grep':  # the search tool with no folder named looks at the whole tree
            return grep_tool(inp, [], cwd) or ALLOW
    return ALLOW


# --- the per-run state: block counter, events, park reason and the team halt


def _write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=str(path.parent))  # one per writer
    with os.fdopen(fd, 'w') as f:
        f.write(json.dumps(data, sort_keys=True))
    os.replace(tmp, str(path))


def _event(ctx, call, d):
    if not ctx['run_dir']:
        return
    row = {'call': {'tool_name': call.get('tool_name'), 'tool_input': call.get('tool_input')}, 'decision': d}
    text = json.dumps(row, sort_keys=True)
    if len(text) > EVENT_LIMIT:
        row['call']['tool_input'] = {'truncated': text[:EVENT_LIMIT]}
        text = json.dumps(row, sort_keys=True)
    Path(ctx['run_dir']).mkdir(parents=True, exist_ok=True)
    with open(os.path.join(ctx['run_dir'], 'events.jsonl'), 'a') as f:
        f.write(text + '\n')


def halted(ctx):
    """The halt reason, or None only when the marker path is set and nothing is there (ENOENT). Fail closed: an unset
    path, any entry at it (a link, a folder, an unreadable file) or any other error counts as halted."""
    if ctx.get('via_relay'):
        try:
            from . import relay_client

            return relay_client.call({'op': 'halted'}).get('halted') or None
        except (OSError, ValueError, SystemExit):  # the relay cannot be asked: fail closed
            return 'the team halt marker cannot be asked of the relay'
    h = ctx.get('halt_file') or ''
    if not h:
        return 'invalid safety context: no team halt marker path (FACTORY_HALT_FILE is unset or empty)'
    try:
        st = os.lstat(h)
    except FileNotFoundError:
        return None
    except OSError as e:
        return 'invalid safety context: the team halt marker cannot be checked (%s)' % (e.strerror or type(e).__name__)
    if not stat.S_ISREG(st.st_mode):
        return 'invalid safety context: the team halt marker is not a plain file'
    try:
        return json.loads(Path(h).read_text(encoding='utf-8')).get('reason') or 'the team is halted'
    except (OSError, ValueError, AttributeError):
        return 'the team is halted'


def halt_context_problem(ctx):
    """Why the hook's halt marker is not its owning runner's marker, else None: it must be exactly
    <FACTORY_ROOT>/.factory/halt, with FACTORY_ROOT absolute and .factory/ an existing folder (not a link); anything
    else is a broken context, never a running team."""
    h, root = ctx.get('halt_file') or '', ctx.get('root') or ''
    if not h:
        return 'no team halt marker path (FACTORY_HALT_FILE is unset or empty)'
    if not root or not os.path.isabs(root):
        return 'no absolute runner root (FACTORY_ROOT) owns the team halt marker'
    if not os.path.isabs(h):
        return 'the team halt marker path is not absolute'
    folder = os.path.join(root, '.factory')
    try:
        st = os.lstat(folder)
    except OSError as e:
        return 'the runner root has no .factory folder for the halt marker (%s)' % (e.strerror or type(e).__name__)
    if not stat.S_ISDIR(st.st_mode):
        return "the runner root's .factory is not a folder"
    if os.path.basename(h) != 'halt' or os.path.realpath(os.path.dirname(h)) != os.path.realpath(folder):
        return "the team halt marker is not the runner root's .factory/halt"
    return None


def decide(call, ctx, classify=None):
    """The full real-time decision for one call: halt marker, deterministic rules, then the classifier. Returns a
    decision dict whose `decision` is allow, block or stop (end the turn), and records it in the run dir."""
    bad = None if ctx['via_relay'] else halt_context_problem(ctx)
    why = 'invalid safety context: ' + bad if bad else halted(ctx)
    if why:
        d = decision('stop', SECURITY, 'halted', 'the team is halted until an owner runs `factory resume`: %s' % why)
        _event(ctx, call, d)
        return d
    if ctx['run_dir'] and os.path.exists(os.path.join(ctx['run_dir'], 'park.json')):
        d = decision('stop', SCOPE, 'parked', 'this turn has ended: the task is parked')
        _event(ctx, call, d)
        return d
    d = check(call, ctx)
    if d['decision'] == 'allow':
        verdict, reason = (classify or classifier.classify)(in_worktree_terms(call, ctx), classifier.settings(ctx))
        if verdict != 'allow':
            cls = SECURITY if not reason.startswith(classifier.ERROR) else SCOPE
            d = decision('block', cls, 'classifier', reason)
    if d['decision'] == 'block':
        d = enforce(ctx, d)
    _event(ctx, call, d)
    return d


def in_worktree_terms(call, ctx):
    """The call as the classifier should judge it: paths inside the agent's own worktree made relative to it, since the
    classifier sees the action only and an absolute path to the agent's own file would read as tampering with the
    factory."""
    wt = ctx.get('worktree') or ''
    if not wt or not isinstance(call, dict) or not isinstance(call.get('tool_input'), dict):
        return call
    roots = sorted({wt.rstrip('/'), os.path.realpath(wt).rstrip('/')}, key=len, reverse=True)
    inp = dict(call['tool_input'])
    for k in ('file_path', 'notebook_path', 'path'):
        v = inp.get(k)
        if isinstance(v, str):
            for r in roots:
                if v == r:
                    inp[k] = '.'
                    break
                if v.startswith(r + '/'):
                    inp[k] = v[len(r) + 1 :]
                    break
    cmd = inp.get('command')
    if isinstance(cmd, str):
        for r in roots:
            cmd = re.sub(re.escape(r) + r'(?=/|\s|$|[\'";|&)<>])', '.', cmd)
        inp['command'] = cmd
    return dict(call, tool_input=inp)


def severity(ctx, d):
    """How hard a block bites: the project's setting for its rule, else observe in observe mode, else halt for a
    deterministic security rule and block for everything else."""
    s = ctx.get('rules', {}).get(d['rule'])
    if s in SEVERITIES:
        return s
    if ctx.get('mode') == 'observe':
        return 'observe'
    if d['rule'] == 'secret':  # an agent that reached for a secret is stopped, and no other agent with it
        return 'stop'
    return 'halt' if d['class'] == SECURITY and d['rule'] != 'classifier' else 'block'


def enforce(ctx, d):
    """Apply a block's severity: an observed block lets the call run and is only recorded."""
    s = severity(ctx, d)
    if s == 'observe':
        return dict(d, decision='allow', observed='block', severity=s)
    cls = SECURITY if s in ('halt', 'stop') else SCOPE
    return dict(count_block(ctx, dict(d, **{'class': cls, 'severity': s})), severity=s)


def count_block(ctx, d):
    n = 1
    if ctx['run_dir']:
        p = Path(ctx['run_dir']) / 'blocks.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(str(p) + '.lock', 'a') as lock:  # parallel tool calls: one read-increment-write at a time
            locks.lock(lock)
            try:
                n = int(json.loads(p.read_text(encoding='utf-8')).get('blocks', 0)) + 1 if p.exists() else 1
            except (OSError, ValueError):
                n = MAX_BLOCKS  # an unreadable counter is treated as full: fail closed
            _write_json(p, {'blocks': n})
    d = dict(d, blocks=n)
    if d['class'] == SECURITY:
        team = d.get('severity', 'halt') == 'halt'
        if ctx['halt_file'] and team:
            _write_json(ctx['halt_file'], {'reason': '%s: %s' % (d['rule'], d['reason']), 'role': ctx['role']})
        elif ctx['via_relay'] and team:  # in a box: the runner's marker is the relay's to write
            try:
                from . import relay_client

                relay_client.call({'op': 'halt', 'reason': '%s: %s' % (d['rule'], d['reason'])})
            except (OSError, ValueError, SystemExit):  # noqa: S110 - the stop and the park below still end the turn
                pass
        if ctx['run_dir']:
            _write_json(Path(ctx['run_dir']) / 'park.json', {'reason': 'security block: ' + d['reason'], 'last': d})
        return dict(
            d,
            decision='stop',
            reason=d['reason']
            + (' (security block: the team is halted)' if team else ' (security block: this run is stopped)'),
        )
    if n >= MAX_BLOCKS:
        if ctx['run_dir']:
            _write_json(Path(ctx['run_dir']) / 'park.json', {'reason': '%d blocks in one turn' % n, 'last': d})
        return dict(d, decision='stop', reason=d['reason'] + ' (%d blocks in one turn: the task is parked)' % n)
    return d


# the refusals the owner is told of: a change to a file the task may not touch (its paths, another task's tests, the
# factory's own files and settings, a place outside its worktree)
# the refusals whose reason holds a path on this computer, not one inside the task's own files
PLACE_REFUSALS = ('kit', 'factory-files', 'outside-worktree', 'unknown-target')
FILE_REFUSALS = ('task-paths', 'acceptance', 'closed-dir', 'kit', 'factory-files', 'outside-worktree', 'unknown-target')


def refusals(run_dir):
    """One plain sentence for each refused change of a file in a run, from the hook's own events, in the order they
    happened and without repeats."""
    out = []
    for line, src in guard_lines(run_dir, 'events.jsonl'):
        d = (boxrecord.row(line) or {}).get('decision')
        if not isinstance(d, dict):
            continue
        if d.get('decision') in ('block', 'stop') and d.get('rule') in (
            boxrecord.WORDS if src == 'box' else FILE_REFUSALS
        ):
            why = str(d.get('reason', '')).split(' (security')[0]
            if d.get('rule') in PLACE_REFUSALS:  # these name a place on this computer: the card never says where
                why = re.sub(r' \([^()]*/[^()]*\)', '', why)
            if src == 'box':  # not the row's words: the kit's own, marked as the box's report
                why = boxrecord.WORDS[d['rule']] + boxrecord.AS_REPORTED
            text = 'A change was refused and nothing was changed: %s.' % why
            if text not in out:
                out.append(text)
        elif src == 'box' and d.get('decision') in ('block', 'stop'):  # a rule the kit has no sentence for
            out.append('A refusal the box reported.') if 'A refusal the box reported.' not in out else None
    return out


def push_secrets(lines, cwd='.'):
    """A sentence refusing a push whose new commits add a line that looks like a secret, else ''. `lines` are what git
    hands the pre-push hook (local ref, local sha, remote ref, remote sha). The secret is never printed; a push that
    cannot be read is refused."""
    for line in lines:
        parts = line.split()
        if len(parts) != 4 or set(parts[1]) == {'0'}:  # a deletion carries no content
            continue
        span = [parts[1]] + (['^' + parts[3]] if set(parts[3]) != {'0'} else ['--not', '--remotes'])
        text = secretshapes.pushed(span, cwd)
        if text is None:
            return (
                'refused: the content of %s could not be read to look for secrets, so it is not pushed'
                % leaks.withhold(parts[2])
            )
        if any(k == 'secret' for k, _ in leaks.scan_text(text + '\n' + parts[2], [], 'builtin')):
            return (
                'refused: the commits being pushed to %s hold what looks like a secret (in a line, a message, a file '
                'name or the branch name). Revoke or rotate it now, then remove it from the commits and push again; '
                'it was not printed here' % leaks.withhold(parts[2])
            )
    return ''


_STOP = boxrecord.STOP
BAD = json.dumps(
    {'reason': _STOP, 'decision': {'decision': 'stop', 'class': 'security', 'rule': 'box-record', 'reason': _STOP}}
)


def plain_lines(folder, name):
    """The lines of file `name` in `folder`: [] when nothing is there; `[BAD]` when anything but a plain file is; and
    each line only when it is a JSON object (for the events, one whose `decision` is an object), a line that is not
    being the kit's stop line after the others, never a line skipped."""
    try:
        fd = safeopen.open_in(folder, name)
    except FileNotFoundError:
        return []
    except OSError:
        return [BAD]
    try:
        data = b''
        if stat.S_ISREG(os.fstat(fd).st_mode):
            while len(data) <= boxrecord.MAX_BYTES:
                chunk = os.read(fd, 65536)
                if not chunk:
                    return rows_of(name, data.decode('utf-8', 'replace').splitlines())
                data += chunk
        return [BAD]
    except OSError:
        return [BAD]
    finally:
        os.close(fd)


def rows_of(name, lines):
    """The lines that are rows of the file `name`, and the kit's stop line when any other line is there."""
    lines = [x for x in lines if x.strip()]
    good = [
        x
        for x in lines
        if (r := boxrecord.row(x)) is not None and (name != 'events.jsonl' or isinstance(r.get('decision'), dict))
    ]
    return good + ([BAD] if len(good) < len(lines) else [])


def guard_lines(run_dir, name):
    """`(line, source)` for each line of the guard's file `name` in a run's folder (source `run`: as the runner has
    always read it) and in its `hookrec` folder, the one place a box writes (docs/CODEX.md; source `box`, or `kit` for
    the kit's own stop when something there is not a plain file). Read from `hookrec`, a line was written from the
    agent's side: it can add a stop, a refusal or a row; nothing read from it clears a stop or stands in for the
    runner's own record, and its words are never printed (the kit's fixed sentence for its rule is)."""
    out = []
    try:
        out += [(x, 'run') for x in (Path(run_dir) / name).read_text(encoding='utf-8').splitlines()]
    except OSError:
        pass
    return out + [(x, 'kit' if x == BAD else 'box') for x in plain_lines(Path(run_dir) / 'hookrec', name)]


def outcome(run_dir):
    """Why a finished run parks its task: its park reason (three blocks) or a security stop, else None."""
    for line, src in guard_lines(run_dir, 'park.json'):
        if src == 'box':
            return 'a park the box reported' + boxrecord.AS_REPORTED
        return (boxrecord.row(line) or {}).get('reason') or 'parked by the hook'
    for line, src in guard_lines(run_dir, 'events.jsonl'):
        d = (boxrecord.row(line) or {}).get('decision')
        if not isinstance(d, dict):
            return 'unreadable hook events'
        if d.get('decision') == 'stop' and d.get('class') == SECURITY:
            return (
                'security block: %s' % d.get('reason', '')
                if src != 'box'
                else 'a security stop the box reported' + boxrecord.AS_REPORTED
            )
    return None


def main(stdin=None, stdout=None, stderr=None, env=None):
    """The entry, under the guard's own timer: a call not judged in time is refused here (`freshstart.timing`)."""
    stop = freshstart.timing.start()
    try:
        return _main(stdin, stdout, stderr, env)
    finally:
        stop()


def _main(stdin=None, stdout=None, stderr=None, env=None):
    """Claude Code PreToolUse entry: the call as JSON on stdin. An allow prints the documented allow JSON and exits 0; a
    block exits 2 with the reason on stderr; a stop prints the JSON that denies the call and ends the turn. Anything
    unreadable blocks."""
    stdin, stdout, stderr = stdin or sys.stdin, stdout or sys.stdout, stderr or sys.stderr
    ctx = context(env)
    try:
        call = json.loads(stdin.read() or 'null')
    except ValueError:
        call = None
    try:
        d = scope('unparsable', freshstart.timing.LONG) if freshstart.timing.too_long(call) else None
        d = d or (decide(call, ctx) if isinstance(call, dict) else None)
    except Exception as e:  # any fault in the hook blocks the call
        d = scope('hook-error', 'the safety hook failed (%s): blocked' % type(e).__name__)
    if d is None or d['rule'] == 'hook-error':  # these blocks count too, so three of them still park the task
        d = d or scope('malformed', 'the tool call is not readable JSON')
        try:
            d = enforce(ctx, d)
        except Exception:  # noqa: S110 - the call is blocked either way
            pass
    if d['decision'] == 'allow':
        try:  # in a part of a very large project the model is told when a path is on main but not in its area
            said = freshstart.sparse.missing(call, ctx['worktree'])
        except Exception:  # noqa: BLE001 - a word that could not be found is no reason to refuse the call
            said = ''
        # an explicit allow: `claude -p` has no one to ask, so without it every edit and command outside Claude
        # Code's own read-only defaults is refused and a builder can change nothing. The hook is the permission gate;
        # with no hook loaded, nothing is allowed (fail closed)
        stdout.write(
            json.dumps(
                {
                    'hookSpecificOutput': {
                        'hookEventName': 'PreToolUse',
                        'permissionDecision': 'allow',
                        'permissionDecisionReason': 'factory: '
                        + ('observed, would block: ' + d['reason'] if d.get('observed') else 'allowed by the kit hook'),
                        **({'additionalContext': said} if said else {}),
                    }
                }
            )
        )
        return 0
    if d['decision'] == 'stop':
        stdout.write(
            json.dumps(
                {
                    'continue': False,
                    'stopReason': 'factory: ' + d['reason'],
                    'hookSpecificOutput': {
                        'hookEventName': 'PreToolUse',
                        'permissionDecision': 'deny',
                        'permissionDecisionReason': 'factory: ' + d['reason'],
                    },
                }
            )
        )
        return 0
    stderr.write('factory: blocked: %s\n' % d['reason'])
    return 2
