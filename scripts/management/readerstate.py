"""Whether the inbox's reader could run on the last pass, kept on this computer where the page is drawn: a reader that
could not run is said on the page ("3 messages wait: the reader could not run: why"), never left as silence."""

from pathlib import Path

from hostos import textio

FILE = '.factory/state/inbox-reader.txt'


def record(root, reason):
    """Keep why the reader could not run on this pass; with no reason, forget an earlier one."""
    path = Path(root, FILE)
    if not reason:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, ' '.join(str(reason).split())[:300] + '\n')


def line(root, waiting):
    """The page's sentence when messages wait for a reader that could not run, else ''."""
    try:
        why = Path(root, FILE).read_text(encoding='utf-8').strip() if root else ''
    except OSError:
        return ''
    return (
        'There %s %d message%s waiting: the reader could not run: %s'
        % (
            'is' if waiting == 1 else 'are',
            waiting,
            's'[: waiting != 1],
            why,
        )
        if why and waiting
        else ''
    )
