"""What a copy of one commit leaves out, decided from git's tree and the files' own text, nothing unpacked: the one
place that says it, so the look, the plan the owner types a yes over and the making agree. A file is left out for a
secret when (a) it holds a VALUE of a secret's shape (a token, a key block, a password in an address), or (b) a name
that says `secret`, `password`, `token` or a key stands beside a LITERAL value (not a type, a placeholder, a variable
or a reference), or (c) its own NAME is a credential file's (`.env`, `.netrc`, a key or certificate file): whatever its
size. A file too large or not text to look inside, with an ordinary name, is kept and counted."""

import os
import re
import time

import secretshapes
from readers import langs

from sfk import leaks
from sfk.common import run

from . import reads

LIMIT = 1 << 20  # a file larger than this is not read for secrets: this is a look, not a proof
CHUNK = 200  # the files asked of git at a time
ADDRESS = secretshapes.SHAPES[7]  # a password in an address: its value may be a variable or a placeholder
GREEDY = re.compile(r'\b[A-Za-z][A-Za-z0-9+.-]*://[^\s:/@]*:(?P<s>[^\s/]{3,})@(?=[^\s@/]+(?:[/:?]|\s|$))')
NAMES = (  # what each pattern finds, by its place in the two lists (a test holds the lengths)
    ('a GitLab token', 'an npm token', 'a Hugging Face token', 'an OpenAI key', 'a Twilio key', 'a SendGrid key')
    + ('an Azure storage key', 'a password in an address', 'a Slack webhook address', 'a Stripe test key')
    + ('a Basic credential', 'a Bearer credential')
)
BUILTIN = {  # the patterns of `sfk/leaks.BUILTIN_SECRETS` that hold a value and no name: their place and what they find
    0: 'a GitHub, Anthropic, OpenAI or AWS key',
    1: 'a Stripe live key',
    2: 'an AWS secret key',
    3: 'a Slack token',
    5: 'a PyPI token',
    6: 'an authorization credential',
    7: 'a Google key',
    8: 'a signed web token',
}


SAMPLE = re.compile(r'(?i)\.(?:example|sample|template|dist|tmpl|defaults?)$')
CREDENTIAL_FILES = re.compile(  # beside the guard's own list of names (`reads.NAMES`): which a copy also needs
    r'(?i)\.env(?:\..+)?|\.?netrc|\.git-credentials|\.pypirc|\.dockercfg|\.htpasswd|kubeconfig[\w.-]*'
    r'|id_(?:rsa|dsa|ecdsa|ed25519)(?:\.[\w-]+)?|[\w.-]+\.(?:ppk|jks|keystore|p8|der|pfx)'
    r'|credentials(?:\.(?:json|toml|ini|txt|csv|ya?ml|xml|cfg))?'
)
WORDS = (
    'password', 'passwd', 'pwd', 'secret', 'token', r'api[_-]?key', r'access[_-]?key', r'private[_-]?key',
    r'client[_-]?key[_-]?data', '_auth', 'credentials?',
)  # fmt: skip
SECRET_WORD = r'[\w.-]*(?:%s)[\w.-]*' % '|'.join(WORDS)
SETTING = (
    re.compile(  # a line that sets such a name: `NAME=value`, `name: value`, `"name": "value"`, a declaration, a flag
        r'(?im)(?:^|[{,(;]|[ \t])[ \t]*(?:export[ \t]+|set[ \t]+)?(?://\S*:)?'
        r'[$@]?(?:[\w.]+\[)?["\']?(?P<n>%s)["\']?\]?[ \t]*(?P<sep>[=:])[ \t]*(?P<q>["\']?)(?P<v>[^\s"\',;<]+)'
        % SECRET_WORD
    )
)
OTHER_FORMS = (  # where a name and its value are not written `name = value`: a call, a tag, a user and password
    re.compile(r'(?i)\bdefine\(\s*["\'][\w.-]*(?:%s)["\']\s*,\s*["\'](?P<v>[^"\']+)' % '|'.join(WORDS)),
    re.compile(r'(?i)<(?:[\w.-]*(?:%s)[\w.-]*)>\s*(?P<v>[^<\s][^<]*?)\s*</' % '|'.join(WORDS)),
    re.compile(r'(?:^|[ \t])(?:-u|--user)[ \t]+["\']?[\w.@-]+:(?P<v>[^\s"\']+)'),
)
STRONG = re.compile(
    r'[0-9a-fA-F]{24,}|[A-Za-z0-9+/_-]{32,}={0,2}'
)  # a bare value after a colon must look like a secret
SPEC = re.compile(  # a path written in an import, an include or a require: what a file says it uses
    r"""(?:\b(?:from|import|require|include|using|source|load|use)\b[^'"\n]{0,60}|@import[ \t]+|@use[ \t]+"""
    r"""|\b(?:require|import)\(\s*)['"]([^'"\n]{1,200})['"]"""
)
DOTTED = re.compile(r'(?m)^[ \t]*(?:from[ \t]+([A-Za-z_][\w.]*)[ \t]+import\b|import[ \t]+([A-Za-z_][\w.]*))')
EXTS = (
    '',
    '.ts',
    '.tsx',
    '.js',
    '.jsx',
    '.mjs',
    '.cjs',
    '.json',
    '.py',
    '.rb',
    '.php',
    '.go',
    '.rs',
    '.h',
    '.c',
    '.cc',
)
EXTS += ('.cpp', '.hpp', '.java', '.kt', '.cs', '.sql', '.sh', '.vue', '.scss', '.css')
BUDGET = 300 << 20  # bytes of file text read in all: the same for the look, the plan and the making
MEDIA = frozenset('png jpg jpeg gif webp ico bmp tif tiff mp3 mp4 mov wav ogg webm woff woff2 ttf otf eot pdf'.split())


class Found(dict):
    """{path: kind of secret}; `unread`: paths too large or not text to look inside (an ordinary name); `imports`: for
    each file read, the paths its import lines name."""

    unread, imports = (), {}


_MEMO = {}  # what a set of files (by their blob ids, which are their content) held: read once, whoever asks again


def named(path):
    """Whether the file's own name is a credential file's: not a sample or a public key."""
    base = path.rsplit('/', 1)[-1]
    if SAMPLE.search(base) or base.lower().endswith('.pub'):
        return False
    return bool(
        CREDENTIAL_FILES.fullmatch(base) or re.fullmatch(reads.NAMES, base) or path.lower().endswith('.kube/config')
    )


TYPE_LIKE = re.compile(r'[A-Za-z_]+\d{0,2}[A-Za-z_]*')  # a type or a name: Uint8Array, Float64Array, passwordInput
SPECIAL = re.compile(r'[!@#$%^&*+/~=]')
REFERENCE = re.compile(
    r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+'
)  # process.env.KEY, config.secret: a name for a value, not one
STAND_WORDS = frozenset(  # the words a stand-in is made of: said as what to put there, a type or a mask, or a default
    'your password passwd pass pwd secret key token api changeme change me replace example sample dummy fake '
    'placeholder test demo here value string number integer object array boolean none null todo fixme user username '
    'admin root guest postgres mysql redis mongo foo bar baz enter insert put goes the a an of bearer xxx required '
    'optional redacted masked hidden encrypted undefined nullable envvar fromenv hash hashed obfuscated sensitive '
    'name env variable default unset readonly yourpassword yourkey yoursecret yourtoken'.split()
)
FILLERS = frozenset(
    'your here me replace change enter insert put goes example sample dummy fake placeholder todo fixme xxx'.split()
)
PHRASE = re.compile(
    r'([A-Za-z]+(?:[_. -][A-Za-z]+)*)(\d*)'
)  # words, a separator only between two, a number only at the end


def stand_in(value, user=''):
    """Whether a value is only a stand-in: a stand-in word in one case with at most a number at its end and no symbol
    (`changeme`, `password`, `changeme123`, `xxxxxxxx`), a short run of them with separators that says what to put there
    (`your_password_here`), a variable or a placeholder by its first character, or the user's own name. A word with a
    capital and a number or a symbol (`Password1`, `Changeme!`, `changeme-2024`) and a run with no separator
    (`secretpassword`, `adminadmin`) are real passwords."""
    if value[:1] in '$<{%(@' or (user and value.lower() == user.lower()):
        return True
    m = PHRASE.fullmatch(re.sub(r'x{3,}|\*{3,}', 'xxx', value))
    if not m:
        return False
    words, number = re.split(r'[_. -]', m[1]), m[2]
    mixed = any(c.isupper() for c in m[1]) and any(c.islower() for c in m[1])
    if mixed and (
        number or any(w != w.capitalize() for w in words)
    ):  # a capital with a number, or not each word a title
        return False
    low = [w.lower() for w in words]
    return all(w in STAND_WORDS for w in low) and (len(low) == 1 or any(w in FILLERS for w in low))


def repeats(value, name):
    """Whether a value only repeats the secret's own name (`dbpassword` beside `password`): it names something."""
    nm, vl = re.sub(r'[^a-z]', '', name.lower()), value.lower()
    return len(nm) >= 4 and (nm in vl or vl in nm)


def literal(v, quoted=False, name='', sep=''):
    """Whether `v`, beside a secret's name, is a literal value: not a type, a stand-in, a variable or a reference.
    A value in another script than Latin is a real one, in every form (the safe side). Eight characters at least (six in
    quotes); unquoted, a word that is only letters with at most one short number in it is a type or a name; in quotes
    one lowercase dictionary-like word is a secret, and a name written in another style (camelCase, snake_case,
    CAPS) or one that repeats the secret's own name is not; unquoted, a lowercase word counts after `=`, not `:`."""
    if not v.isascii():
        return len(v) >= 6
    if len(v) < (6 if quoted else 8) or v[:1] in '$<{%(@' or re.search(r'[()\[\]]', v) or stand_in(v):
        return False
    if REFERENCE.fullmatch(v):
        return False
    if TYPE_LIKE.fullmatch(v):
        if re.fullmatch(r'[A-Za-z_]+\d+', v):  # a word with a number at its end: a password's shape unless it is plain
            return len(v) >= 8 or any(c.isupper() for c in v) or len(re.findall(r'\d', v)) >= 2
        return (quoted or sep == '=') and v.isalpha() and v.islower() and not repeats(v, name)
    return sum(c.isdigit() for c in v) >= 2 or bool(SPECIAL.search(v)) or bool(STRONG.fullmatch(v))


def named_value(text):
    """The kind of a secret NAME beside a literal value in `text` ('' when none)."""
    found = [(m['v'], bool(m['q']), m['n'], m['sep']) for m in SETTING.finditer(text)]
    found += [
        (m['v'], True, '', '=') for rx in OTHER_FORMS[:2] for m in rx.finditer(text)
    ]  # a call and a tag: written in quotes
    found += [(m['v'], False, '', '=') for m in OTHER_FORMS[2].finditer(text)]
    return 'a secret written out beside its name' if any(literal(v, q, n, sep) for v, q, n, sep in found) else ''


def stands_in(password, user):
    """Whether a password in an address is only a stand-in (see `stand_in`)."""
    return stand_in(password, user)


def value_secret(text):
    """What kind of secret VALUE `text` holds ('' when none): the kit's own shapes, less a password in an address that
    is a placeholder or a variable, and less every pattern that goes by a name."""
    if secretshapes.KEY_BLOCK.search(text) or any(len(m[0]) >= 60 for m in secretshapes.BODY.finditer(text)):
        return 'a private key'
    for m in GREEDY.finditer(text):  # a password in an address, whole: it may hold an `@` of its own
        if not stands_in(m['s'], m[0].split('://', 1)[1].split(':', 1)[0]):
            return NAMES[7]
    for i, rx in enumerate(secretshapes.SHAPES):
        if rx is not ADDRESS and (m := rx.search(text)):
            return NAMES[i]
    found = next((words for i, words in BUILTIN.items() if leaks.BUILTIN_SECRETS[i].search(text)), '')
    return found or named_value(text)


def chunks(root, wanted):
    """{blob id: its text} for each chunk of the ids asked, read from git a chunk at a time (a binary file is passed
    over). A chunk comes back as `ID blob SIZE`, the content, a line end; each part is found by its own id's line, in
    the order asked, never by the size (the text is decoded, so a size in bytes would drift)."""
    ids = sorted(wanted)
    for n in range(0, len(ids), CHUNK):
        part = ids[n : n + CHUNK]
        said, pos, heads = (
            run(['git', '-C', str(root), 'cat-file', '--batch'], stdin=''.join(i + '\n' for i in part)).stdout,
            0,
            [],
        )
        for i in part:
            j = said.find(i + ' blob ', pos)
            heads.append(j)
            pos = j + 1 if j >= 0 else pos
        found = [(i, j) for i, j in zip(part, heads) if j >= 0]
        out = {}
        for k, (i, j) in enumerate(found):
            stop = found[k + 1][1] - 1 if k + 1 < len(found) else len(said) - 1
            text = said[said.index('\n', j) + 1 : stop]
            if '\0' not in text[:4096]:
                out[i] = text
        yield out


def blobs(root, wanted):
    """{blob id: its text} for the ids asked."""
    return {i: t for part in chunks(root, wanted) for i, t in part.items()}


def outside(files, targets, path):
    """Whether the link at `path`, followed through every link it leads to, ends anywhere but inside the project."""
    here = path
    for _ in range(40):
        want = targets.get(here, '')
        joined = os.path.normpath(os.path.join(os.path.dirname(here), want))
        if os.path.isabs(want) or joined.startswith('..'):
            return True
        if files.get(joined, ('',))[0] != '120000':
            return False
        here = joined
    return True


def specs(text):
    """The paths a file names in its imports and includes (bounded: a search for what it uses, not a parse)."""
    return SPEC.findall(text)[:200] + ['py:' + (a or b) for a, b in DOTTED.findall(text)[:100]]


def secrets(root, files, skip, out=None):
    """{path: kind of secret} of the files not already left out for another cause: the name of a credential file first
    (any size), then the text of the others, read a chunk at a time through git and kept no longer than that. The result
    also says which files could not be looked into (`unread`: too large, not text, or past the budget of text read) and
    what the others import (`imports`). The same files give the same answer, whenever it is asked."""
    found, todo = Found(), {p: f for p, f in files.items() if p not in skip and f[0] != '120000'}
    found.update({p: 'a file named like a credential file' for p in todo if named(p)})
    todo = {p: f for p, f in todo.items() if p not in found}
    ext = lambda p: p.rpartition('.')[2].lower()  # noqa: E731
    read, spent, over = {}, 0, []
    for p in sorted(todo):  # in an order that is the same each time: what the budget leaves out does not change
        if todo[p][2] <= LIMIT and langs.classify(p)[1] != 'binary':
            if spent + todo[p][2] > BUDGET:
                over.append(p)
            else:
                read[p], spent = todo[p][1], spent + todo[p][2]
    key = (value_secret, tuple(sorted(read.items())))  # the reader too: another rule is another answer
    if key not in _MEMO:
        said = {}  # blob id -> (kind, specs)
        wanted, last, count = sorted(set(read.values())), 0.0, 0
        out and out(
            "Reading %d of the %d tracked files for secrets (a value of a secret's shape or a secret's name beside its "
            'value; the others are links, not text, over the size read or named like a credential).'
            % (len(read), len(files))
        )
        for part in chunks(root, wanted):
            said.update({i: (value_secret(t), specs(t)) for i, t in part.items()})
            count += CHUNK
            if out and time.monotonic() - last > 3:
                last = time.monotonic()
                out('  read %d of %d files so far' % (min(count, len(wanted)), len(wanted)))
        _MEMO[key] = (
            {p: said[i][0] for p, i in read.items() if i in said and said[i][0]},
            {p: said[i][1] for p, i in read.items() if i in said},
            [p for p, i in read.items() if i not in said],
        )
    kinds, imports, gone = _MEMO[key]
    found.update(kinds)
    found.imports = imports
    found.unread = sorted(
        p
        for p in [*over, *gone, *(p for p in todo if p not in read and p not in over)]
        if p not in found and ext(p) not in MEDIA  # noqa: E501
    )
    return found


def users(gone, imports, files):
    """{a path left out: the kept files that name it in an import or an include}: a path a file names is resolved
    against its own folder and the project's top (a dotted module name as a path), never matched by a name."""
    left = set(gone)
    out = {}
    for k, names in sorted(imports.items()):
        here = os.path.dirname(k)
        for spec in names:
            if spec.startswith('py:'):  # a dotted module of a Python file: a path with the language's ending
                path = spec[3:].replace('.', '/')
                bases = {os.path.normpath(os.path.join(here, path)), path} if k.endswith('.py') else set()
            else:
                bases = {os.path.normpath(os.path.join(here, spec))}
                bases |= {os.path.normpath(spec)} if not spec.startswith('.') else set()
            for b in bases:
                for e in EXTS:
                    for c in (b + e, b + '/index' + e, b + '/__init__' + e):
                        if c in left and c != k and k not in out.setdefault(c, []):
                            out[c].append(k)
    return out
