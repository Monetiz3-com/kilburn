"""What set-up writes beside the project, outside it, said before the owner's yes: the records folder (the list for
whoever administers GitHub, the folders of approvals and of what was applied). It lists; it writes nothing."""

import os
from pathlib import Path

from hostos import textio
from setupguard import guard

from sfk import approvals

from . import madeby

OWNER_BEGIN = '<!-- factory-owner:begin -->'
OWNER_END = '<!-- factory-owner:end -->'


def paths(root, body):
    """The places outside `root` that set-up and the owner's approvals write to."""
    root = Path(root).resolve()
    found = [root.parent / '.factory-records' / root.name / 'for-whoever-administers-github.txt']
    found += [Path(os.path.normpath(root / body[k])) for k in ('approval_store', 'approval_applied') if body.get(k)]
    if body.get('approval_store'):  # the owner's mark key, and the address they confirm, kept beside it
        key = approvals.key_file(Path(os.path.normpath(root / body['approval_store'])))
        found += [key, key.parent / 'origins.json']
    return found


def lines_beside(root, body):
    """The places outside the project: the records folder, and the owner's key with the confirmed address (in their own
    configuration folder, where no agent works)."""
    out = ['Beside your project, outside it, in the records folder:']
    out += ['  - %s' % p for p in paths(root, body) if '.factory-records' in str(p)]
    rest = [p for p in paths(root, body) if '.factory-records' not in str(p)]
    if rest:
        out.append(
            'In your own configuration folder (your key to approve, and the address of this project you confirm):'
        )
        out += ['  - %s' % p for p in rest]
    return out


def keep_out_of_git(root, entry='.factory/work/'):
    """Tell this clone's own git to leave the note for tomorrow (and the other work files) alone, so that `git status`
    stays as it was; the settings pull request brings the shared ignore file."""
    from sfk.common import run

    r = run(['git', 'rev-parse', '--git-path', 'info/exclude'], cwd=str(root))
    if r.returncode:
        return
    path = Path(root) / r.stdout.strip()
    have = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    if entry not in have:
        path.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(path, '\n'.join(have + [entry]) + '\n')
        madeby.note_exclude(root, [entry])


def touch_lines(root, files, body):
    """Every file set-up would write, in plain words: what is the kit's own, what is the project's own and why, and
    what is left alone."""
    own, theirs = [], []
    for f, new, old in files:
        rel = os.path.relpath(str(f), str(root))
        if rel == '.gitignore':
            added = [x for x in new.splitlines() if x not in (old or '').splitlines()]
            theirs.append(
                "  - .gitignore: add %d line%s (%s) so the factory's own working files are never saved by mistake."
                % (len(added), 's' * (len(added) != 1), ', '.join(added[:4]) + (', ...' if len(added) > 4 else ''))
            )
        elif rel == 'README.md':
            theirs.append(
                '  - README.md: add a short "For the owner" section between two marker lines; the rest of your README '
                'stays as it is.'
            )
        else:
            own.append(rel if old is None else rel + ' (there already: changed)')
    from chatstart import handoff

    own = ['.factory/config.json'] + own
    own.append('.factory/local-leak-terms.txt (only if you give me private names: a list git never saves)')
    own.append(os.path.relpath(str(handoff.where(root)), str(root)) + ' (the note for tomorrow)')
    lines = [
        '\nWhat I would write:',
        "  - the factory's own settings and files" + (': ' + ', '.join(own) if own else ''),
        "Inside your project's own .git folder (git never saves it): .git/info/exclude (one line, so the note for "
        'tomorrow is left out of git status), .git/kit-setup-digest (a short fingerprint of what was written) and '
        '.git/kit-made.json (what I wrote, so that uninstall removes only that). When you type that nothing here '
        'reaches a cloud or goes live, I also keep the branch your origin names as its default in '
        '.git/refs/remotes/origin/HEAD, so that every later check reads the same files, and the kit takes its own '
        'lock, .git/factory-git.lock, while it writes in git.',
    ]
    if theirs:
        lines.append('Files of your own project that I would change:')
        lines += theirs
    else:
        lines.append('I would change no file of your own project.')
    lines += lines_beside(root, body)
    lines.append(
        'I leave alone: your source code, your tests, your build files, your workflows and the text of your README.'
    )
    return lines


def owner_block(body):
    owners = ', '.join(body.get('owners') or []) or 'none set yet'
    where = 'your cloud machine' if body.get('checks_on') == 'machine' else 'this computer'
    return '\n'.join(
        [
            OWNER_BEGIN,
            '## For the owner',
            '',
            '- Who approves: %s' % owners,
            '- Tests, merging and deploys run on: %s' % where,
            '- Cards worked on at once: %d' % body.get('parallel', 2),
            '- A card gets %d attempts and up to %d review rounds before the owner is asked; a wave holds %d tasks.'
            % (body['max_failures'], body['max_review_rounds'], body['wave_size']),
            '- The status page lists what waits for you, first.',
            OWNER_END,
            '',
        ]
    )


def admin_items(body, extra=()):
    """The things only whoever administers GitHub can do, each with the exact value or click: shown once."""
    items = list(extra)
    if body.get('old_agent_accounts'):
        items.append(
            'Confirm these GitHub accounts belong to the old automation: %s.' % ', '.join(body['old_agent_accounts'])
        )
    return items


def admin_file(root, body, items):
    """Writes the list for whoever administers GitHub as a text that stands alone, beside the project (never in it);
    returns its path."""
    path = Path(root).parent / '.factory-records' / Path(root).resolve().name / 'for-whoever-administers-github.txt'
    head = (
        'Kilburn, the software factory for the GitHub repository %s, needs the following from whoever '
        'administers GitHub for it.\n\n' % body.get('repo', '')
    )
    guard.write(path, head + ''.join('%d. %s\n' % (i, x) for i, x in enumerate(items, 1)), keep=True)  # marker too
    return path
