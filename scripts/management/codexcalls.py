"""What the guard is asked for each call Codex sends to its hook: the translation of a call into the forms the kit's
check reads, and the refusals that are made here and are only a reading of text (docs/CODEX.md). It decides nothing
about a write or a command: every path and every command goes to the check (`sfk.hook`), which decides. A refusal made
here is one call's refusal (the caller records it as a scope block, three of which park the task) and never halts the
team: the old rules of the check keep that severity for what they refuse.

ASSUMED, not run: where the patch text sits in `tool_input` (every string in it is read), that the shell tool names its
command `command`, and the tool names in KNOWN. A real run corrects KNOWN and nothing else."""

import glob
import itertools
import os
import re
import shlex

KNOWN = ('Bash', 'shell', 'local_shell', 'apply_patch')  # the tool names the guard knows; every other one is refused
MAX_COMMAND = 100000  # characters of one call's text read: a larger call is refused before any scan
HEADER = re.compile(r'\*\*\* (?:Update File|Add File|Delete File|Move to): *([^\n]*?) *$', re.M)  # a patch's file line
SHELL, BUNDLE = re.compile(r'^[a-z]*sh$'), re.compile(r'^-[A-Za-z]*c$')  # a shell's name; its flags ending in c
UNREADABLE = re.compile(r'[$`\'"\\;&|<>(){}*?]')  # a path in a patch that is not a plain one
SEARCHES = frozenset(  # programs that go through a folder: not started from a folder above the tool's
    'find git grep egrep fgrep rg ag tar zip rsync cp mv ln rm du tree xargs chmod chown fd fdfind '
    'http.server http-server live-server serve caddy'.split()  # the last ones serve a folder
)
LOCATORS = frozenset(['locate', 'plocate', 'mlocate'])  # search a database of every path: refused whatever the folder
RECURSIVE_LS = re.compile(r'-[A-Za-z]*R[A-Za-z]*|--recursive')  # `ls -R` goes through a folder too
OVERRIDE = re.compile(r'\bCODEX_HOME\b|\bcodex\b[^|;&\n]*\s(?:-c|--config)(?:\s|=|$)')


def real(word, cwd):
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(word)))


def lands_in(word, cwd, folder):
    """True when `word`, read as a path from the folder the command runs in (links followed), is the tool's folder or
    inside it."""
    target = real(word, cwd)
    return target == folder or target.startswith(folder + os.sep)


def braces(word, limit=64):
    """The words a brace expression stands for (`../{t,x}ool` is two), at most `limit` of them; a word without one is
    itself."""
    m = re.search(r'\{([^{}]*,[^{}]*)\}', word)
    if not m or limit < 2:
        return [word]
    out = []
    for part in m.group(1).split(','):
        out += braces(word[: m.start()] + part + word[m.end() :], limit // 2)
    return out[:limit]


def names_folder(text, cwd, folder):
    """True when the command's text names the tool's folder: as written, in any piece of it that is read as a path
    from the folder the command runs in (`../tool`, `cd` into it, `git -C`, a path in a quoted script), in a pattern
    that expands to it (`../t?ol/auth.json`), or as the starting folder of a search or a recursive program that is a
    folder above it (`find ..`, `git -C ..`). A command that builds the path in another way (a program, a variable,
    `eval`) is not seen."""
    words = set(re.findall(r'[^\s\'"`;|&()<>=,:{}\[\]]+', text)) | {
        w.strip('\'"') for w in text.split() if re.search(r'[*?\[]', w)
    }
    words |= {b for w in text.split() if len(w) < 1024 and '{' in w for b in braces(w.strip('\'"'))}
    words = {w for w in words if len(w) < 1024}  # nothing longer is a path (and a long one is slow to resolve)
    hit = folder in text
    for w in words:
        hit = hit or lands_in(w, cwd, folder)
        if not hit and re.search(r'[*?\[]', w):
            hit = any(
                lands_in(g, '/', folder)
                for g in itertools.islice(glob.iglob(os.path.join(cwd, os.path.expanduser(w))), 200)
            )
    above = any(folder.startswith(real(w, cwd).rstrip('/') + '/') for w in words)
    return (
        hit
        or bool(words & LOCATORS)
        or (above and bool(words & SEARCHES or ('ls' in words and any(map(RECURSIVE_LS.fullmatch, words)))))
    )


def patches(call, text, cwd, folder):
    """None when `text` holds no patch header; else `(calls, why)`: one write call for each file the headers name
    (`*** Update File:`, `Add File:`, `Delete File:`, `Move to:`), asked of the check's own rule for a write. Whatever
    precedes a header does not matter. A `*** Begin Patch` with no readable file line, a path that is not a plain one,
    or one in the tool's folder is refused."""
    paths = HEADER.findall(text)
    if not paths and '*** Begin Patch' not in text:
        return None
    if not paths or any(UNREADABLE.search(p) for p in paths):
        return [], 'a patch whose files cannot be read is refused'
    if folder and any(lands_in(p, cwd, folder) for p in paths):
        return [], "the tool's own folder, with the hook in it, is closed to a patch"
    return [dict(call, tool_name='Write', tool_input={'file_path': p}) for p in paths], ''


def script_of(words):
    """The command text of a list of words: the script of `bash -lc SCRIPT` (any shell, any flags that end in c), else
    the words joined; None when a shell is asked for a script and there is none."""
    if words and SHELL.match(os.path.basename(words[0])):
        for i, w in enumerate(words[1:], 1):
            if BUNDLE.match(w):
                return words[i + 1] if i + 1 < len(words) else None
    return shlex.join(words)


def calls(call, folder):
    """What the guard is asked for one call, in the forms its check reads: `(calls, why)`. A shell tool's command is a
    string or a list; the script of a list that starts with a shell is the command text, checked by every rule. Every
    command text is scanned for patch headers, and the edit tool's text is a patch. A tool name not in KNOWN, a call
    over MAX_COMMAND characters, a command that names the tool's folder or moves or overrides its settings
    (`CODEX_HOME=...`, `codex -c ...`) is refused. `why` is a refusal made here."""
    tool, inp, cwd = call.get('tool_name'), call.get('tool_input') or {}, call.get('cwd') or ''
    if tool not in KNOWN:
        return (
            [],
            'the tool "%s" is not one the guard knows (%s); a real run shows its name, and the one to add is KNOWN'
            % (
                tool,
                ', '.join(KNOWN),
            ),
        )
    strings = [x for v in (inp.values() if isinstance(inp, dict) else []) for x in (v if isinstance(v, list) else [v])]
    strings = [x for x in strings if isinstance(x, str)]
    if sum(map(len, strings)) > MAX_COMMAND:
        return [], 'a call of more than %d characters is not read: refused' % MAX_COMMAND
    closed = os.path.realpath(folder) if folder else ''
    if tool == 'apply_patch':
        return patches(call, '\n'.join(strings), cwd, closed) or ([], 'a patch that names no file is not read: refused')
    cmd = inp.get('command') if isinstance(inp, dict) else None
    if isinstance(cmd, list) and all(isinstance(x, str) for x in cmd):
        cmd = script_of(cmd)
    if not isinstance(cmd, str):
        return [], 'a command that is not text, or a shell with no script, is not read: refused'
    if (closed and names_folder(cmd, cwd, closed)) or OVERRIDE.search(cmd):
        return [], "a command may not name the tool's folder or move or override its settings (%s)" % cmd[:80]
    out, why = [dict(call, tool_name='Bash', tool_input={'command': cmd})], ''
    more = patches(call, cmd, cwd, closed)  # a patch given to a program in a command: the same reading
    return (out + more[0], more[1]) if more else (out, why)
