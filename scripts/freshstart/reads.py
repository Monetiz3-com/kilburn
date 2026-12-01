"""freshstart.reads: what an agent's reads are held to, as data: the system folders a read may reach beyond its work
area (programs and libraries it needs to run), and the names of credential files beyond those the guard already
holds. The guard (`sfk.hook`) decides; this only lists.

What it covers: a read by an absolute path (or one that climbs out with `..`) by an agent's own tool or by a command
that reads a file (`cat`, `head`, `grep`). What it does not: a program the agent writes and runs, which reads what its
user can read (the sandbox is the authority there), and a credential kept under a name no pattern here knows."""

import fnmatch
import glob
import itertools
import os
import re
import shlex
import time
from pathlib import Path

from . import deny, gitshared, greps, hiding, wrapped

# the places a read may reach besides the work area, the run's own folder and the temp folders: system programs, their
# libraries and their settings
SYSTEM = (
    '/usr',
    '/lib',
    '/lib32',
    '/lib64',
    '/bin',
    '/sbin',
    '/opt',
    '/etc/ld.so.cache',  # what a program needs of the machine's settings: the linker's, the public certificates, the
    '/etc/ld.so.conf',  # resolver's file, the hosts, the time zone, the system's name; not the ssh folder, the private
    '/etc/ld.so.conf.d',  # certificates, the password and sudo files
    '/etc/ssl/certs',
    '/etc/ca-certificates',
    '/etc/pki/tls/certs',
    '/etc/resolv.conf',
    '/etc/hosts',
    '/etc/localtime',
    '/etc/timezone',
    '/etc/hostname',
    '/etc/os-release',
    '/etc/mime.types',
    '/etc/alternatives',
    '/System',
    '/Library',
    '/Applications',
)

# credential file names, as the part of a pattern the guard puts beside its own: key and certificate files, a
# database password file, a state file of the infrastructure tool, a cloud service account's key, and the owner's list
# of private names (which holds exactly what must not reach an agent's output)
NAMES = (
    r'local-leak-terms\.txt|\.dockercfg|\.htpasswd|'
    r'[^\s/\'"\[\]{}!*?]+\.(?:pem|key|p12|pfx)|\.pgpass|terraform\.tfstate(?:\.backup)?'
    r'|[\w.-]*service[-_]?account[\w.-]*\.json'
)


CRED_EXT = re.compile(r'\.(?:pem|key|p12|pfx)$')  # a name the pattern above leaves out for its brackets
GLOB = re.compile(r'(\[[^\]]*\]|\*|\?)')
STAR = ('', 'a', '.key', '.pem', '.p12', '.pfx', '.json')  # what a `*` is tried as
ANY = ('a', '.', '_', 'e', 'k', 'y', '1', 'x')  # what a `?` and a class that leaves characters out are tried as


def could_name(pattern, names):
    """True when a shell pattern (braces spelled out) could name a file `names(text)` takes for a credential: each glob
    part is tried as the fills above (no dot from a `*`, `?` or class at a path part's start, as a shell has it)."""
    if pattern[:1] in ('-', '!', ':'):  # an option, or a pattern that leaves files out (`--exclude=*.env`, `':!.env'`)
        return False
    parts, options = GLOB.split(pattern), []
    for i, part in enumerate(parts):
        if i % 2 == 0:
            options.append((part,))
            continue
        if part[0] == '[':
            body = part[1:-1]
            fills = ANY if body[:1] in '!^' else tuple(dict.fromkeys(body.replace('-', '')))[:12] or ANY
        else:
            fills = STAR if part == '*' else ANY
        if not parts[i - 1] or parts[i - 1].endswith('/'):  # the start of a path part: no dot from a `*` or a `?`
            fills = tuple(f for f in fills if not f.startswith('.') or part[0] == '[' and '.' in part) or ('a',)
        options.append(fills)
    return any(names(''.join(c)) for c in itertools.islice(itertools.product(*options), 3000))


CLOSED = (
    'a %s named %s is kept closed to agents wherever it is, because that tool keeps its sign-in in a %s of '
    "that name: rename the project's %s (for example %s), or let a person change these files"
)
FILE_NAMES = '.npmrc .pypirc .cargo/credentials.toml .gem/credentials .m2/settings.xml'.split()  # files, not folders


def closed_say(text, is_dir=False):
    """The sentence for a project's own path kept closed only for a sign-in tool's name (`deploy/.kube`, a `.npmrc`);
    '' for any other path. It says file or folder as the name is (a folder that bears a file's name is a folder)."""
    for _kind, names in deny.HOME_FOLDERS:
        for name in names:
            if m := re.search(r'(?:^|[/\s\'"=:])' + re.escape(name) + r'(?:$|[/\s\'"])', text):
                what = 'file' if name in FILE_NAMES and not is_dir and not m.group(0).endswith('/') else 'folder'
                return CLOSED % (what, name, what, what, 'deploy/' + name.lstrip('.').replace('/', '-'))
    return ''


def refused_match(full, names, areas, limit=10000, seconds=2.0):
    """(file, exact): the first existing file the absolute pattern `full` matches that `names(path)` takes for a
    credential, or ''. `exact` is True when its fixed part is inside `areas` and the matching finished (`limit` files,
    `seconds`); a link out of the areas counts as refused. Otherwise the caller judges by the pattern's shape."""
    fixed = re.split(r'[*?\[]', full)[0].rsplit('/', 1)[0] or '/'
    if os.path.lexists(full) and CRED_EXT.search(full):  # a file whose name holds a bracket is named as it is
        return full, True

    def within(path, real=True):
        return any(_in(os.path.realpath(path) if real else os.path.normpath(path), os.path.realpath(a) if real else a)
                   for a in areas if a)  # fmt: skip

    if not within(fixed, False):
        return '', False
    if not within(fixed):  # written inside the areas, a link that leaves them: not followed, refused
        return fixed, True
    end = time.monotonic() + seconds
    for seen, found in enumerate(glob.iglob(full), 1):
        if seen > limit or time.monotonic() > end:
            return '', False
        if names(found) or names(os.path.realpath(found)) or not within(found):
            return found, True
    return '', True


BUILT = re.compile(r'[$`*?\[{]|^~[+-]')  # `~+` and `~-` are the folder the shell is in and was in
WAY = 'cd to a folder written out, or $PWD, $HOME, $(pwd) or $(git rev-parse --show-toplevel)'
IDIOM = re.compile(r'\$\((?:pwd|git rev-parse --show-toplevel)\)')


def known(dest, cwd, home, top, cmd):
    """(the folder, '') or (it, the sentence) when the shell picks it when the command runs. Known: `$PWD`, `$HOME`, and
    `$(pwd)` and `$(git rev-parse --show-toplevel)` by exact text when no other substitution is in the command."""
    one, rest = IDIOM.search(cmd), IDIOM.sub('', cmd)
    if dest in ('$', '$(pwd)', '$(git rev-parse --show-toplevel)') and one and not re.search(r'\$\(|`', rest):
        return (top if 'git' in (dest if dest != '$' else one[0]) else cwd), ''
    dest = re.sub(r'\$\{?PWD\}?', cwd, re.sub(r'\$\{?HOME\}?', home or cwd, dest))
    if BUILT.search(dest):
        return dest, 'a folder chosen when the command runs (%s) is not judged: %s' % (dest, WAY)
    return dest, ''


def moves(argv):
    """The folders a command moves into by its own option (`env -C`, `make -C`, `git -C`, `tar -C`) and the targets of
    `ln -s`: paths to be judged as a read of them."""
    out = []
    if {os.path.basename(a) for a in argv[:3]} & {'env', 'make', 'git', 'tar'}:
        for i, a in enumerate(argv[1:], 1):
            m = re.fullmatch(r'(?:-C|--chdir|--directory)(?:=?(.+))?', a)
            if m and (m[1] or i + 1 < len(argv)):
                out.append(m[1] or argv[i + 1])
    if argv and os.path.basename(argv[0]) == 'ln' and any(re.fullmatch(r'-\w*s\w*|--symbolic', a) for a in argv[1:]):
        out += [a for a in argv[1:] if not a.startswith('-')][:-1]  # the targets: all but the name of the link
    return out


HOME_SAY = 'HOME is not to be unset, hidden or built when the command runs: a shell then takes ~ from the password file'


def escapes(words, argv):
    """The sentence for a command that drops or builds HOME for a child shell, or sets CDPATH, or ''."""
    head, bare = argv[0] if argv else '', 'HOME' in argv[1:]
    if any(w.startswith('CDPATH=') and w != 'CDPATH=' for w in words) or (head == 'export' and 'CDPATH' in argv):
        return 'CDPATH is not to be set: it changes where `cd` goes'
    unset = re.search(r'(?:^|\s)(?:-u|--unset[= ])\s*(?:HOME\b|\S*[$`*?\[{])', ' '.join(argv))
    dropped = head in ('export', 'declare', 'typeset') and bare and {'-n', '+x'} & set(argv)
    built = any(re.match(r'HOME=.*[$`*?\[{]', w) for w in words)
    return HOME_SAY * bool(
        built or dropped or (head == 'read' and bare) or ('env' in map(os.path.basename, argv[:3]) and unset)
    )


# a secret: a setting named password, token, key... with a value that is no reference (`${X}`, `$NAME`), a netrc login,
# a kube key, a private key block (PEM or PuTTY)
REFERENCE = r'(?!\$\{|\$\(|(?-i:\$[A-Z_][A-Z0-9_]*)\s*$|\s)'
SECRET_NAME = (
    r'(?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key|bearer|credentials|dsn|_auth|'
    r'client[_-]key[_-]data|(?<![A-Za-z])auth(?:orization)?(?![A-Za-z]))'
)
HOLDS = re.compile(
    r'(?im)^\s*["{,]?\s*"?(?://\S*:)?[\w.-]*'
    + SECRET_NAME
    + r'\w*"?(?:[ \t]*[=:]|[ \t]+)\s*(?:"?'
    + REFERENCE
    + r'\S+|\n\s+-\s+\S+)'
    r'|-----BEGIN [A-Z ]*PRIVATE KEY-----|PuTTY-User-Key-File|^Private-Lines:|(?s:\bmachine\s+\S+.*?\bpassword\s+\S+)'
    r'|^[^\s:]+:(?:\$(?:apr1|2[aby]?|[156])\$|\{SHA\})\S+|\A\s*[A-Za-z0-9+/=_-]{32,}\s*\Z'  # a hash line; a bare value
)
BIG = 1000000  # a file larger than this is not read as text


def _holds(data, leaks, name=''):
    """True when file content `data` (bytes) holds a secret or is not text: fail closed. In a file whose own name says
    secret (`secrets.yml`) a list item or an array of strings counts, whatever the key."""
    text = data.decode('utf-8', errors='replace')
    return (
        b'\0' in data
        or len(data) > BIG
        or bool(HOLDS.search(text))
        or any(k == 'secret' for k, _ in leaks.scan_text(text, [], 'builtin'))
        or bool(SECRET_NAME_WORD.search(os.path.basename(name)) and ITEMS.search(text))
    )


SECRETS_FILE = re.compile(r'(?i)(?:^|/)(?:secrets?|credentials?)\.[a-z]+$')  # judged by what it holds
SECRET_NAME_WORD = re.compile(r'secret|credential|passw', re.I)
ITEMS = re.compile(r'(?m)^\s*-\s+\S|\[\s*["\']')  # a list item or an array of strings


def tips(cwd, files):
    """{file: its bytes at the tip} for the tracked `files`, in one `git cat-file --batch` call (a file with no copy
    there, or a name with a line end, is not in it); None when git does not answer or the answer cannot be read."""
    import subprocess

    from sfk.common import FactoryError, safe_git

    files = [f for f in files if '\n' not in f]
    if not files:
        return {}
    try:
        cmd, env = safe_git(['git', 'cat-file', '--batch'], None)
        data = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            input=''.join('HEAD:./%s\n' % f for f in files).encode(),
            capture_output=True,
            timeout=60,
        ).stdout
    except (FactoryError, OSError, subprocess.SubprocessError):
        return None
    out, i = {}, 0
    for f in files:
        end = data.find(b'\n', i)
        head = data[i:end].split() if end >= 0 else []
        if len(head) == 2 and head[1] == b'missing':
            i = end + 1
        elif len(head) == 3 and head[1] == b'blob' and head[2].isdigit() and end + 1 + int(head[2]) < len(data):
            out[f], i = data[end + 1 : end + 1 + int(head[2])], end + 2 + int(head[2])
        else:
            return None
    return out


def holding(cwd, named, tracked, tip=True):
    """Of the credential-named files `named` (a `.tfvars` counts when it holds a secret), those that stay credential
    files for a BROAD read: an untracked one, and one whose copy on disk or at the tip holds a secret (`HOLDS`, the
    kit's patterns) or cannot be read as text (NUL byte, unreadable, too large: fails closed). Plain settings and a
    public certificate are not. The tip's copies are read in one call. Older history is not looked at."""
    from sfk import leaks

    out, disks = [], {}
    for f in named:
        try:
            disks[f] = Path(cwd, f).read_bytes()[: BIG + 1] if f in tracked or f.endswith('.tfvars') else None
        except OSError:
            disks[f] = b'\0'
    clean = [f for f in named if f in tracked and disks[f] is not None and not _holds(disks[f], leaks, f)]
    tip = tips(cwd, clean) if tip else {}  # None: git did not answer, so each of them holds
    for f in named:
        if (
            disks[f] is None
            or _holds(disks[f], leaks, f)
            or f in clean
            and (tip is None or _holds(tip.get(f, b''), leaks, f))
        ):
            out.append(f)
    return out


def outside(paths, cwd, names, limit=2000, seconds=8.0):
    """Credential-named files that hold a secret in the folders `paths` that lie outside the git tree of `cwd` (relative
    to `cwd`); a folder with more than `limit` files, or that takes more than `seconds`, is refused as a whole."""
    from sfk.common import run

    top = run(['git', 'rev-parse', '--show-toplevel'], cwd=cwd).stdout.strip()
    top = os.path.realpath(top) if top else ''  # with no tree around `cwd` every folder is outside it
    found, end = [], time.monotonic() + seconds
    for p in paths:
        here = os.path.realpath(os.path.join(cwd, p))
        if not os.path.isdir(here) or _in(here, top):
            continue
        cands, seen = [], 0
        for base, _dirs, files in os.walk(here):
            for f in files:
                seen += 1
                cands += [os.path.join(base, f)] * bool(names(os.path.join(base, f)))
        if seen > limit or time.monotonic() > end:
            found.append(os.path.join(p, '(too big to look through)'))
        else:
            found += [os.path.join(p, os.path.relpath(f, here)) for f in holding(cwd, cands, set(cands), tip=False)]
    return found


# what a command leaves out: `--exclude=x`, `--exclude-dir x`, `-g '!x'`, `--glob=!x`, `':!x'`, `':(exclude,glob)x'`
EXCL = re.compile(
    r"""(?:--exclude(?:-dir)?(?:=|\s+)|(?:--i?glob(?:=|\s+)|-g\s+)['"]?!)['"]?([^\s'"]+)['"]?"""
    r"""|['"]?:(?:!|\([^)]*exclude[^)]*\))([^\s'"]+)['"]?"""
)


QUOTED = re.compile(r"""\s-[A-Za-z]*[ce]\s+(?:'[^']*'|"[^"]*")|\s--(?:eval|command)[= ](?:'[^']*'|"[^"]*")""")


def blank(cmd):
    """`cmd` with each exclusion word that stands as a word of the command itself blanked: leaving a file out reads
    nothing. One inside the quoted text of a program given to `-c` or `-e` stays, as the program may build a name."""
    kept = []

    def hold(m):
        kept.append(m[0])
        return '\0%d\0' % (len(kept) - 1)

    return re.sub('\0(\\d+)\0', lambda m: kept[int(m[1])], EXCL.sub(' ', QUOTED.sub(hold, cmd)))


def unmagic(paths):
    """For pathspec words, (pattern, folds case): the magic `:(...)` of a word that does not leave files out is taken
    off (`:(icase)*RC` names what `*RC` names, with the case folded); a word of no magic is as it is."""
    out = []
    for p in paths:
        m = re.match(r':\(([^)]*)\)', p)
        if m and 'exclude' not in m[1]:
            out.append((p[m.end() :], 'icase' in m[1].split(',')))
        else:
            out.append((p, False))
    return out


def trace(line):
    """([(a simple command of `line`, as text; the brackets it stands in)], how many cuts there were): cut at
    `; & | ( )` and a line end outside quotes, a comment (`#` at a word's start, outside quotes) taken off; `>&`, `&>`
    and `2>&1` do not cut."""
    line = line.strip()
    out, cur, quote, i, cuts, stack, count, group = [], '', '', 0, 0, [], 0, ()
    while i < len(line):
        c = line[i]
        if quote:
            cur += c
            if c == '\\' and quote == '"' and i + 1 < len(line):
                i, cur = i + 1, cur + line[i + 1]
            elif c == quote:
                quote = ''
        elif c == '\\':
            i, cur = i + 1, cur + line[i : i + 2]
        elif c in '\'"':
            quote, cur = c, cur + c
        elif c == '#' and (not cur or cur[-1].isspace()):
            i = line.find('\n', i) if '\n' in line[i:] else len(line)
            continue
        elif c in ';&|()\n' and not (c == '&' and (line[i - 1 : i] == '>' or line[i + 1 : i + 2] == '>')):
            out.append((cur, group))
            cur, cuts = '', cuts + 1
            if c == '(':
                count += 1
                stack.append(count)
            elif c == ')' and stack:
                stack.pop()
            group = tuple(stack)
        else:
            cur += c
        i += 1
    return [(x.strip(), g) for x, g in [*out, (cur, group)] if x.strip()], cuts


LITERAL = re.compile(r'literal-pathspecs|LITERAL_PATHSPECS|RIPGREP_CONFIG_PATH')


def _words(seg):
    try:
        return shlex.split(seg)
    except ValueError:
        return seg.split()


def _find(items, name, args):
    """The index of the command that holds `name` and all of `args` (else one that holds `name`), or None."""
    for need in (args, []):
        for k, (seg, _) in enumerate(items):
            words = _words(seg)
            if name in map(os.path.basename, words) and all(a in words for a in need):
                return k
    return None


def lost(items, k, line):
    """True when the folder the command `k` runs in cannot be followed plainly: a second change of folder, a `popd`, a
    `cd -`, an `OLDPWD=`, or one made inside brackets the command is not in."""
    if re.search(r'(?:^|[\s;&|(])OLDPWD=', line):
        return True
    moves = []
    for seg, group in items[:k]:
        words = [w for w in _words(seg) if not re.match(r'\w+=', w)]
        if words and os.path.basename(words[0]) in ('cd', 'pushd', 'popd'):
            moves.append((words, group))
    if not moves:
        return False
    (words, group), group_k = moves[0], items[k][1]
    return (
        len(moves) > 1
        or os.path.basename(words[0]) == 'popd'
        or words[1:2] in (['-'], ['~-'])
        or group_k[: len(group)] != group
    )


def own(line, name, args):
    """(the text of the one simple command of `line` that reads, whether it is the only command: None when the folder
    it runs in cannot be followed plainly). Only its own words can leave a file out: an exclusion in another command,
    an `echo` or a comment leaves nothing out. A word that makes an exclusion untrusted counts from anywhere."""
    items, cuts = trace(line)
    k = _find(items, name, args)
    if k is None:
        return ' '.join(LITERAL.findall(line)), False
    return (items[k][0] + ' ' + ' '.join(LITERAL.findall(line))).strip(), None if lost(items, k, line) else cuts == 0


def dropped(argv):
    """`argv` without the words that are the value of grep's `--exclude` or `--exclude-dir` in its space form (also
    behind `env`, `nice`, `timeout` and the like)."""
    inner = wrapped.unwrap(argv) if argv else []
    start = len(argv) - len(inner)
    if not inner or os.path.basename(inner[0]) not in greps.NAMES or argv[start:] != inner:
        return argv
    gone = {i + 1 for i, a in enumerate(argv[:-1]) if i >= start and a in ('--exclude', '--exclude-dir')}
    return [a for i, a in enumerate(argv) if i not in gone]


TOO_MANY = 'a pattern that makes more paths than can be looked through is not judged: name the folders to search'


def expand(paths, cwd, braces, limit=2000):
    """(the paths the shell makes of the words `paths` (a glob, a brace list), as typed from `cwd`: those that exist
    now; a sentence that refuses them) when there are too many, or a word is the folder the shell was in (`~-`)."""
    out = []
    for p in paths:
        if p[:2] == '~-':
            return [], 'the folder the shell was in before (~-) is not judged: write the folder out'
        if not re.search(r'[*?\[{]', p):
            continue
        for alt in braces(p):
            full = os.path.join(cwd, alt)
            hits = glob.glob(full) if re.search(r'[*?\[]', alt) else [full]
            out += [os.path.relpath(h, cwd) for h in sorted(hits) if os.path.lexists(h)]
            if len(out) > limit:
                return [], TOO_MANY
    return out, ''


DEREF = {  # the flags of a reader that follows the links it finds
    'rg': r'-[A-Za-z]*L|--follow',
    'tar': r'-[A-Za-z]*h|--dereference',
    'cp': r'-[A-Za-z]*L|--dereference',
    'rsync': r'-[A-Za-z]*L|--copy-links',
}
MAKES = 'a link made in this line and read through in it is not judged: make the link in one command, read in the next'
TOO_BIG = 'the links of this folder are too many to look through: name the folders to search'


def links(cwd, roots, names, pattern='', depth=None, limit=20000, seconds=5.0):
    """The symbolic links under `roots` (as typed from `cwd`) that lead to a folder or to a credential-named file
    (`names(text)`), whose own name fits `pattern`; None when there are too many entries or it takes too long."""
    out, seen, end = [], 0, time.monotonic() + seconds
    for root in roots:
        top = os.path.join(cwd, root)
        for base, dirs, files in os.walk(top):
            entries = [*dirs, *files]
            if depth is not None and base[len(top) :].count(os.sep) >= depth - (not base[len(top) :]):
                dirs[:] = []
            dirs[:] = [d for d in dirs if d != '.git']
            for f in entries:
                seen += 1
                at = os.path.join(base, f)
                if os.path.islink(at) and (not pattern or fnmatch.fnmatch(f, pattern)):
                    real = os.path.realpath(at)
                    if os.path.isdir(real) or names(os.path.basename(real)):
                        out.append(os.path.relpath(at, cwd))
            if seen > limit or time.monotonic() > end:
                return None
    return out


def _find_parts(args):
    """(the folders, the `-name` pattern, the `-maxdepth`, whether `-L`, the command of `-exec`) of `find`'s words."""
    n = next((i for i, a in enumerate(args) if a not in ('-H', '-L', '-P')), len(args))
    take = list(itertools.takewhile(lambda a: a[:1] not in ('-', '!', '('), args[n:]))
    roots, rest = take or ['.'], args[n + len(take) :]
    pattern = next((rest[i + 1] for i, a in enumerate(rest[:-1]) if a in ('-name', '-iname')), '')
    depth = next(
        (int(rest[i + 1]) for i, a in enumerate(rest[:-1]) if a == '-maxdepth' and rest[i + 1].isdigit()), None
    )
    run = next((i for i, a in enumerate(rest) if a in ('-exec', '-execdir', '-ok', '-okdir')), None)
    inner = list(itertools.takewhile(lambda a: a not in (';', '+'), rest[run + 1 :])) if run is not None else []
    deref = '-L' in args[:n] or '-follow' in rest
    return roots, pattern, depth, deref, inner


def through_links(name, args, cmd, cwd, reads, names):
    """(a sentence that refuses the command or '', the links to judge as typed paths) for a reader that follows the
    links it finds (`grep -R`, `rg -L`, `tar -h`, `cp -L`, `find -L`) or is given its paths by `xargs` or `find -exec`:
    every link under the folders it could be given that leads to a folder or a credential file. A link made in the
    same line and followed in it is refused."""
    items, _ = trace(cmd)
    k = _find(items, name, args)
    before = _words(items[k][0]) if k is not None else []
    fed = 'xargs' in map(os.path.basename, before[: before.index(name)] if name in before else [])
    roots, pattern, depth, deref = ['.'], '', None, False
    if name == 'find':
        roots, pattern, depth, deref, inner = _find_parts(args)
        fed = bool(inner) or fed or bool(re.search(r'\|\s*xargs\b', cmd))
        name, args = (os.path.basename(inner[0]), inner[1:]) if inner else (name, args)
    if name == 'find' and not fed:  # a listing of names reads nothing
        return '', []
    follows = (
        greps.parse(args)[1] if name in greps.NAMES else any(re.fullmatch(DEREF.get(name, '(?!)'), a) for a in args)
    )
    old = name == 'tar' and bool(args) and re.fullmatch(r'[A-Za-z]*h[A-Za-z]*', args[0])  # `tar chf - dir`
    zips = name == 'zip' and not any(re.fullmatch(r'-[A-Za-z]*y|--symlinks', a) for a in args)  # zip follows, unless -y
    deref = deref or follows or bool(old) or zips
    if not (fed or deref) or not reads(name, args):
        return '', []
    if deref and re.search(r'(?:^|[;&|(]\s*)ln\s+(?:-\S*s\S*|--symbolic)\b', cmd):  # a link made here, followed here
        return MAKES, []
    if not fed:  # it follows what it finds below the paths it is given
        pos = [a for a in args if not a.startswith('-')]
        given = greps.route(name, args, cwd)[1] if name in greps.NAMES else pos[:-1] if name in ('cp', 'rsync') else pos
        roots = (given if name in greps.NAMES or name in ('cp', 'rsync', 'tar') else pos[1:]) or ['.']
    found = links(cwd, roots, names, pattern, depth)
    return (TOO_BIG, []) if found is None else ('', found)


def chdir(argv):
    """The folder `env -C DIR` or `env --chdir=DIR` moves its command to, or ''."""
    if not argv or os.path.basename(argv[0]) != 'env':
        return ''
    for i, a in enumerate(argv[1:], 1):
        m = re.fullmatch(r'(?:-C|--chdir)(?:=?(.+))?', a)
        if m and (m[1] or i + 1 < len(argv)):
            return m[1] or argv[i + 1]
    return ''


# the options that take the next word as their value, and the letters of the short ones: a word after one is no option
TAKES = {
    'grep': ['-' + c for c in greps.SHORT] + ['--' + o for o in greps.WITH],
    'rg': (
        '-e -f -g -t -T -m -A -B -C -j -M -E -r -d --regexp --file --glob --iglob --type --type-not --max-count '
        '--ignore-file --max-columns --encoding --context --after-context --before-context --threads --sort '
        '--sortr --pre --pre-glob --replace --max-depth --max-filesize --colors --type-add --path-separator'
    ).split(),
}
SHORT = {'grep': greps.SHORT, 'rg': 'efgtTmABCjMErd'}


def reader(cmd):
    """Which tool's exclusion the kit prints for the command: 'git', 'grep', 'rg', or ''."""
    if re.search(r'\bgit\b', cmd):
        return 'git'
    if re.search(r'\b(?:egrep|fgrep|rgrep|zgrep|zegrep|zfgrep|ugrep|ug|grep)\b', cmd):
        return 'grep'
    return 'rg' if re.search(r'\brg\b', cmd) else ''


def spelled(names, kind):
    """The words the kit prints at the end of a command for it to leave out files named `names`."""
    if kind == 'git':
        return [':(exclude,glob)**/%s' % n for n in names]
    if kind == 'grep':
        return ['--exclude=%s' % n for n in names]
    return [w for n in names for w in ('-g', '!%s' % n)]


AFTER = re.compile(
    r'((?:\s+(?:\d*|&)[<>]+&?\s*[^\s<>]+)+)\s*$'
)  # redirections that end a command: ` 2>/dev/null`, ` > out`


def untailed(words):
    """`words` without the redirections that end the command (`2>/dev/null`, `> out`, `2>&1`)."""
    while words:
        if re.fullmatch(r'(?:\d*|&)[<>]+&?[^<>\s]+', words[-1]):
            words = words[:-1]
        elif len(words) > 1 and re.fullmatch(r'(?:\d*|&)[<>]+&?', words[-2]):
            words = words[:-2]
        else:
            break
    return words


def tail_ok(cmd, names):
    """True when the command ends with the exclusion the kit prints for every one of `names`, and nothing before it
    spoils it: git has a bare `--` before it; for the others there is none, and no option waits for a value there. Any
    other form of leaving a file out is not trusted: it is the one place the kit reads an exclusion."""
    kind, words, want = reader(cmd), untailed(_words(cmd)), spelled(names, reader(cmd))
    if not (kind and names and want and len(words) > len(want)) or LITERAL.search(cmd):
        return False
    head, got = words[: -len(want)], words[-len(want) :]
    if sorted(got) != sorted(want):
        return False
    if kind == 'git':
        return '--' in head
    waits = head[-1] in TAKES[kind] or re.fullmatch(r'-[A-Za-z]*[%s]' % SHORT[kind], head[-1])
    return '--' not in head and not waits


def without(cmd, files):
    """`cmd` with all of `files` left out as `tail_ok` takes it (git: at any depth); '' if unknown, past ten files, a
    pipeline, a name the shell would read as more than a name, or a form the exclusion cannot stand at the end of."""
    names = list(dict.fromkeys(os.path.basename(f) for f in files))
    if len(names) > 10 or '|' in cmd or not all(re.fullmatch(r'[\w.@+,:=%-]+', n) for n in names):
        return ''
    if re.search(r'\$|`|\bgit\s+(?:-\S+\s+)*clone\b', cmd) or LITERAL.search(cmd):
        return ''  # a variable, a substitution, an exclusion not trusted, or a clone: no one command leaves it out
    after = AFTER.search(cmd)  # the exclusion goes before the redirections that end the command
    cmd, after = (cmd[: after.start()], after[1]) if after else (cmd, '')
    kind = reader(cmd)
    if not kind or kind != 'git' and ' -- ' in cmd + ' ':
        return ''  # after a bare `--` an option is a name: nothing printed at the end would leave a file out
    if kind != 'git' and (
        _words(cmd)[-1] in TAKES[kind] or re.fullmatch(r'-[A-Za-z]*[%s]' % SHORT[kind], _words(cmd)[-1])
    ):
        return ''  # the last word waits for a value, which the printed word would be
    cut = ' ' if ' -- ' in cmd + ' ' else ' -- . '
    return cmd + (cut if kind == 'git' else ' ') + ' '.join(shlex.quote(w) for w in spelled(names, kind)) + after


LOST = (
    'change folder once, plainly, in the same command as the read: a read after more changes of folder, a `popd`, a '
    '`cd -` or a change made inside brackets is not judged'
)


def refusal(said, named, broad, alone=True):
    """The sentence that refuses a command that reads credential files `named` or `broad`: all in one, and the one
    command that leaves them all out (it leaves out every file of those names)."""
    files, way = named + broad, '' if named or not alone else without(said, broad)
    more = ' and %d more' % (len(files) - 10) if files[10:] else ''
    head = 'this would also read %s%s (%s)' % (
        ', '.join(files[:10]),
        more,
        'credential files' if files[1:] else 'a credential file',
    )
    if way:
        return head + ': run it without them (this leaves out every file of those names): `%s`' % way
    first = '' if alone else ' (put the exclusion on the command that reads, not elsewhere in the line)'
    return head + ': leave them out%s, name the folders to search, or name the files you mean' % first


def copies(name, args, cmd):
    """The paths a copy, a clone or an `xargs cat` of a listing reads (a broad read); None for any other command."""
    pos = [a for a in args if not a.startswith('-')]
    if m := re.search(r'([^|;&]*)\|\s*xargs\b[^|;&]*\b(?:cat|head|tail|less|more|strings|base64|sed|awk|grep)\b', cmd):
        left = m[1].split()  # what feeds it: a `find` of some folders, or a listing of the tree
        if left[:1] == ['find']:
            return left[1 : next((i for i, a in enumerate(left) if a[:1] == '-'), len(left))] or ['.']
        return [a for a in left[1:] if not a.startswith('-')] if left[:1] == ['ls'] else []
    if name in ('cp', 'rsync', 'scp'):
        return pos[:-1]
    if name == 'diff' and any(a in ('-r', '--recursive') or re.fullmatch(r'-\w*r\w*', a) for a in args):
        return pos
    if name == 'git' and args[:1] == ['archive']:
        return []
    return pos[1:2] if name == 'git' and args[:1] == ['clone'] else None


RECORDS = '.factory-records'  # the owner's records, beside the project: approvals, applied rows
ABOVE = (
    "the project's own checkout, the other work areas and the owner's records are closed to an agent's reads (%s): "
    'what the task may read is in its work area'
)
HIDDEN_AT = 'this file is hidden from agents (%s is the hidden %s of the project, reached by another path)'


def _in(path, folder):
    return bool(folder) and (path == folder or path.startswith(folder.rstrip('/') + '/'))


def records_folders(ctx):
    """The folders of the run records and of the owner's records, wherever they sit: the one the runner names, the one
    under the project, the one beside the project and the one of the same name above the records and approvals folders
    the run is told of. Closed to an agent's reads and writes by any path."""
    top = os.path.realpath(ctx.get('root') or '')
    out = [ctx.get('records_dir'), os.path.join(top, '.factory', 'records') if top else '']
    out += [os.path.join(os.path.dirname(top), RECORDS)] if top else []
    for d in (ctx.get('approval_dir'), ctx.get('records_dir')):
        parts = os.path.realpath(d).split(os.sep) if d else []
        out += [os.sep.join(parts[: parts.index(RECORDS) + 1])] if RECORDS in parts else []
    return tuple(dict.fromkeys(out))


def above(target, ctx):
    """The sentence that refuses a read of `target` (a real path) that is a hidden file of the project reached by any
    other path (the owner's checkout, another work area), or anything of the project outside the agent's own work
    area, its run folder, its home and its temp folder; '' for any other path. Not judged without a work area."""
    root, work = os.path.realpath(ctx.get('root') or ''), os.path.realpath(ctx.get('worktree') or '')
    if not (target and root and work and _in(target, root)):
        return ''
    rel = os.path.relpath(target, root)
    if rel.startswith('.factory/work/'):  # another work area is the project's files again, one level down
        rel = rel.split('/', 3)[3] if rel.count('/') > 2 else '.'
    for h in ctx.get('hidden') or ():
        if rel == h or h.startswith(rel.rstrip('/') + '/') and rel != '.':
            return HIDDEN_AT % (rel, 'file' if rel == h else 'folder')
    own = [os.path.realpath(d) for d in (work, ctx.get('run_dir'), ctx.get('home'), ctx.get('tmpdir')) if d]
    if work != root and not any(
        _in(target, d) for d in own if not _in(root, d) or d == work
    ):  # (not a folder above it)
        return ABOVE % (os.path.relpath(target, root).replace('.', 'the project folder', target == root))
    return ''


QUIET = frozenset('echo printf true false pwd sleep date cd pushd popd'.split())  # programs that take no file path
GIT_OWN = (
    "this changes the owner's shared git folder (a branch, a remote, a tag, a setting, the reflog or another work "
    'area): an agent works on its own branch only'
)
GIT_KEYS = re.compile(r'(?:remote|branch|core|url|credential|http)\.', re.I)
GIT_READ = frozenset('--get --get-all --get-regexp --get-urlmatch -l --list --show-origin --show-scope'.split())
GIT_WRITE = frozenset('--unset --unset-all --add --replace-all --rename-section --remove-section -e --edit'.split())


def unknown_reader(argv, cwd, ctx):
    """The sentence that refuses a command, whatever it is, for an argument that names a path the agent may not read
    (the checkout above the work area, another work area, the owner's records, a hidden file): the word itself, what
    follows `=` (`if=`, `--file=`), `@` and `file://`, from the folder the shell is in. A word built when the command
    runs is judged by the rules for those. '' when none does."""
    args, skip = argv[1:], script_words(argv)
    for a in args:
        for w in {a, a.partition('=')[2], re.sub(r'^(?:file://|@)', '', a)} - {''} - skip:
            if '$' in w or '`' in w or any(c.isspace() for c in w) or ('://' in w and not w.startswith('file://')):
                continue
            target = os.path.realpath(os.path.join(cwd, os.path.expanduser(w.removeprefix('file://'))))
            if (
                above(target, ctx)
                or any(_in(target, os.path.realpath(d)) for d in records_folders(ctx) if d)
                or (ctx.get('hidden') and hiding.is_list(target))
            ):
                return ABOVE % w
    return ''


def shared(sub, rest, ctx):
    """The sentence that refuses a git command that changes what the owner's checkout shares with the work area (the
    git folder: branches, remotes, tags, settings, the reflog, the other work areas), or ''. Reads stay."""
    pos, flags = [a for a in rest if not a.startswith('-')], {a for a in rest if a.startswith('-')}
    bad = (
        sub == 'branch'
        and flags & {'-m', '-M', '-d', '-D', '-c', '-C', '-f', '--move', '--delete', '--copy', '--force'}
        and any(p != ctx.get('branch') for p in pos)
        or sub == 'remote'
        and pos[:1]
        and pos[0] in 'add set-url remove rm rename set-head set-branches'.split()
        or sub == 'config'
        and not flags & GIT_READ
        and GIT_KEYS.match(pos[0] if pos else '')
        and not gitshared.PLAIN.match(pos[0])  # a setting of no program, no path and no remote is a habit form
        and (len(pos) > 1 or flags & GIT_WRITE)
        or sub == 'symbolic-ref'
        and (len(pos) > 1 or flags & {'-d', '--delete'})
        or sub == 'reflog'
        and pos[:1] in (['expire'], ['delete'])
        or sub in ('gc', 'prune')
        and (sub == 'prune' or any(a.startswith('--prune') for a in rest))
        or sub == 'tag'
        and flags & {'-d', '--delete', '-f', '--force'}
        or sub == 'worktree'
        and pos[:1]
        and pos[0] in 'add remove move prune lock unlock repair'.split()
    )
    return GIT_OWN if bad or shadows(sub, rest, pos, flags, ctx) else ''


def shadows(sub, rest, pos, flags, ctx):
    """The ref names a git command creates or writes (a branch or tag, a refspec's destination, `update-ref`), judged:
    one under `refs/remotes`, or one that begins with a remote's name (`origin/main`), is refused whatever the
    namespace, because git resolves a local `origin/main` before the remote's own."""
    new = []
    if sub in ('branch', 'tag') and not flags & {'-l', '--list', '-d', '-D', '--delete', '--show-current', '-v'}:
        new = pos[:1] if sub == 'tag' else pos
    elif sub in ('checkout', 'switch', 'worktree'):
        new = [rest[i + 1] for i, a in enumerate(rest[:-1]) if a in ('-b', '-B', '-c', '-C', '--orphan', '--create')]
    elif sub == 'update-ref' and '-d' not in flags:
        new = pos[:1]
    elif sub in ('push', 'fetch') and pos[:1] == ['.']:
        new = [w.rpartition(':')[2].lstrip('+') for w in pos[1:]]
    if not new:
        return False
    from sfk.common import run

    remotes = {'origin', 'upstream'} | set(run(['git', '-C', ctx.get('root') or '.', 'remote']).stdout.split())
    for name in new:
        bare = re.sub(r'^(?:refs/)?(?:heads/|tags/)?', '', name)
        if (
            bare.startswith('remotes/')
            or name.startswith('refs/remotes/')
            or bare.partition('/')[0] in remotes
            and '/' in bare
        ):
            return True
    return False


PROGRAM = {  # the programs that take a script of their own in a word, and the options whose word is that script
    'awk gawk mawk nawk': ('-e --source', '-F -v -f --file --assign --field-separator'),
    'sed gsed': ('-e --expression', '-f --file -i -l'),
    'jq': ('', '--arg --argjson --slurpfile --rawfile -f --from-file --indent'),
    'yq': ('-e --expression', '-f --from-file'),
    'perl': ('-e -E', '-I -M -m'),
    'ruby': ('-e', '-r -I'),
    'python python3': ('-c', '-m -W -X'),
    'node nodejs': ('-e -p --eval --print', '-r --require --import'),
}


def script_words(argv):
    """The words of a command that are a program's own script and no path (`awk '{print $1}'`, `jq .a.b`, `sed -n
    '/a/p'`, `perl -e CODE`): the word after an option that names the script (`-e`), else the first word that is no
    option's value (awk, sed, jq without `-f`). The guard does not read them as names, patterns or variables; the FILE
    words of the same programs are judged as ever."""
    name = os.path.basename(argv[0]).lower()
    spec = next((v for k, v in PROGRAM.items() if name in k.split()), None)
    if not spec:
        return set()
    own, valued = (set(x.split()) for x in spec)
    out, skip, args = set(), False, argv[1:]
    for i, a in enumerate(args):
        if skip:
            skip = False
        elif a in own and i + 1 < len(args):
            out.add(args[i + 1])
            skip = True
        elif a in valued:
            skip = True
        elif a[:1] != '-':  # the first plain word is the script unless an option has already named one
            if not out and name not in ('perl', 'ruby', 'python', 'python3', 'node', 'nodejs'):
                out.add(a)
            break
    return out


MADE = re.compile(r'(?:^|[;&|]\s*)(\w+)=(?:\$\(\s*mktemp\b([^)]*)\)|`\s*mktemp\b([^`]*)`)')
PLAIN_ASSIGN = re.compile(
    r"""(?:^|[;&|]\s*)(\w+)=(['"]?)([\w./@%+=:,-]+)\2(?=\s*(?:;|&&|\|\||$))"""
)  # `NAME=a/plain/word` as a command of its own
GLOBALS = (  # what stands for the work area in any line
    r'\$\(\s*pwd\s*\)',
    r'`\s*pwd\s*`',
    r'\$\{PWD\}',
    r'\$PWD\b',
    r'\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)',
)
SUM = re.compile(r'\$\(\(([\w\s+\-*/%<>=!&|^~()]*)\)\)')  # `$((1+1))`: a number, no name


def known_words(cmd, ctx, cwd):
    """`cmd` with what the guard knows put in: `$PWD`, `$(pwd)` and `$(git rev-parse --show-toplevel)` are the work
    area, `$HOME/` is the run's own home, and `$((1+1))` is a number."""
    cmd = SUM.sub('0', cmd)
    area, home = ctx.get('worktree') or cwd, ctx.get('home') or ''
    undo = re.search(r'\bgit\b[^;&|\n]*\b(?:checkout|restore|reset|switch|clean|stash|worktree|sparse-checkout)\b', cmd)
    if re.fullmatch(r'[\w./-]+', area or '') and not undo:  # a git command that writes the tree keeps a built word
        for pat in GLOBALS:
            cmd = re.sub(pat + '(?=:)', '.', re.sub(pat + '(?!:)', area, cmd))  # `-v $PWD:/w`: a volume spec, `.`
    if re.fullmatch(r'[\w./-]+', area or '') and not undo:
        cmd = re.sub(r'(?<![\w$~])~\+(?=/|\s|$)', area, cmd)  # `~+` is the folder the shell is in, as `$PWD` is
    if re.fullmatch(r'[\w./-]+', home):
        cmd = re.sub(r'\$\{HOME\}(?=/)|\$HOME(?=/)', home, cmd)
    return cmd


def binds(name, cmd):
    """How many times the line gives `name` a value or takes it away: an assignment (also as a command's prefix or after
    `export`), `+=`, `unset`, `read`, `for`, `printf -v`, `declare`, `local`, `getopts`, `mapfile`."""
    n = re.escape(name)
    return (
        len(re.findall(r'(?<![\w$])%s\+?=' % n, cmd))
        + len(
            re.findall(
                r'\b(?:unset|read|getopts|mapfile|readarray|local|declare|typeset|readonly)\b[^;&|\n]*\b%s\b' % n, cmd
            )
        )
        + len(re.findall(r'\bfor\s+%s\s+in\b|\bprintf\s+-v\s+%s\b' % (n, n), cmd))
    )


def top_level(cmd, at):
    """True when the text before `at` has no open parenthesis or brace (a subshell or a group)."""
    before = cmd[:at]
    return before.count('(') <= before.count(')') and before.count('{') <= before.count('}')


TMPDIR_SET = re.compile(r'(?<![\w$])TMPDIR=(["\']?)([^\s"\';&|)]*)\1')


def temp_values(cmd):
    """The folders a line tells `mktemp` to make its folder in (`TMPDIR=x mktemp -d`, in a substitution or not)."""
    return [m.group(2) for m in TMPDIR_SET.finditer(cmd)] if re.search(r'\bmktemp\b', cmd) else []


def temp_problem(cmd, ctx):
    """The sentence that refuses a `TMPDIR=` that moves where `mktemp` makes its folder out of the temp folder (named
    as it is spelt or through its links: a Mac's `/tmp` is `/private/tmp`)."""
    raw = ctx.get('tmpdir') or '/tmp'
    bases = {os.path.normpath(raw), os.path.realpath(raw)}
    for v in temp_values(cmd):
        mine = {os.path.normpath(v), os.path.realpath(v)}
        if not any(os.path.isabs(m) and any(m == b or m.startswith(b + '/') for b in bases) for m in mine):
            return 'mktemp is told to make its folder outside the temp folder (%s)' % v[:40]
    return ''


def temp_lines(cmd):
    """The `NAME=$(mktemp ...)` assignments of a command line, as the text that stands before
    a body (a trap string) judged alone, so that the body sees the same names."""
    return ''.join(m.group(0).lstrip(';&| ') + '; ' for m in MADE.finditer(cmd))


def temp_names(cmd, ctx):
    """{NAME: the path it holds} for each name the line gives a value exactly once, at the top level of the line: a
    `NAME=$(mktemp ...)` (a path in the temp folder; a template with a folder in it is not one) or `NAME=a/plain/word`.
    So `rm -rf "$tmp"`, `> "$tmp/x"` and `ls "$x"` in the same line are judged as the paths they are. Any other name
    stays a word built at run time; so does one assigned twice, in a subshell, a group or after `unset`."""
    base, out = ctx.get('tmpdir') or '/tmp', {}
    for m in MADE.finditer(cmd):
        if '/' not in (m.group(2) or m.group(3) or '') and binds(m.group(1), cmd) == 1 and top_level(cmd, m.start()):
            out[m.group(1)] = os.path.join(base, 'mktemp-' + m.group(1))
    for m in PLAIN_ASSIGN.finditer(cmd):
        if m.group(1) not in out and binds(m.group(1), cmd) == 1 and top_level(cmd, m.start()):
            out[m.group(1)] = m.group(3)
    return out


def leaves(word, made):
    """The name of the temp folder a path in `word` climbs out of (`$tmp/..`), or ''."""
    for name, path in made.items():
        if not path.startswith('/'):
            continue
        for m in re.finditer(r'\$\{%s\}|\$%s\b' % (name, name), word):
            tail = word[m.start() :]
            full = os.path.normpath(re.sub(r'\$\{%s\}|\$%s\b' % (name, name), path, re.split(r'[\s;&|)"\']', tail)[0]))
            if full != path and not full.startswith(path + '/'):
                return name
    return ''


FOR = re.compile(
    r'\bfor\s+(\w+)\s+in\s+((?:[\w./@%+=:,*?\[\]-]+\s+)*[\w./@%+=:,*?\[\]-]+)\s*;'
)  # plain words or patterns


def loop_values(cmd):
    """{NAME: the plain words of its list} for each `for NAME in a b c;` of the line whose list is only plain words."""
    return {m.group(1): m.group(2).split()[:8] for m in FOR.finditer(cmd)}


def variants(words, loops):
    """The command `words` once for each plain word a loop variable in it stands for (the words in its place): a
    command that holds no loop variable is itself."""
    names = [n for n in loops if any(re.search(r'\$\{%s\}|\$%s\b' % (n, n), w) for w in words)]
    if not names:
        return [words]
    return [[fill(w, {names[0]: v}) for w in words] for v in loops[names[0]]]


def fill(word, made):
    """`word` with each `$NAME` and `${NAME}` of `made` put in."""
    for name, path in made.items():
        word = re.sub(r'\$\{%s\}|\$%s\b' % (name, name), path, word)
    return word


THEN = r'[^|;&)`]*(?:\)|`)'  # a lister alone: no pipe, no list after it (a filter makes it a built word)
LISTER = re.compile(r'(?:\$\(|`)\s*(?:git\s+ls-files|ls|find|rg\s+--files|fd)\b' + THEN)
LOOP = re.compile(r'\bfor\s+(\w+)\s+in\s+(?:\$\(|`)\s*(?:git\s+ls-files|ls|find|rg\s+--files|fd)\b' + THEN)
LISTED = re.compile(r'(?:git\s+ls-files|\bls|\bfind|rg\s+--files|\bfd)\b[^|;&]*\|\s*xargs\b')
BUILT_SAY = (
    'a name built when the command runs (%s) is not judged: write the name out, or list the files with a command '
    'that names them'
)


def words_of(argv, cmd):
    """The words of a command as the guard judges them: a lister's output (a substitution or backticks of
    `git ls-files`, `ls`, `find`, a loop variable over one) stands for every file, `*`; `xargs` over a listing, same."""
    bound = {'$' + n for n in LOOP.findall(cmd)} | {'${%s}' % n for n in LOOP.findall(cmd)}
    out, inside = [], False
    for w in argv[1:]:
        if inside:  # the rest of a backtick group: its words are the lister's, not names
            inside = not w.endswith('`')
        elif LISTER.search(cmd) and (w in ('$', '`') or w[:1] == '`' or w in bound):
            out.append('*')
            inside = w[:1] == '`' and len(w) > 1 and not w.endswith('`')
        else:
            out.append(w)
    return out + ['*'] * bool(os.path.basename(argv[0]) == 'xargs' and LISTED.search(cmd))


XARGS_VALUED = '-a --arg-file -I -n --max-args -L --max-lines -P --max-procs -s --max-chars -E -d --delimiter'.split()
LISTER_FEED = re.compile(r'<\(\s*(?:git\s+ls-files|ls|find|rg\s+--files|fd)\b')
FEED_SAY = (
    'the names %s is given are read from a file or a list the line does not spell out (%s): name the files, or list '
    'them with a command that names them (`ls`, `git ls-files`)'
)


def xargs_feed(args, cmd, readers):
    """('list' | 'file' | '', the reader): what feeds an `xargs` that runs one of `readers`: 'list' when a lister does
    (`< <(ls -a)`, `-a <(find .)`: a broad read of the tree), 'file' when a file or another command does (`< list.txt`,
    `-a list.txt`: names no one can see here), '' when it is fed by a pipe (judged elsewhere) or runs no reader."""
    prog, skip = '', False
    for a in args:
        if skip:
            skip = False
        elif a in XARGS_VALUED:
            skip = True
        elif not a.startswith('-'):
            prog = os.path.basename(a)
            break
    if prog not in readers:
        return '', prog
    seg = re.split(r'\|(?!\|)|;|&&|\n', cmd[cmd.find('xargs') :])[0] if 'xargs' in cmd else ''
    seg += cmd[cmd.find('xargs') :].split(')')[0] if '<(' in cmd[cmd.find('xargs') :] else ''  # a `<(a | b)` feed
    if m := re.search(r'(?:-a\s*|--arg-file[=\s]\s*|<\s*)(<\([^)]*\)?|[^\s<;&|]+)', seg):
        feed = m.group(1)
        if feed.startswith('<('):
            return ('list' if LISTER_FEED.match(feed) else 'file'), prog
        return ('' if feed == '/dev/null' else 'file'), prog
    return '', prog


def stands_for_a_list(word, cmd):
    """True when `word` (a `$`, a backtick word or a loop variable) is a lister's output, judged as a broad read."""
    return words_of(['x', word], cmd)[0] == '*' or bool(LISTER.search(cmd) and '`' in word)  # in a lister's backticks
