"""The owner's paragraph about the code, said from the reader's own numbers. What the map says decides nothing; whether
the map is on is `sfk/codemap.on`, in the core."""

import codemap
from sfk import codemap as kit
from sfk.common import FactoryError, git

NOT_MAPPED = 'The code has not been mapped yet; it is mapped the next time a plan is checked or work starts.'


def first_paragraph(text):
    return ' '.join((text or '').split('\n\n')[0].split())


def built(root, cfg):
    """The owner's sentences about the code, for main's head: the first paragraph of the reader's own text (how many
    areas, the largest by code, those with no test found, how much was not read). '' when the map is off or the reader
    cannot say. This BUILDS the map when it is not kept (only what changed is read again): set-up and adoption ask it,
    the page never does (`paragraph`)."""
    if not kit.on(cfg, root):
        return ''
    return first_paragraph(kit.ask(root, 'refs/remotes/origin/' + cfg['main'], 'owner_text'))


def paragraph(root, cfg):
    """The same sentences for the page, which must never start a build: the newest kept map of the last fifty landings,
    with how long ago it was mapped, and `NOT_MAPPED` when none is kept or the reader is not here. A failure that is not
    one of those is said as a failure, never as "not mapped"."""
    if not kit.on(cfg, root):
        return ''
    ref = 'refs/remotes/origin/' + cfg['main']
    try:
        r = str(kit.home(root))
        landings = git(r, 'rev-list', '--first-parent', '-n', '51', codemap.resolve_commit(r, ref)).stdout.split()
        ago = next((i for i, c in enumerate(landings) if codemap.owner_text(r, c)), 0)  # head, else newest kept
        text, seen = codemap.owner_text(r, landings[ago]), landings[ago][:7]
    except (ImportError, OSError, codemap.MapError, FactoryError):  # no reader, no repository, no such commit
        return NOT_MAPPED
    except Exception as e:  # noqa: BLE001  (the page still posts; it says what failed)
        return 'The code map could not be read (%s).' % type(e).__name__
    if not text:
        return NOT_MAPPED
    if ago:
        return '%s (As of %s, %d landing%s ago; the new head is mapped when a plan is checked or work starts.)' % (
            first_paragraph(text), seen, ago, 's' * (ago > 1)
        )  # fmt: skip
    return first_paragraph(text)
