"""Privacy and secret scan. Secrets (tokens, keys) go to gitleaks when it is installed: config `secret_scanner`
"auto" (default), "gitleaks" (required: missing refuses) or "builtin" (fallback patterns for common key types).
Privacy leaks, which secret scanners do not look for, are checked here: home-folder paths, private host names and
addresses, session ids, e-mail addresses, and names from the untracked terms file plus the local git author name.
Evidence pointing at one machine (a local or temporary path, a file:// link) is refused in PR bodies and in added
prose files: nobody else can open it, so evidence is a repo file at a commit or a GitHub check, never a local file.
A scan that cannot read its input refuses; it never reports a clean result for it."""

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

import secretshapes
from chatstart import namefold
from hostos import safeopen, textio

from .common import GENERATED_DIRS, FactoryError, generated_or_copied, identities, load_config, run, safe_git

PATTERNS = [
    ('path', re.compile(r'/(?:Users|home|Volumes)/[A-Za-z0-9._-]+')),
    ('path', re.compile(r'[A-Za-z]:\\\\?Users\\\\?[A-Za-z0-9._-]+')),
    ('host', re.compile(r'\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:local|lan|internal|localdomain)\b')),
    ('host', re.compile(r'\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b')),
    ('session', re.compile(r'\blocal_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b')),
    (
        'email',
        re.compile(
            r'\b[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com\b)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b'
        ),
    ),
]
# a name that says a value is a secret: an own word or the end of a longer name (`db_password`, `PGPASSWORD`,
# `x-auth-token`). Names that need a digit in the value, and the ones whose value may be a passphrase of twelve
# characters or more with none
_PREFIX = r'(?<![A-Za-z0-9])(?:[A-Za-z0-9]+[_.-])*'
_NAME_LONG = _PREFIX + r'(?:[A-Za-z]*(?:password|passwd)|pwd|secret|client[_-]?secret)'
_NAME_DIGIT = (
    _PREFIX
    + r'(?:[A-Za-z]*(?:password|passwd)|pwd|pass|secret(?:[_-]?key)?|private[_-]?key|api[_-]?key|apikey'
    + r'|access[_-]?token|auth[_-]?token|token|client[_-]?secret)'
)
BUILTIN_SECRETS = [
    # GitHub (classic, OAuth, app, user-to-server, refresh, fine-grained), Anthropic, OpenAI project keys, AWS key ids
    re.compile(r'\b(?:gh[pousr]_|github_pat_|sk-ant-|sk-proj-|(?:AKIA|ASIA)(?=[A-Z0-9]{16}\b))[A-Za-z0-9_-]{16,}'),
    # Stripe live secret and restricted keys
    re.compile(r'\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b'),
    # AWS secret access key next to its name
    re.compile(r'(?i)aws.{0,20}secret.{0,20}[:=]\s*["\']?[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])'),
    # Slack tokens
    re.compile(r'\bxox[abprs]-[A-Za-z0-9-]{10,}'),
    re.compile(r'(?i)\bpassword\s*[:=]\s*\S{4,}'),
    # a PyPI token, and the credential of an Authorization header (Basic, Token or Bearer with a digit in it)
    re.compile(r'\bpypi-[A-Za-z0-9_-]{50,}'),
    re.compile(r'(?i)\bAuthorization["\']?\s*[:=]\s*["\']?(?:Basic|Token|Bearer)\s+(?=[\w.~+/=-]*\d)[\w.~+/=-]{16,}'),
    # a Google cloud API key
    re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b'),
    # a signed web token: three dot-separated parts, the first two beginning as a header and a payload do
    re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}'),
    # a secret held in a quoted field or assignment: a password, secret, key or token named, then a literal value (JSON
    # or code). Not a value read from elsewhere, not empty, not a placeholder (`<...>`, `${...}`, `{...}`, `%s`, x's),
    # not a name in capitals. A key or token needs a digit in it; a password or secret may be a passphrase of twelve
    # characters or more with none
    re.compile(
        r'(?i:["\']?' + _NAME_DIGIT + r'["\']?)\s*[:=]\s*["\']'
        r'(?![<${%])(?!x+["\'])(?![A-Z0-9_-]+["\'])(?=[^"\'\s]*\d)[^"\'\s]{8,}["\']'
    ),
    re.compile(
        r'(?i:["\']?' + _NAME_LONG + r'["\']?)\s*[:=]\s*["\']'
        r'(?![<${%])(?!x+["\'])(?![A-Z0-9_-]+["\'])[^"\'\s]{12,}["\']'
    ),
    # the same names with no quotes round the value (an environment line, an ini or yaml line): a literal of eight or
    # more characters with a digit in it, not a call, not a reference, not a placeholder
    re.compile(
        r'(?i:' + _NAME_DIGIT + r')[ \t]*[:=][ \t]*(?![<${%(\'"])(?![A-Z0-9_-]+(?![A-Za-z0-9_/+.@#^&*~!-]))'
        r'(?=[A-Za-z0-9/+_.@#^&*~!-]*\d)[A-Za-z0-9/+_.@#^&*~!-]{8,}(?![A-Za-z0-9(])'
    ),
]
# a reference to a file on one machine: home folders, temp folders, ~/, file:// links and Windows drive paths.
# Not preceded by a word character, so URL paths like https://host/x/tmp/y do not match.
LOCAL_REF = re.compile(
    r'file://[^\s)`\'"<>\]]+'
    r'|(?<![\w.~/-])~/[^\s)`\'"<>\]]+'
    r'|(?<![\w.~/-])/(?:tmp|var/tmp|private/tmp|private/var|var/folders|Users|home|Volumes)/[^\s)`\'"<>\]]+'
    r'|(?<![\w])[A-Za-z]:[\\/][^\s)`\'"<>\]]+'
)
PROSE = ('.md', '.markdown', '.rst', '.txt')  # added lines of these files may not cite local evidence
PROSE_SPECS = [':(icase,glob)**/*' + x for x in PROSE]
LOCAL_RULE = 'evidence must be a repo file at a commit or a GitHub check, not a file on one machine'
SKIP_DIRS = {'.git', '__pycache__', 'node_modules', '.venv', '.ruff_cache', '.factory'}
TERMS_FILE = '.factory/local-leak-terms.txt'


def listed_terms(root='.'):
    """The private names written in the untracked terms file of a folder."""
    return namefold.parse(namefold.text(root, TERMS_FILE))[0]


def terms(root='.'):
    out = listed_terms(root)
    if os.environ.get('FACTORY_SCAN_NO_LOCAL') != '1':
        dropped = namefold.parse(namefold.text(root, TERMS_FILE))[1]  # what the owner settled as no private name
        out += [n for n in namefold.computer() if namefold.fold(n).strip() not in dropped]
    out += [t for t in os.environ.get('FACTORY_LEAK_TERMS', '').split(',') if t]
    return sorted(set(out))


def engine(cfg=None, owner=False):
    try:
        want = (cfg or load_config()).get('secret_scanner', 'auto')
    except FactoryError:
        if not owner:  # a gate's scan never goes on without the settings it was set by
            raise
        want = 'auto'  # the owner's own scan needs none: the tool found chooses
    found = shutil.which('gitleaks')
    if want == 'gitleaks' and not found:
        raise FactoryError('secret_scanner is "gitleaks" but gitleaks is not installed: nothing was scanned')
    return 'gitleaks' if found and want != 'builtin' else 'builtin'


def gitleaks(path):
    """{file: [rule ids]} from `gitleaks detect --no-git` over a file or folder. Fails closed."""
    with tempfile.TemporaryDirectory() as d:
        rep = Path(d) / 'r.json'
        r = run(
            [
                'gitleaks',
                'detect',
                '--no-git',
                '--no-banner',
                '--source',
                str(path),
                '--report-format',
                'json',
                '--report-path',
                str(rep),
                '--exit-code',
                '0',
            ]
        )
        if r.returncode != 0 or not rep.exists():
            raise FactoryError('gitleaks failed on %s: %s' % (path, (r.stderr or r.stdout).strip()[:200]))
        try:
            rows = json.loads(rep.read_text(encoding='utf-8') or '[]') or []
        except ValueError:
            raise FactoryError('gitleaks wrote an unreadable report') from None
    out = {}
    for row in rows:
        out.setdefault(str(Path(row.get('File') or path).resolve()), []).append(row.get('RuleID') or 'secret')
    return out


def scan_text(text, names, eng):
    hits = [(k, m.group(0)) for k, rx in PATTERNS for m in rx.finditer(text)]
    hits += [('name', n) for n in namefold.found(text, names)]  # one fold for list and text, one boundary rule
    if eng == 'builtin':
        taken = secretshapes.spans(text, BUILTIN_SECRETS)  # a key block whole, the shapes beyond these patterns
        hits += [('secret', text[a:b]) for a, b in taken]
        taken = list(taken)  # two patterns that read the same stretch of text are one finding
        for rx in BUILTIN_SECRETS:
            for m in rx.finditer(text):
                if not any(m.start() < b and a < m.end() for a, b in taken):
                    taken.append(m.span())
                    hits.append(('secret', m.group(0)))
    elif eng == 'gitleaks':
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'text'
            textio.write_text(f, text)
            hits += [('secret', rule) for rules in gitleaks(f).values() for rule in rules]
    return hits


SECRET_WITHHELD = '(withheld: looks like a secret)'


def withhold(value, skip=('content',), keep=()):
    """`value` (text, or a body of lists and dicts) with every stretch that looks like a secret replaced by
    SECRET_WITHHELD, the rest kept as it was. The one function every text that leaves the kit for GitHub passes
    (github.GitHub.api and the relay's gh calls); `skip` names the keys that hold a file's own text, which the scan
    of the diff judges; `keep` names the kinds of find that stay (a path, a host: the record of a run needs them)."""
    if isinstance(value, str):
        for kind, found in scan_text(value, [], 'builtin'):
            value = value.replace(found, found if kind in keep else SECRET_WITHHELD)
        return value
    if isinstance(value, list):
        return [withhold(x, skip, keep) for x in value]
    if isinstance(value, dict):
        return {
            withhold(k, (), keep) if isinstance(k, str) else k: v if k in skip else withhold(v, skip, keep)
            for k, v in value.items()
        }
    return value


def files(root, unread=None):
    """Every file under `root`; a folder that cannot be entered is added to `unread` instead of being skipped unseen."""
    root = Path(root)
    if not root.is_dir():
        return [root]  # a file, or a pipe or a device that was named: pieces() says which
    out = []
    for dirpath, dirs, names in os.walk(str(root), onerror=lambda e: unread is None or unread.append(e.filename)):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        out += [Path(dirpath) / n for n in names]
    return sorted(out)


class ScanStopped(FactoryError):
    """The scan was stopped (Ctrl-C) after `done` of `total` files; `found` is what it had, and `--resume` goes on."""

    def __init__(self, found, done, total):
        super().__init__('stopped after %d of %d files; run it again with --resume to go on' % (done, total))
        self.found, self.done, self.total = found, done, total


def pieces(path, skip_binary=False, binary=None):
    """The text of a file a megabyte at a time, each beginning with the end of the one before; none for a binary file
    when `skip_binary` (only a whole-tree scan skips: a file named to a guard is always read), which is added to
    `binary`. A file that starts with a UTF-16 mark is text, and is read as such."""
    with os.fdopen(safeopen.open_file(path, follow=True), 'rb') as f:  # opening a pipe must not wait for a writer
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):  # the one opened, not one that took its place
            raise OSError('not a regular file (a pipe, a device or a socket): not read')
        block, tail, enc = f.read(1 << 20), b'', 'utf-8'
        if block[:2] in (b'\xff\xfe', b'\xfe\xff'):
            enc, block = ('utf-16-le' if block[:2] == b'\xff\xfe' else 'utf-16-be'), block[2:]
        elif skip_binary and b'\0' in block[:4096]:
            binary is None or binary.append(str(path))
            return
        while block:
            yield (tail + block).decode(enc, errors='replace')
            tail, block = block[-256:], f.read(1 << 20)


def scan_paths(paths, root='.', names=None, progress=None, resume=False, tree=False, unread=None, owner=False):
    """{file: hits}. Every file is read. With `tree` (the whole-tree scan the owner starts, never a scan that guards
    something going out) byte-identical copies, generated folders and binary files are left out (and said so), a
    progress line says how far it is, and what it has found is kept, as kinds and lengths only, in
    .factory/scan-state.json: a stopped scan reports it and `resume` goes on after the last file done."""
    names = terms(root) if names is None else names
    eng, found, skipped, last_done, binary = engine(owner=owner), {}, [], '', []
    unread = [] if unread is None else unread  # what could not be read (a caller that passes a list is told)
    state = Path(root) / '.factory' / 'scan-state.json'
    key = [str(p) for p in paths]
    try:
        old = json.loads(state.read_text(encoding='utf-8')) if resume else {}
    except (OSError, ValueError):
        old = {}
    if old.get('paths') == key:
        last_done = old['last']
        found = {k: [(kind, '*' * n) for kind, n in v] for k, v in old['found'].items()}
        for kept_list, now_list in (
            (old.get('unread'), unread),
            (old.get('binary'), binary),
        ):  # what the earlier part left
            now_list += [x for x in kept_list or [] if x not in now_list]
    todo = []
    for p in paths:
        if not Path(p).exists():
            raise FactoryError('%s does not exist: nothing was scanned' % p)
        every = files(p, unread)
        ident = identities(every) if tree and Path(p).is_dir() else {}
        copies = {  # a lock file, or a file that only says it is generated, is still read: a comment hides nothing
            k: why
            for k, why in generated_or_copied({str(Path(f).relative_to(p)): i for f, i in ident.items()}).items()
            if why != 'data'
        }  # not the folders above
        skipped += [(why, k) for k, why in copies.items()]
        secret = gitleaks(p) if eng == 'gitleaks' else {}
        todo += [(f, secret, bool(ident)) for f in every if str(Path(f).relative_to(p)) not in copies]
    done = [str(f) for f, _, _ in todo].index(last_done) + 1 if last_done in [str(f) for f, _, _ in todo] else 0

    def keep():
        state.parent.mkdir(exist_ok=True)
        kept = {k: [[kind, len(v)] for kind, v in hits] for k, hits in found.items()}
        last_file = str(todo[done - 1][0]) if done else ''
        textio.write_text(
            state, json.dumps({'paths': key, 'last': last_file, 'found': kept, 'unread': unread, 'binary': binary})
        )

    last = time.monotonic()

    def tick(at, name=''):  # a line and the state every few seconds, also inside one large file
        nonlocal last
        if tree and time.monotonic() - last > 5:
            last = time.monotonic()
            keep()
            progress and progress(
                'scan: %d of %d files, %d with hits so far%s' % (at, len(todo), len(found), name and ' (in %s)' % name)
            )

    try:
        for i, (f, secret, walked) in enumerate(todo[done:], done):
            try:
                hits = []
                for text in pieces(f, skip_binary=tree and walked, binary=binary):
                    hits += scan_text(text, names, 'builtin' if eng == 'builtin' else 'none')
                    tick(done, str(f))
            except OSError as e:
                if not tree:  # a scan that guards something going out never passes what it could not read
                    raise FactoryError('cannot read %s: %s' % (f, e)) from None
                unread.append(str(f))  # the owner's whole-tree scan goes on and says which it could not read
                hits = []
            hits = list(dict.fromkeys(hits + [('secret', r) for r in secret.get(str(Path(f).resolve()), [])]))
            if hits:
                found[str(f)] = hits
            done = i + 1
            tick(done)
    except KeyboardInterrupt:
        tree and keep()
        raise ScanStopped(found, done, len(todo)) from None
    tree and state.unlink(missing_ok=True)  # only a whole-tree scan has a place to go on from
    if binary and progress:
        progress(
            'scan: %d binary files were not read: %s'
            % (len(binary), ', '.join(binary[:5]) + (', ...' if len(binary) > 5 else ''))
        )
    if unread and progress:
        progress(
            'scan: %d paths could not be read (a link to nowhere, no permission, not a regular file) '
            'and were not scanned: %s' % (len(unread), ', '.join(unread[:5]) + (', ...' if len(unread) > 5 else ''))
        )
    if skipped and progress:
        gen = {w for why, k in skipped if why == 'generated' for w in k.split('/')[:-1] if w in GENERATED_DIRS}
        progress(
            'scan: %d byte-for-byte copies and %d generated files (%s) were not read'
            % (
                sum(why == 'copy' for why, _ in skipped),
                sum(why == 'generated' for why, _ in skipped),
                ', '.join(sorted(gen)) or 'by name',
            )
        )
    return found


HISTORY_LINE = 64 << 20  # the longest line of git's output the scan reads: a longer one is refused, not read whole
HISTORY_CHUNK = 4 << 20  # the most added text of one commit held at once, whatever the commit's size


def drained(sha, lines, names):
    return [(sha[:12], k, v) for k, v in scan_text('\n'.join(lines), names, 'builtin')]


def stream(g, start, limit, tick, over):
    """The lines git writes, as they come; at the time limit git is stopped, and `tick` is called every few seconds. A
    line over HISTORY_LINE stops git too and is noted in `over`: it is never read whole, and never passed as clean."""
    last = time.monotonic()
    while ln := g.stdout.readline(HISTORY_LINE + 1):
        now = time.monotonic()
        if now - start > limit or len(ln) > HISTORY_LINE:
            over += [1] * (len(ln) > HISTORY_LINE)
            g.kill()
            return
        if now - last > 5:
            last = now
            tick()
        yield ln.decode(errors='replace').rstrip('\n')


def scan_history(root='.', limit=1000, minutes=10, progress=None):
    """(hits, commits looked at, why it stopped early or ''): what the last `limit` commits added, scanned with the
    built-in patterns, as (commit, kind, value); fifty commits to a read of git, and it stops at the time limit. The
    patch is read as a stream and scanned HISTORY_CHUNK of added text at a time: a huge commit is never held whole."""
    names, hits, looked, why, start = terms(root), [], 0, '', time.monotonic()
    while looked < limit and not why:
        cmd = [
            'git',
            '-C',
            str(root),
            'log',
            '-p',
            '-U0',
            '--no-color',
            '--no-ext-diff',
            '--no-textconv',
            '--text',
            '--format=commit %H',
        ]
        cmd += ['--skip', str(looked), '-n', str(min(50, limit - looked))]
        batch, cur, buf, size, over = 0, '', [], 0, []
        argv, env = safe_git(cmd)
        with subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env
        ) as g:
            # git is read as it writes, so the time limit holds inside one huge commit and the scan keeps no patch
            lines = stream(
                g,
                start,
                minutes * 60,
                lambda n=looked: progress and progress('history: still reading git (%d commits so far)' % n),
                over,
            )
            for sha, text in added_iter(lines, commits=True):
                batch += text is None
                if text is not None:
                    if sha != cur or size > HISTORY_CHUNK:  # the next commit, or a piece of this one that is big enough
                        hits.extend(drained(cur, buf, names))
                        cur, buf, size = sha, [], 0
                    buf.append(text)
                    size += len(text) + 1
            if over:
                why = 'could not scan: a line is over %d megabytes, so the history is refused' % (HISTORY_LINE >> 20)
            elif time.monotonic() - start > minutes * 60:
                why = 'stopped at the time limit of %d minutes' % minutes
        hits.extend(drained(cur, buf, names))
        looked += batch
        if not batch:
            break
        progress and progress('history: %d commit(s) read, %d hit(s) so far' % (looked, len(hits)))
        if time.monotonic() - start > minutes * 60:
            why = why or 'stopped at the time limit of %d minutes' % minutes
    return hits, looked, why


def local_refs(text):
    """Every reference in `text` to a file that exists only on one machine, in order, without duplicates."""
    out = []
    for m in LOCAL_REF.finditer(text or ''):  # hidden comments too: a body cannot hide what it cites
        if m.group(0) not in out:
            out.append(m.group(0))
    return out


def added_iter(lines, commits=False):
    """(commit, added text) for each line a unified diff adds, one line at a time. A line is read as a file header only
    outside a hunk, so added text that looks like a header (`++ x` shows as `+++ x`) is still an added line. With
    `commits` (a `git log -p --format=commit %H` stream) a commit header gives (sha, None) and starts the next one."""
    sha, left = None, 0  # left: lines still to read in the current hunk
    for ln in lines:
        if left > 0:
            if ln.startswith('+'):
                yield sha, ln[1:]
                left -= 1
            elif not ln.startswith('-') and not ln.startswith('\\'):
                left -= 1  # a context line (none with -U0, kept for safety)
            continue
        c = re.fullmatch(r'commit ([0-9a-f]{40})', ln) if commits else None
        if c:
            sha = c.group(1)
            yield sha, None
            continue
        m = re.match(r'@@ -\d+(?:,\d+)? \+\d+(?:,(\d+))? @@', ln)
        if m:
            left = int(m.group(1)) if m.group(1) is not None else 1


def added_lines(diff):
    """The lines a unified diff adds (split on newlines only: a form feed inside a line must not end it)."""
    return [text for _, text in added_iter(diff.split('\n'))]


def verdict(found, history_hits, stopped, unread):
    """The exit code of a scan: 1 for a hit or a stop, 2 for no hits but not all scanned, else 0."""
    return 1 if found or history_hits or stopped else 2 if unread else 0


def scan_diff(base, head, root='.', every=False, owner=False):
    """Scan only the lines a change adds. Returns ('empty'|'scanned', hits); refuses when git cannot diff. In prose
    files (PROSE, chosen by git pathspec so no file name is parsed) a reference to a local file is a hit of kind
    'local'. With `every`, each commit between the two is read on its own, so a secret one commit added and the next
    removed is still a hit (the net difference of the two is empty)."""
    cmd = [
        'git',
        '-C',
        str(root),
        'diff',
        '--no-color',
        '--no-ext-diff',
        '--no-textconv',
        '--text',
        '-U0',
        '%s...%s' % (base, head),
    ]
    if every:
        cmd = [
            'git',
            '-C',
            str(root),
            'log',
            '-p',
            '--no-merges',
            '--format=',
            '--no-color',
            '--no-ext-diff',
            '--no-textconv',
            '--text',
            '-U0',
        ]
        cmd.append('%s..%s' % (base, head))
    r, prose = run(cmd), run(cmd + ['--'] + PROSE_SPECS)
    for x in (r, prose):
        if x.returncode != 0:
            raise FactoryError('git diff %s...%s failed: %s' % (base, head, x.stderr.strip()[:200]))
    if not r.stdout.strip():
        return 'empty', []
    hits = scan_text('\n'.join(added_lines(r.stdout)), terms(root), engine(owner=owner))
    own = run(
        ['git', '-C', str(root), 'diff', '--name-only', '%s...%s' % (base, head), '--', TERMS_FILE]
    ).stdout.strip()
    hits += [('terms-file', namefold.TRACKED % TERMS_FILE)] * bool(own)  # the owner's own list is never a change's
    return 'scanned', hits + [('local', v) for v in local_refs('\n'.join(added_lines(prose.stdout)))]


def redact(hit):
    kind, value = hit
    return '%s:%s...(%d chars)' % (kind, value[:2], len(value))


CUT = ' (cut short)'
COMMAND_CUT = '(a command too long for this line: it is in page.json, on the computer that runs the factory)'
MARKUP = re.compile(r'([\\`\[\]<>&|])')  # a tag, a link, an image or a table cell: what makes markup out of text


def safe(text, limit=90, names=(), markup=True):
    """One line of user-written text, or a placeholder if it carries anything the leak patterns catch. With `markup`
    (the default: the issue page is Markdown) nothing in it can become formatting, a link, an image or a tag; the
    HTML page escapes the same text its own way, and the plain-text summary asks for it untouched."""
    one = ' '.join(str(text or '').split())
    if scan_text(one, list(names), 'builtin') or local_refs(one):
        return '(withheld: names or paths)'
    one = re.sub(r'(?<![A-Za-z0-9_])@(?=[A-Za-z0-9])', '@​', one)  # never mention anyone (`main@abc` is no one)
    if len(one) > limit and one[:limit].count('`') % 2:  # a cut inside a command: the owner would copy half of it
        before = one[: one[:limit].rfind('`')].rstrip(' ,;:')  # the words that come before the command stay
        return (before + ' ' + COMMAND_CUT).strip()
    if len(one) > limit:  # cut where a word ends, and say so: never a bare ellipsis the owner has to guess at
        one = one[:limit].rsplit(' ', 1)[0].rstrip(' ,;:') + CUT
    return MARKUP.sub(r'\\\1', one) if markup else one


WITHHELD = '(withheld: names or paths)'
# the summary leaves the machine for an outside command, so it is held to a stricter line than the page: a mention (a
# login) and a host name are withheld, not made harmless
MENTION = re.compile(r'@[A-Za-z0-9]')
HOST = re.compile(
    r'(?i)\b[a-z0-9-]+(?:\.[a-z0-9-]+)+\.[a-z]{2,}\b|\b[a-z0-9-]+\.(?:com|net|org|io|dev|app|co|ai|cloud|info|biz|us|uk|de)\b'
)


def clean(text, names, limit):
    one = ' '.join(str(text or '').split())
    if MENTION.search(one) or HOST.search(one) or scan_text(one, list(names), 'builtin'):
        return WITHHELD
    return safe(one, limit, names, markup=False)
