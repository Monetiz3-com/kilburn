"""secretshapes: what a secret looks like, beyond the few shapes the scan in the core holds. The table of token shapes
and the reader of a whole key block (from its BEGIN line to its END line, or to where the text ends). It only finds:
whether to withhold or refuse is decided in the core (`sfk.leaks`, `sfk.hook`).

What it covers: the shapes in SHAPES, a private key block whole, a key's base64 body sent alone, and a token written
URL-encoded or inside a base64 run. What it does not: a secret with no shape of its own (an ordinary password in a
sentence), a token of a kind it does not list, or an encoding it does not unwrap (hex, a second layer of base64)."""

import base64
import binascii
import re
from pathlib import Path
from urllib.parse import unquote

from sfk import leaks
from sfk.common import run

_TAIL = r'[A-Za-z0-9_-]'
SHAPES = [
    re.compile(r'\bglpat-' + _TAIL + r'{20,}'),  # a GitLab personal access token
    re.compile(r'\bnpm_[A-Za-z0-9]{36}\b'),  # an npm access token
    re.compile(r'\bhf_[A-Za-z0-9]{34,}\b'),  # a Hugging Face token
    # a legacy OpenAI key: `sk-` and a long unbroken run with a digit in it, not one letter repeated
    re.compile(r'\bsk-(?!ant-|proj-)(?![A-Za-z0-9]*([A-Za-z0-9])\1{9})(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{32,}\b'),
    re.compile(r'\bSK[0-9a-f]{32}\b'),  # a Twilio API key
    re.compile(r'\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}'),  # a SendGrid key: two dotted parts
    re.compile(r'(?i)\bAccountKey=(?P<s>[A-Za-z0-9+/]{40,}={0,2})'),  # an Azure storage key, its value
    # a password in a URL (a user and password before the host; the user may be empty): the password is what goes
    re.compile(r'\b[A-Za-z][A-Za-z0-9+.-]*://[^\s:/@]*:(?P<s>[^\s:/@]{3,})@'),
    re.compile(r'\bhttps://hooks\.slack\.com/(?:services|workflows)/[A-Za-z0-9/_-]{20,}'),  # a Slack webhook address
    re.compile(r'\b(?:sk|rk)_test_[A-Za-z0-9]{16,}\b'),  # a Stripe test key
    re.compile(r'(?i)\bAuthorization:?[ \t]+Basic[ \t]+(?P<s>[A-Za-z0-9+/]{12,}={0,2})'),  # a Basic credential
    # an Authorization header's credential: `Bearer` and a long run with a digit in it (not "Bearer of bad news")
    re.compile(r'(?i)\bBearer[ \t]+(?=[A-Za-z0-9._~+/-]*\d)[A-Za-z0-9._~+/-]{20,}=*'),
]
_PEM = r'-----BEGIN ([A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?)-----'
KEY_BLOCK = re.compile(  # BEGIN to END; else BEGIN and the lines that go on like a key's body
    _PEM
    + r'.*?-----END \1-----|'
    + _PEM.replace('(', '(?:', 1)
    + r'(?:\r?\n(?:[A-Za-z0-9+/=]{4,}|[A-Za-z-]+: [^\r\n]*)(?=\r?\n|\Z))*',
    re.S,
)
# a key's body sent alone: base64 that begins as a key's body does (RSA or PKCS8 `MII`, OpenSSH `b3Blbn..`, an elliptic
# curve key `MHcCAQEE`, an Ed25519 PKCS8 key `MC4CAQAw`), at least 100 characters (60 for the last two), on one line or
# several, indented or not (`\\n` in JSON, a YAML block, Windows line ends); a certificate or a public key stays
_END = r'(?=[ \t]*(?:\r?\n|\\n|["\',}\]]|\Z))'
BODY = re.compile(
    r'(?<![A-Za-z0-9+/])(?:MII|b3BlbnNzaC1rZXkt|MHcCAQEE|MC4CAQAw)[A-Za-z0-9+/]{20,}=*'
    + r'(?:(?:\r?\n|\\n)[ \t]*[A-Za-z0-9+/]{4,}=*'
    + _END
    + ')*'
)
OPEN = re.compile(
    r'-----BEGIN (?:CERTIFICATE|PUBLIC KEY|[A-Z ]*PUBLIC KEY|X509 CRL)-----.*?-----END [A-Z0-9 ]+-----', re.S
)
_PERCENT = re.compile(r'[A-Za-z0-9%_.~-]{16,}')
_B64 = re.compile(r'[A-Za-z0-9+/]{24,}={0,2}')


def _hit(text, others):
    return any(rx.search(text) for rx in (*SHAPES, *others))


def _decoded(run, kind):
    try:
        if kind == 'percent':
            return unquote(run) if '%' in run else ''
        return base64.b64decode(run + '=' * (-len(run) % 4)).decode('ascii')
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return ''


def spans(text, others=()):
    """The (start, end) of every stretch of `text` that is a secret by these rules, a key block whole. `others` are the
    core's own patterns: a token that one of them knows is also found when it is URL-encoded or inside base64."""
    out = [
        m.span('s' if 's' in m.re.groupindex else 0) for rx in (KEY_BLOCK, *SHAPES) for m in rx.finditer(text)
    ]  # the part named `s`, or all of it
    open_ = [m.span() for m in OPEN.finditer(text)]
    out += [
        m.span()
        for m in BODY.finditer(text)
        if len(re.sub(r'[^A-Za-z0-9+/]|\\n', '', m[0])) >= (100 if m[0][:2] in ('MI', 'b3') else 60)
    ]
    out = [x for x in out if not any(a <= x[0] < b for a, b in open_)]
    for kind, rx in (('percent', _PERCENT), ('b64', _B64)):
        for m in rx.finditer(text):
            if _hit(_decoded(m.group(0), kind), others):
                out.append(m.span())
    merged = []
    for a, b in sorted(out):  # overlapping finds are one
        merged = (
            merged[:-1] + [(merged[-1][0], max(b, merged[-1][1]))]
            if merged and a < merged[-1][1]
            else merged + [(a, b)]
        )
    return merged


def pushed(span, cwd='.'):
    """What a pre-push scan reads of the commits `span` names: the lines they add (in a `-diff` or binary file too, and
    a merge's own resolution), their messages and the names of the files they change; None when git cannot say."""
    patch = run(['git', 'log', '-p', '--no-ext-diff', '--no-textconv', '--text', '-m', '--format='] + span, cwd=cwd)
    said = run(['git', 'log', '--format=%B%n%an%n%ae%n%cn%n%ce', '--name-only', '-m'] + span, cwd=cwd)
    if patch.returncode or said.returncode:
        return None
    return '\n'.join(x[1:] for x in patch.stdout.split('\n') if x[:1] == '+' and x[:3] != '+++') + '\n' + said.stdout


PATCHY = ('log', 'stash', 'whatchanged', 'reflog', 'format-patch', 'diff-tree', 'diff-index')  # a patch only if asked
READS = ('grep', 'show', 'diff', 'fast-export', 'range-diff') + PATCHY  # what prints a file's content from history


def history_route(args):
    """The pathspecs (none: all of them) of a `git` command that prints file content out of a tree or its history: grep,
    show, diff, fast-export, and log, stash, whatchanged, reflog and format-patch when they print a patch (`-p`,
    `--stdout`), `--stat` and its kin not counting when no patch is asked for too. None for any other command."""
    if 'cat-file' in args or 'checkout-index' in args:  # every object at once; a copy of the tree elsewhere
        return [] if any(re.match(r'--batch(?!-check)|--prefix', a) for a in args) else None
    sub = next((a for a in args if a in READS), '')
    flags = [a for a in args if a.startswith('-')]
    patch = any(re.match(r'-[A-Za-z]*[pu]$|-c$|--(patch|cc|stdout)\b', a) for a in flags)
    quiet = any(re.match(r'--(stat|name-only|name-status|numstat|shortstat)|-q$', a) for a in flags)
    if not sub or (sub in PATCHY or quiet) and not patch:
        return None
    return (
        None
        if sub == 'show' and any(':' in a for a in (args[: args.index('--')] if '--' in args else args))
        else args[args.index('--') + 1 :]
        if '--' in args
        else []
    )


def search_route(name, args):
    """None for a command that is no tree search (the greps are read by `freshstart.greps`); else whether it reads
    hidden files: rg, ag and ack only when told to (`--hidden`, `-u`, `--no-ignore`)."""
    flags = [a for a in args if a.startswith('-')]
    if name in ('rg', 'ag', 'ack'):
        return any(a in ('--hidden', '--no-ignore', '--unrestricted') or re.match(r'-u+$', a) for a in flags)
    return None


def _holds(text):
    return any(k == 'secret' for k, _ in leaks.scan_text(text, [], 'builtin'))


def answers_left(path, kept=False):
    """Said when set-up ends or refuses: what became of the answers file (`chatstart.answers.finish` deletes it where it
    may) and whether it held what looks like a secret, which then must be revoked. `kept`: set-up refused before it
    wrote anything, so a file with no secret in it stays, for the owner to correct one answer and run again."""
    from chatstart import answers

    try:
        has = _holds(
            Path(path).read_text(errors='replace', encoding='utf-8')
        )  # a file that is not text is read, and deleted, as any other
    except OSError:
        return
    print(answers.KEPT if kept and not has else answers.finish(path, has))
