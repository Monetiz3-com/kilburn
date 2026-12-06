"""The rules for a lessons change, which the grade holds a lessons file to: the file, the agreed form of a line, the
cap, and what a lesson may not carry (`lessons_problems`), and the opening of a change of this kind as a card and a pull
request (`open_file`). What proposes a lesson from refusals seen twice (`factory learn`) is `scripts/lessons/`."""

import re
from pathlib import Path

from hostos import textio
from planning.formatting import format_file

from . import leaks
from .common import FactoryError, git, links_out, room_for

LESSONS_TEMPLATE = '# Lessons\n\n## Spec\n\n## Build\n\n## Review\n'

LESSONS_FILE = '.factory/lessons.md'
MAX_LINES = 100
LESSON = re.compile(r'^- Next time I see (.+), I will (.+)\. \(seen: ([^;]*); fired: (\d+); real: (\d+)\)$')
REASONED = re.compile(r', because (\S.*)$')  # the end of the action: why the rule exists, what it protects
PATH = re.compile(  # a file or a folder by its name: a path, a name with an ending, a well-known file or folder
    r'\b(?:[\w.-]+/)+[\w-]+\.\w{1,5}\b|(?:[\w.-]+/){3,}|\b(?:src|lib|app|tests?|docs?|scripts?|pkg|cmd|internal|bin|build|dist)/'
    r'[\w.-]+|\b[\w-]+\.(?:py|sh|js|jsx|ts|tsx|rb|go|java|scala|sbt|json|md|ya?ml|toml|txt|cfg|ini|conf|lock|xml|html|css|sql|'
    r'gradle|properties)\b|\b(?:Makefile|Dockerfile|Jenkinsfile|Gemfile|Rakefile)\b|\B\.(?:gitignore|env\w*)\b'
)


def lessons_problems(text, cap=MAX_LINES):
    """What the grade of a lessons change refuses: a file past the cap, a bullet not in the agreed form or with no
    reason, and a bullet that carries a secret, a login, a link or the name of a file or folder."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if n == cap + 1:
            out.append('line %d is past the cap of %d lines for the lessons file' % (n, cap))
        if line.rstrip() in LESSONS_TEMPLATE.splitlines():
            continue  # any other line is a lesson in the agreed form or is refused: the agent reads the whole section
        m = LESSON.match(line)
        if not m:
            out.append(
                'line %d is not in the agreed form (Next time I see <signal>, I will <action>, because <what it '
                'protects>. (seen: ...))' % n
            )
        elif not REASONED.search(m.group(2)):
            out.append(
                'line %d has no reason: end the action with ", because <what it protects>" so the rule can be '
                'judged against it' % n
            )
        elif leaks.clean(line, [], 500) == leaks.WITHHELD:
            out.append('line %d carries a secret, a login, a link or a local path: a lesson says what goes wrong' % n)
        elif found := PATH.search(line):
            out.append('line %d names a file or a folder (%s): say what goes wrong, not where' % (n, found.group(0)))
    return out


def open_file(root, cfg, gh, rel, text, note, out=print):
    """One file of a lessons-kind change (the lessons file or the notes file) as a card and a pull request: not while a
    lessons-kind change is open, and each text only once (`note` says what it is for the card). The card number or 0."""
    import hashlib
    import shutil
    import tempfile

    from . import plan
    from .flow import LESSONS_BRANCH_RE

    if any(LESSONS_BRANCH_RE.fullmatch((p.get('head') or {}).get('ref') or '') for p in gh.open_prs()):
        return 0
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    if any('Proposal: %s' % digest in (i.get('body') or '') for i in gh.issues_all('lessons')):
        return 0
    room_for(root, tempfile.gettempdir(), 'the lessons change', 'refs/remotes/origin/' + cfg['main'])
    work = Path(tempfile.mkdtemp(prefix='lessons-'))
    try:
        git(root, 'worktree', 'add', '-q', '--detach', str(work / 'w'), 'refs/remotes/origin/' + cfg['main'])
        if why := links_out(work / 'w'):  # main holds a link out: nothing is written through it
            raise FactoryError(why)
        (work / 'w' / '.factory').mkdir(parents=True, exist_ok=True)
        textio.write_text((work / 'w' / rel), text)
        format_file(work / 'w', cfg.get('format_cmd') or '', work / 'w' / rel)
        n, _ = plan.open_change(
            work / 'w', cfg, gh, 'lessons', out=out, note=(note + '\n' if note else '') + 'Proposal: %s' % digest
        )
        return n
    except FactoryError as e:
        out('lessons: not proposed: %s' % e)
        return 0
    finally:
        git(root, 'worktree', 'remove', '--force', str(work / 'w'), check=False)
        shutil.rmtree(str(work), ignore_errors=True)
