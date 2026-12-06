"""`factory publish-check`: what would go out if this repository were published, and whether it is safe. It reads the
tracked files (never what is only on this computer), looks for what must not be published (names, local paths, hosts,
addresses, session ids and secrets, by the kit's own scanner), and looks at the commits: a snapshot is one commit by an
author with a private GitHub address. It prints what it found and changes nothing; the owner publishes."""

import re
from pathlib import Path

from chatstart import localterms, namefold
from maintainers import publishfigures
from maintainers.publishtext import PLACEHOLDER, read_text

from sfk import leaks, words
from sfk.common import FactoryError, git

# the marks of the public copy: the address and the base of the raw file address (`<commit>` is a form, left alone)
PLACEHOLDERS = (PLACEHOLDER, '<PUBLIC-' + 'RAW-BASE>')
NOREPLY = re.compile(r'@users\.noreply\.github\.com$')
TEXT_SUFFIXES = ('.md', '.txt', '.json')  # a test that plants the sentence to look for is code, and is not read


LOCAL_RECORDS = ('.factory/', '.claude/settings.' + 'local.json')  # in pieces: the scan takes it for a host

# the public copy's address or raw file base, given with --public: the owner's account name may be in it
PUBLIC_FORM = re.compile(r'https://(?:github\.com|raw\.githubusercontent\.com)/[A-Za-z0-9-]+/[A-Za-z0-9._-]+\Z')


def allowed(found, public, scanned):
    """`found` less the name hits that are only inside one of the `public` addresses: each address is blanked where it
    stands whole (not as the start of a longer name) and the names are looked for again; every other hit stays."""
    out = {}
    for f, hits in found.items():
        text = read_text(Path(f)) or ''
        masked = text
        for a in public:
            masked = re.sub(re.escape(a) + r'(?![\w.-])', lambda m: ' ' * len(m.group(0)), masked)
        if masked != text:
            still = set(namefold.found(masked, scanned))
            hits = [h for h in hits if h[0] != 'name' or h[1] in still]
        if hits:
            out[f] = hits
    return out


# a size in millions: the word "million", "3M", or a number of seven digits or more written with separators
SIZE = re.compile(r'\bmillion\b|\b\d[\d.]*M\b|\b\d{1,3}(?:,\d{3}){2,}\b')


def size_paragraphs(text):
    """The paragraphs that name a private project and give a size in millions, in the same sentence or the next.
    Only that is caught: a size beside other words for the project, or a size in another unit, is not."""
    return [
        ' '.join(p.split())[:80]
        for p in re.split(r'\n\s*\n', text)
        if re.search(r'\bprivate project', p) and SIZE.search(p)
    ]


def tracked(root):
    r = git(root, 'ls-files', '-z', check=False)
    if r.returncode != 0:
        raise FactoryError('%s is not a git repository, so there is nothing to check' % root)
    return [Path(root) / x for x in r.stdout.split('\0') if x and (Path(root) / x).is_file()]


def commit_findings(root):
    """What the commits say about publishing: how many there are and whose addresses they carry."""
    count = git(root, 'rev-list', '--count', 'HEAD', check=False)
    if count.returncode != 0:
        raise FactoryError('this repository has no commit yet, so there is nothing to check')
    n = int(count.stdout.strip())
    out = []
    if n != 1:
        out.append(
            words.say(
                'The history holds %d commits, not one' % n,
                'Publishing it would publish every old commit, its author and its message',
                'Publish from a clean snapshot instead, as docs/PUBLISHING.md describes',
            )
        )
    emails = {x for x in git(root, 'log', '--format=%ae%n%ce').stdout.split() if x}
    if any(not NOREPLY.search(e) for e in emails):
        out.append(
            words.say(
                "A commit's author or committer address is not a private GitHub address",
                'Publishing would show a real address to everyone',
                'Make the snapshot with a no-reply address, as docs/PUBLISHING.md describes',
            )
        )
    return out


def run(root, out=print, terms_from=(), public=()):
    """Prints what it found; returns the number of findings (0 is clean). It does not say clean without a list of
    private names to look for. A private name inside one of the `public` addresses is allowed there."""
    root = Path(root)
    for a in public:
        if not PUBLIC_FORM.match(a):
            out(
                'FOUND '
                + words.say(
                    '%s is not the address of a public copy on GitHub' % a,
                    'Only a whole address can be allowed, never a name on its own',
                    'Give --public https://github.com/OWNER/REPOSITORY.git or https://raw.githubusercontent.com/OWNER/REPOSITORY',
                )
            )
            out('publish-check: 1 finding(s)')
            return 1
    for d in terms_from:
        if not leaks.listed_terms(d):
            out(
                'FOUND '
                + words.say(
                    'The folder %s has no list of private names' % d,
                    'The check cannot tell whether a private name is in the snapshot',
                    'Point --terms-from at the working repository that has .factory/local-leak-terms.txt',
                )
            )
            out('publish-check: 1 finding(s)')
            return 1
    names = localterms.listed(root, terms_from)
    files = tracked(root)
    scanned = localterms.terms(names, terms_from)
    found = allowed(leaks.scan_paths([str(f) for f in files], str(root), scanned) if files else {}, public, scanned)
    said, rest = namefold.condense(found, names)  # a word of this computer's names in many files: one sentence
    findings = localterms.file_findings(root, rest)
    findings += [
        words.say(
            'The file %s says how large a private project is ("%s")' % (Path(f).relative_to(root), para),
            'The size of a private project would be public, and its owner asked for it to stay private',
            'Replace the size with "a large private project" in the file (docs/PUBLISHING.md step 3 lists the words)',
        )
        for f in files
        if f.suffix in TEXT_SUFFIXES
        for para in size_paragraphs(f.read_text(errors='replace', encoding='utf-8'))
    ]
    for f in files:
        rel, text = f.relative_to(root).as_posix(), read_text(f)
        lines = [n for n, x in enumerate((text or '').splitlines(), 1) if any(m in x for m in PLACEHOLDERS)]
        marks = ', '.join(m for m in PLACEHOLDERS if m in (text or ''))
        if text is None:
            findings.append(
                words.say(
                    'The file %s is not plain UTF-8 text: the check cannot read it' % rel,
                    'Nothing in it can be checked',
                    'Save it as UTF-8, then check again',
                )
            )
        if lines:
            findings.append(
                words.say(
                    'The file %s still holds %s on line %s' % (rel, marks, ', '.join(map(str, lines[:5]))),
                    'It is filled in when the public copy is made, so a reader who copies it is sent nowhere',
                    'Fill it in as docs/PUBLISHING.md says, commit, then check again',
                )
            )
        if any('/' + x in '/' + rel for x in LOCAL_RECORDS):
            findings.append(
                words.say(
                    'The file %s is a record one computer kept of its own runs' % rel,
                    'It is not for readers',
                    'Take it out of the repository (git rm), commit, then make the snapshot again',
                )
            )
    findings += publishfigures.findings(root, files)
    findings += commit_findings(root)
    if not names:
        findings.append(
            words.say(
                'No private names were given, so none were looked for',
                'The check cannot say the snapshot is clean without them',
                'Put your names in .factory/local-leak-terms.txt of the working repository, then use --terms-from',
            )
        )
    for f in findings:
        out('FOUND ' + f)
    for line in said:
        out(line)
    total = len(findings) + len(found) - len(rest)  # the files said in one sentence still count
    out('publish-check: %s' % ('%d finding(s), %d file(s) with hits' % (total, len(found)) if total else 'clean'))
    return total
