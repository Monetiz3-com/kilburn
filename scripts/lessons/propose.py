"""`factory learn`: a lesson needs the same miss twice.

It reads what the gate and the checkers refused, from the comments the runner and the merge account posted on the
cards' pull requests (an agent's own words are never evidence), groups the refusals by their reason with numbers,
hashes, quoted names and paths taken out, and for a reason seen on two different cards proposes one line in the
agreed form for `.factory/lessons.md`, as it is on main:

    - Next time I see <signal>, I will <action>, because <what it protects>.
      (seen: #<card>, #<card>; fired: <n>; real: <n>)

`fired` counts the cards of that section started after the line landed on main (they were shown it) and `real` the
ones among them that hit the same miss. A line shown at least `lessons_remove_after` times (5) that never matched is
proposed for removal. The command writes a proposal; the primary side opens it as a pull request of kind `lessons`,
which lands only with the owner's approval; the merge job's grade of that pull request refuses a file that
`lessons_problems` finds fault with. The cap is `lessons_max_lines` from the config.
No model writes a lesson on its own here: the action is one fixed sentence the owner can edit in the pull request.
"""

import re
from datetime import datetime, timezone
from pathlib import Path

from hostos import textio

from sfk import leaks
from sfk import learn as core
from sfk.common import git

ACTION = 'check for it before I open the pull request'
REASON = 'the same refusal then costs one card, not two'  # what a proposed line protects; the owner may sharpen it
SECTIONS = ('Spec', 'Build')
REFUSAL = re.compile(r'^Factory (?:merge job refused|grader failed on) [0-9a-f]{7,40}: (.+)$', re.M)
SUFFIX = re.compile(r'\.(s|0|r|p|l)$')


def normalise(reason):
    """A refusal's reason with what changes from card to card taken out, so the same miss groups together."""
    s = re.split(r'\b(?:output|last line):', str(reason).lower(), maxsplit=1)[0].replace(
        ',', ' '
    )  # not what a test printed
    s = re.sub(r'\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b', '<sha>', s)
    s = re.sub(r"'[^']*'|\"[^\"]*\"|`[^`]*`", '<x>', s)
    s = re.sub(r'\b\w+(?:_\w+)+\b|\b[\w-]+\.(?:sh|py|js|ts|rb|go|java|json|md)\b', '<x>', s)  # a test's own name
    s = re.sub(r'[\w.-]*/[\w./-]+', '<path>', s)
    s = re.sub(
        r'#\d+|\b[\w.-]*\d[\w.-]*\b', '<n>', s
    )  # any word with a digit is an id or a count, whatever it is named
    return ' '.join(s.split())[:100]


def section_of(ref):
    return 'Spec' if SUFFIX.search(ref) else 'Build'


def evidence(gh, cfg):
    """[{card, section, norm, pr, created}] for each refusal posted by the runner or the merge account."""
    trusted = {str(x).lower() for x in (gh.login(), cfg['accounts'].get('merger')) if x}
    out = []
    prs = [
        p
        for p in list(gh.open_prs()) + list(gh.merged_prs())
        if ((p.get('head') or {}).get('ref') or '').startswith('task/')
    ]
    said = gh.comments_by_number(
        [p['number'] for p in prs], min((p.get('created_at') or '' for p in prs), default='')
    )  # one read of the comments, not one for each pull request
    for pr in prs:
        ref = (pr.get('head') or {}).get('ref', '')
        for c in said[pr['number']]:
            if ((c.get('user') or {}).get('login') or '').lower() not in trusted:
                continue
            for reason in REFUSAL.findall(c.get('body') or ''):
                out.append(
                    {'card': SUFFIX.sub('', ref[5:]), 'section': section_of(ref), 'norm': normalise(reason),
                     'pr': pr['number'], 'created': pr.get('created_at')}
                )  # fmt: skip
    return out


def starts(gh):
    """{(card, section): when its first pull request was opened} for every card that has one."""
    out = {}
    for pr in list(gh.open_prs()) + list(gh.merged_prs()):
        ref = (pr.get('head') or {}).get('ref', '')
        try:
            t = datetime.strptime(pr.get('created_at'), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
        except (TypeError, ValueError):
            t = None
        if ref.startswith('task/') and t is not None:
            key = (SUFFIX.sub('', ref[5:]), section_of(ref))
            out[key] = min(t, out.get(key, t))
    return out


def landed_at(root, cfg, signal):
    """When a line with this signal first appeared on main, or None."""
    ref = 'refs/remotes/origin/' + cfg['main']
    needle = 'Next time I see %s, I will' % signal
    r = git(
        root,
        'log',
        '--no-ext-diff',
        '--no-textconv',
        ref,
        '--reverse',
        '--format=%ct',
        '-S',
        needle,
        '--',
        core.LESSONS_FILE,
        check=False,
    )
    first = r.stdout.split()[:1]
    return int(first[0]) if r.returncode == 0 and first else None


def file_on_main(root, cfg):
    ref = 'refs/remotes/origin/' + cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (cfg['main'], ref), check=False)
    r = git(root, 'show', '%s:%s' % (ref, core.LESSONS_FILE), check=False)
    return r.stdout if r.returncode == 0 else core.LESSONS_TEMPLATE


def insert(lines, section, line):
    """`lines` with `line` after the last line of the section (or its heading when it is empty)."""
    heading = '## ' + section
    if heading not in lines:
        lines += ['', heading]
    h = lines.index(heading)
    end = next((i for i in range(h + 1, len(lines)) if lines[i].startswith('## ')), len(lines))
    at = max([i + 1 for i in range(h + 1, end) if lines[i].strip()] or [h + 1])
    return lines[:at] + [line] + lines[at:]


def propose(root, cfg, gh, names=()):
    """(the lessons file with the proposal in it, report lines)."""
    text, report = file_on_main(root, cfg), []
    cap = cfg.get('lessons_max_lines', core.MAX_LINES)
    ev, begun = evidence(gh, cfg), starts(gh)
    groups = {}
    for e in ev:
        groups.setdefault((e['section'], e['norm']), set()).add(e['card'])
    lines, section, drop = text.splitlines(), '', set()
    for i, line in enumerate(lines):
        if line.startswith('## '):
            section = line[3:].strip()
        m = core.LESSON.match(line)
        if not m:
            continue
        signal, action, seen, fired, real = m.groups()
        when = landed_at(root, cfg, signal)
        after = [k for k, t in begun.items() if k[1] == section and when is not None and t > when]
        if after:
            fired, real = len(after), sum(k[0] in groups.get((section, normalise(signal)), ()) for k in after)
            lines[i] = '- Next time I see %s, I will %s. (seen: %s; fired: %s; real: %s)' % (
                signal,
                action,
                seen,
                fired,
                real,
            )
        if int(fired) >= cfg.get('lessons_remove_after', 5) and int(real) == 0:
            drop.add(i)
            report.append('remove: shown %s times and never matched: %s' % (fired, signal))
    known = {(s, normalise(core.LESSON.match(x).group(1))) for s, x in _by_section(lines) if core.LESSON.match(x)}
    lines = [x for i, x in enumerate(lines) if i not in drop]
    for (sec, norm), cards in sorted(groups.items()):
        if len(cards) < 2 or (sec, norm) in known:
            continue
        if leaks.clean(norm, names, 100) != norm:
            report.append('skipped: a reason that carries names or paths is not written into a line')
            continue
        seen = ', '.join('#' + c for c in sorted(cards, key=lambda c: (len(c), c)))
        new = '- Next time I see %s, I will %s, because %s. (seen: %s; fired: 0; real: 0)' % (
            norm,
            ACTION,
            REASON,
            seen,
        )
        trial = insert(list(lines), sec, new)
        if core.lessons_problems('\n'.join(trial) + '\n', cap):
            report.append('not added: the lessons file is at its limit of %d lines: %s' % (cap, norm))
            continue
        lines = trial
        report.append('new: ' + new)
    return '\n'.join(lines) + '\n', report


def _by_section(lines):
    section = ''
    for line in lines:
        if line.startswith('## '):
            section = line[3:].strip()
        yield section, line


def open_proposal(root, cfg, gh, out=print):
    """Open the proposed lessons file as a card and a pull request of kind `lessons`, once per proposal, so it reaches
    the owner as an item on the page. Nothing is opened when the proposal changes nothing, when a lessons change is
    already open, or when this very proposal was opened before (whatever became of it). Returns the card number or 0."""
    text, report = propose(root, cfg, gh, leaks.terms(root))
    if text == file_on_main(root, cfg) or not any(x.startswith(('new:', 'remove:')) for x in report):
        return 0
    return core.open_file(root, cfg, gh, core.LESSONS_FILE, text, '', out)


def run(root, cfg, gh, out=print, to=None):
    """`factory learn`: report, and write the proposed file to `to` (or show it). The lessons file is never touched."""
    text, report = propose(root, cfg, gh, leaks.terms(root))
    for line in report or ['nothing to propose: no reason has been seen on two different cards']:
        out(line)
    if to:
        textio.write_text(Path(to), text)
        out('wrote the proposed lessons file to %s (open it as a pull request of kind lessons)' % to)
    else:
        out('\n' + text.rstrip('\n'))
    return report
