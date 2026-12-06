"""When the tool settings that stop set-up are the project's own: files git tracks in the project being set up. The
stop on a folder that loads hooks and rules (`precheck.blocked_lines`) protects a chat-driven set-up from settings that
could act for the owner; the project's own tracked ones are its old way of working, which set-up hides from the kit's
agents, so the owner is told what that means and asked one plain question.

Three allow-lists decide what one yes covers; whatever is on none of them is the strict typed stop, with one
sentence that names it and says why. A hook is covered only when it is a plain test, lint or format command of a known
tool with options from a closed short list (`TOOLS`) and no other word: no path, no `..`, no other option, no
substitution, no variable, no redirect, no `;`, `&&` or pipe, ASCII only. An environment entry is covered only when its
name is a harmless one (`HARMLESS`) with a plain value. An allow rule is covered (and only counted) only when it is a
narrow one (`narrow`): an allow-listed check, a read-only git verb, `git add`, `git commit`, `ls`, or a read of a path
inside the project. Anything else a chat in the folder would run or send somewhere (any other hook, a helper or
status-line command, a plugin, a server, a wide permission, a folder opened to the tool, the other tool's permissive
modes) is the strict stop. Settings that are not tracked files of the project, or that have changes
not committed, keep the strict stop too. It words, and lands nothing."""

import json
import re
from pathlib import Path

from chatstart import precheck

from sfk.common import run

from . import leaving

ASK = (
    'The tool settings in this folder belong to your project: %d saved allow rule(s) and %d instruction file(s) in %s, '
    'which your project tracks as committed. A hook runs with your own account whenever the tool is used in this '
    'folder. Your yes covers these %d hook(s), each a plain test, lint or format command, and shown whole (a package '
    "manager's `test` or `run NAME` runs whatever script your project keeps under that name):\n%s\n"
    "The file's other settings (which model, how things look) change nothing that runs or is sent, and I do not show "
    "them. Set-up does not change anything here; it hides these files from the factory's own agents. A chat opened in "
    'this folder runs under those hooks and rules. Set up here anyway (yes/no)? '
)
STOP = 'I cannot cover this with one yes, so the typed words stay: %s.'
MOST, WHOLE = 10, 300  # more hooks than this, or a line longer than this, are not covered by one yes
TOOLS = (  # (the head of a command, its plain options, its options that take one plain name): and no other word
    (r'(?:npm|pnpm|yarn|bun) (?:test|run (?:test|lint|format))', ('--silent', '--if-present'), ()),
    (r'(?:python3? -m )?pytest', ('-q', '-x', '-v', '-vv', '--cov', '--no-cov', '--lf'), ('-k', '-m', '--tb')),
    (r'ruff (?:check|format)', ('--fix', '--check', '--no-cache', '-q'), ()),
    (r'eslint', ('--fix', '--quiet', '--no-cache'), ()),
    (r'prettier', ('--write', '--check'), ()),
    (r'tsc', ('--noEmit', '--pretty'), ()),
    (r'black', ('--check', '-q'), ()),
    (r'mypy', ('--strict',), ()),
    (r'flake8', ('-q',), ()),
    (r'go (?:test|vet|fmt)', ('-v', '-short', '-race'), ()),
    (r'cargo (?:test|fmt|clippy|check)', ('--quiet', '-q', '--locked', '--check'), ()),
)
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')  # a plain name: no dot, no slash
HARMLESS = re.compile(  # environment names that change nothing a program runs or reaches
    r'CI|FORCE_COLOR|NO_COLOR|COLORTERM|CLICOLOR|TERM|LANG|LC_\w+|TZ|DEBUG|NODE_ENV|PYTHONUNBUFFERED'
    r'|PYTHONDONTWRITEBYTECODE|NODE_NO_WARNINGS'
)
VALUE = re.compile(r'[A-Za-z0-9._:,*-]{0,64}')  # a plain value of one of them
READ_ONLY = re.compile(r'git (?:status|diff|log|show|branch|add|commit)|ls')
WHEN = {
    'SessionStart': 'at the start of every chat',
    'UserPromptSubmit': 'every time you send a message',
    'PreToolUse': 'before every use of a tool',
    'PostToolUse': 'after every use of a tool',
    'Stop': 'when the chat ends a turn',
    'SubagentStop': 'when a helper ends',
    'Notification': 'when the tool notifies you',
    'PreCompact': 'before the chat is shortened',
    'SessionEnd': 'at the end of every chat',
}
MODES = (  # the other tool's permissive modes: no yes covers them
    (r'(?m)^[ \t]*sandbox_mode[ \t]*=[ \t]*["\']danger-full-access["\']', 'sandbox_mode: full access'),
    (r'(?m)^[ \t]*approval_policy[ \t]*=[ \t]*["\']never["\']', 'approval_policy: never'),
    (r'(?m)^[ \t]*inherit[ \t]*=[ \t]*["\']all["\']', 'shell_environment_policy: inherit all'),
    (r'(?m)^[ \t]*\[hooks[\].]', 'a [hooks] table'),
)
OTHER = (
    '.mcp.json',
    '.codex/hooks.json',
    '.codex/config.toml',
)  # the files the look does not count, or not by what runs
HELPERS = ('apiKeyHelper', 'awsAuthRefresh', 'awsCredentialExport', 'otelHeadersHelper')
SWITCHES = (
    'enableAllProjectMcpServers',
    'enabledPlugins',
    'extraKnownMarketplaces',
    'enabledMcpjsonServers',
    'mcpServers',
)
FILE = re.compile(r'[\w.-]*/[\w./-]*|[\w.-]+\.(?:sh|py|js|ts|rb|pl|bash|zsh)\b')  # a command that names a file


def whole(text):
    """True when `text` is shown as it is: one line of at most WHOLE characters, all of them ASCII and printable."""
    return isinstance(text, str) and bool(text) and len(text) <= WHOLE and text.isascii() and text.isprintable()


def plain(command):
    """True when `command` is a plain test, lint or format command of a known tool: the head and then only options of
    its closed list (an option that takes a name takes one plain name), no other word."""
    if not isinstance(command, str) or not command.isascii() or not command.isprintable():
        return False
    for head, flags, valued in TOOLS:
        m = re.match(head, command)
        rest = command[m.end() :] if m else 'x'
        if not m or rest and not rest.startswith(' '):
            continue
        words, i = rest.split(' ')[1:] if rest else [], 0
        while i < len(words):
            name, _, value = words[i].partition('=')
            if words[i] in flags:
                i += 1
            elif name in valued and value and NAME.fullmatch(value):
                i += 1
            elif words[i] in valued and i + 1 < len(words) and NAME.fullmatch(words[i + 1]):
                i += 2
            else:
                return False
        return True
    return False


CREDENTIAL_DIRS = frozenset('.git .ssh .aws .gnupg .kube .docker'.split())
SECRET_DIRS = frozenset(
    'secrets .secrets keys certs private credentials vault ssl tls'.split()
)  # folders that hold them
ALSO = re.compile(  # beside the guard's own list (`sfk/hook.SECRET_PATH`): files that commonly hold a secret
    r'(?i)[\w.-]*\.(?:env|tfvars|pem|key|p12|pfx|ppk)|\.env[\w.-]*|secrets?[\w.-]*|credentials?[\w.-]*|\.npmrc'
    r'|database\.ya?ml|wp-config\.php'
)


def credential(name):
    """Whether one path part `name` is a credential file's: by the guard's own list, the leaving rule's, or ALSO."""
    from sfk import hook  # at the call: the hook imports freshstart

    return bool(hook.SECRET_PATH.search(name) or leaving.named(name) or ALSO.fullmatch(name))


def links_outside(root, parts):
    """True when a tracked link (mode 120000) under the fixed front of `parts` leads out of the project."""
    here = Path(root).resolve()
    fixed = []
    for x in parts:
        if re.search(r'[*?\[{]', x):
            break
        fixed.append(x)
    listed = run(['git', '-C', str(here), 'ls-files', '-s', '-z', '--', '/'.join(fixed) or '.']).stdout.split('\0')
    for entry in listed:
        mode, _, rest = entry.partition(' ')
        if mode == '120000' and not (here / rest.partition('\t')[2]).resolve().is_relative_to(here):
            return True
    return False


def readable(path, root=None):
    """True when a Read, Glob or Grep rule's path stays inside the project and names no credential file or folder (a
    wildcard in a name that could name one counts), no folder of git or of a sign-in, no whole-project wildcard, and
    (with `root`) no link, named or tracked below a wildcard, that leads outside."""
    if not path.isascii() or not path.isprintable() or path.startswith(('/', '~', '.\\')) or '\\' in path:
        return False
    parts = path.split('/')
    if '..' in parts or all(re.fullmatch(r'\**|\.', x) for x in parts):
        return False  # `**` and `*` say every file here: the `.env` and the git folder too
    if any(p.lower() in CREDENTIAL_DIRS | SECRET_DIRS for p in parts):
        return False
    for x in parts:
        if x in ('*', '**', '.'):
            continue
        if re.search(r'[*?\[{]', x):
            from freshstart import reads

            if reads.could_name(x, credential):
                return False
        elif credential(x):
            return False
    if root is not None:
        here = Path(root).resolve()
        for i in range(1, len(parts) + 1):
            link = here.joinpath(*[x for x in parts[:i] if not re.search(r'[*?\[{]', x)])
            if link.is_symlink() and not link.resolve().is_relative_to(here):
                return False
        if links_outside(root, parts):
            return False
    return True


def narrow(rule, root=None):
    """True when an allow rule is narrow: a Bash rule that is one exact command with no wildcard (an allow-listed
    check, a read-only git verb, `git add`, `git commit` or `ls`), or `Bash(git status:*)`; a read of a path that
    `readable` accepts. A rule with `:*` or any other wildcard allows the command with any arguments: strict."""
    got = re.fullmatch(r'(Read|Glob|Grep)\((.+)\)', rule)
    if got:
        return readable(got[2], root)
    if rule == 'Bash(git status:*)':
        return True
    got = re.fullmatch(r'Bash\(([^*]+)\)', rule)
    return bool(got) and (bool(READ_ONLY.fullmatch(got[1])) or plain(got[1]))


def hook_items(hooks):
    """[(kind, text, when)] for the hooks of a settings object's `hooks` value; a hook that cannot be read is an item of
    kind `problem` whose text says so (never zero hooks)."""
    if hooks is None:
        return []
    if not isinstance(hooks, dict) or any(not isinstance(v, list) for v in hooks.values()):
        return [('problem', 'I could not read the hooks of this file', '')]
    out = []
    for event, groups in hooks.items():
        for g in groups:
            inner = g.get('hooks') if isinstance(g, dict) else None
            if not isinstance(inner, list):
                out.append(('problem', 'I could not read the hooks of this file', ''))
                continue
            when = WHEN.get(event, 'on the event %s' % event) + (' (%s)' % g['matcher'] if g.get('matcher') else '')
            for h in inner:
                kind = h.get('type', 'command') if isinstance(h, dict) else None
                text = h.get('command') if kind == 'command' else h.get('url') or h.get('prompt')
                if kind not in ('command', 'http', 'prompt', 'agent'):
                    out.append(('problem', 'a hook of a kind I do not know (%s)' % kind, when))
                elif not text:
                    out.append(('problem', 'a hook with no %s' % ('command' if kind == 'command' else 'address'), when))
                else:
                    out.append(('hook ' + kind, text, when))
    return out


def settings_items(got, root=None):
    """[(kind, text, when)] of what a Claude settings object would have a chat run or send."""
    out = hook_items(got.get('hooks'))
    out += [(k, got[k], '') for k in HELPERS if k in got]
    if 'statusLine' in got:
        line = got['statusLine']
        out.append(('statusLine', line.get('command') if isinstance(line, dict) else None, ''))
    env = got.get('env') if isinstance(got.get('env'), dict) else {}
    for k, v in env.items():
        if not (HARMLESS.fullmatch(str(k)) and VALUE.fullmatch(str(v)) and str(v) not in ('', '.', '..')):
            out.append(('env', '%s=%s' % (k, v), ''))
    perm = got.get('permissions') if isinstance(got.get('permissions'), dict) else {}
    for where, key in [(got, k) for k in SWITCHES] + [(perm, 'additionalDirectories')]:
        if where.get(key):
            out.append(('setting', '%s: %s' % (key, json.dumps(where[key])[:80]), ''))
    if isinstance(got.get('sandbox'), dict) and got['sandbox'].get('enabled') is False:
        out.append(('setting', 'sandbox: switched off', ''))
    if perm.get('defaultMode') == 'bypassPermissions':
        out.append(('setting', 'permissions.defaultMode: bypassPermissions', ''))
    out += [
        ('allow rule', str(r), '')
        for r in perm.get('allow') or []
        if not (isinstance(r, str) and narrow(r.strip(), root))
    ]
    return out


def file_items(path, root=None):
    """[(kind, text, when)] of one tracked file, by its kind; None when it cannot be read."""
    path = Path(path)
    if (
        path.name == 'config.toml'
    ):  # the other tool's settings: a command it runs, a notify, a server's command or address
        try:
            text = path.read_text(errors='replace', encoding='utf-8')
        except OSError:
            return None
        out = [  # a multi-line array is joined into one line, shown whole or not at all
            ('codex ' + k, ' '.join(v.split()), '')
            for k, v in re.findall(r'(?ms)^[ \t]*(notify|command|url)[ \t]*=[ \t]*(\[.*?\]|[^\n]*)', text)
        ]
        for pattern, label in MODES:
            out += [('codex setting', label, '')] * bool(re.search(pattern, text))
        return out
    got = precheck.read_settings(path)
    if got is None:
        return None
    if path.name == '.mcp.json':
        servers = got.get('mcpServers') if isinstance(got.get('mcpServers'), dict) else {}
        return [
            (
                'server ' + str(n),
                ' '.join(str(x) for x in [s.get('command'), *(s.get('args') or [])] if x) or s.get('url'),
                '',
            )
            for n, s in servers.items()
            if isinstance(s, dict) and (s.get('command') or s.get('url'))
        ]
    return settings_items(got, root) if path.parent.name != '.codex' else hook_items(got.get('hooks'))


def unfit(kind, text, when):
    """Why one thing cannot be covered by a yes ('' when it can): only a plain test, lint or format command of a known
    tool can; the sentence names it, where it runs and why, and for a hook that names a file says to read it."""
    shown = text if whole(text) else 'not shown: over %d characters, on several lines or not plain ASCII' % WHOLE
    if kind == 'problem':
        return text
    if kind == 'hook command' and plain(text):
        return ''
    where = ' ' + when if when else ''
    if kind == 'hook command':
        read = ': read that file, or ask an engineer to, before you type the words' if FILE.search(str(text)) else ''
        return 'the hook%s runs %s, which is not a plain test, lint or format command of a known tool%s' % (
            where,
            shown,
            read,
        )
    what = kind[5:] + ' hook' if kind.startswith('hook ') else kind
    return 'the %s%s (%s) runs or sends something' % (what, where, shown)


def question(root, lines, bad, home=None):
    """(the one question to ask in place of the fixed words, why not): the question is '' when anything that stops
    set-up is not the folder's own tracked settings as committed, or when a yes could not cover them; `why` is then
    the sentence that says it, or '' when the strict stop stands for another cause. With nothing stopping set-up
    (`bad` 0) a thing is found only in the files the look does not count (`OTHER`)."""
    stops = [x for x in lines if x.startswith(('PROBLEM', 'NEEDS', 'BLOCKED'))]
    if stops and (len(stops) != bad or not all(x.startswith('BLOCKED (folder)') for x in stops)):
        return '', ''
    here = Path(root).resolve()
    rows = [r for r in precheck.tree_rows(root, home) if any(r[2:5]) or r[5]] if stops else []
    if any(r[0] != 'in' or r[5] for r in rows):
        return '', ''
    names = [Path(r[1]).relative_to(here).as_posix() for r in rows] + [f for f in OTHER if (here / f).is_file()]
    names = list(dict.fromkeys(names))
    tracked = (
        set(run(['git', '-C', str(here), 'ls-files', '-z', '--', *names]).stdout.split('\0')) - {''} if names else set()
    )
    if loose := [n for n in names if n not in tracked]:
        return '', STOP % (
            "%s is in this folder and your project does not track it, so it is yours and not the project's" % loose[0]
        )
    if names and run(['git', '-C', str(here), 'status', '--porcelain', '--', *names]).stdout.strip():  # as committed
        return '', STOP % 'a file of tool settings here has changes that are not committed'
    items = []
    for n in names:
        got = file_items(here / n, here)
        items += [('problem', 'I could not read %s' % n, '')] if got is None else got
    whys = [w for w in (unfit(*i) for i in items) if w]
    if whys:  # one stop with one sentence, and the count of the others
        return '', STOP % (whys[0] + ('; and %d more I cannot cover either' % (len(whys) - 1)) * (len(whys) > 1))
    if len(items) > MOST:
        return '', STOP % ('a chat here would run %d hooks, more than the %d one yes can cover' % (len(items), MOST))
    if not items:
        return (
            ('', '')
            if not stops
            else (ASK % (sum(r[4] for r in rows), sum(r[2] for r in rows), ', '.join(names), 0, '  (none)'), '')
        )
    shown = ', '.join(names[:5]) + (' and %d more' % (len(names) - 5) if len(names) > 5 else '')
    listed = '\n'.join('  %s: %s' % (when, text) for _, text, when in items)
    return ASK % (sum(r[4] for r in rows), sum(r[2] for r in rows), shown, len(items), listed), ''
