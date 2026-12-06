"""Writing a file of the project's own without following a link and without ever leaving it cut short: the path and each
folder on it must lead nowhere outside the project, the file must be one of its own (no link, no second name), and the
new bytes are written beside it and renamed over it, so that a failed write leaves the old file whole. It reads and
writes one file; whether to write is decided in the core."""

import errno
import os
from pathlib import Path

from hostos import safeopen

from sfk import common


def refusal(root, rel):
    """'' when `rel` (a path in the project) may be written, else the sentence that says why not."""
    try:
        path = common.tree_path(root, rel)
        if os.path.lexists(path):
            os.close(common._regular(path, os.O_RDONLY))
    except common.TreeLink:
        return (
            '%s is a link, lies behind a link, or has a second name: the kit writes into no file it does not own, so '
            'nothing was written. Make it a plain file of this project first.' % rel
        )
    return ''


def unwritable(root, rel):
    """'' or the sentence for a file the owner made read-only."""
    path = Path(root, rel)
    if path.exists() and not path.stat().st_mode & 0o200:
        return '%s is not writable: nothing written. Make it writable first.' % rel
    return ''


def write(root, rel, data, expect=None, readonly_ok=False):
    """Write `data` (bytes, or text as UTF-8) to `rel` of the project: beside it first, then renamed over it. `expect`
    (bytes) is what the owner's file held when it was read: a different file now is refused, nothing is written. A file
    the owner made read-only is refused too, unless `readonly_ok` (the kit's own read-only copies)."""
    if why := refusal(root, rel):
        raise common.FactoryError(why)
    path = Path(root, rel)
    if not readonly_ok and (why := unwritable(root, rel)):
        raise common.FactoryError(why)
    tmp = path.with_name(path.name + '.kit-tmp')
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
        if tmp.is_dir():
            raise common.FactoryError(
                '%s is a folder: the kit needs that name to write %s; nothing written.' % (tmp.name, rel)
            )
        tmp.unlink(missing_ok=True)
        fd = safeopen.open_file(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(data if isinstance(data, bytes) else data.encode())
        os.chmod(tmp, mode)
        if expect is not None and (not path.exists() or path.read_bytes() != expect):
            raise common.FactoryError(
                'the file changed while you answered: nothing was written; run it again (%s)' % rel
            )
        os.replace(tmp, path)
    except OSError as e:
        long = e.errno == errno.ENAMETOOLONG
        raise common.FactoryError(
            '%s could not be written (%s): nothing written.'
            % (rel, 'its name is too long for the kit to add its temporary suffix' if long else e.strerror or 'error')
        ) from None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _split(root, path):
    """(folder, name) to write `path` in: its place in the project when it is spelled inside it, else (a temporary
    folder of the kit's own) its own folder. Judged by the spelling: a link is never looked through here."""
    here, top = os.path.abspath(path), os.path.abspath(root)
    rel = os.path.relpath(here, top)
    return (
        (top, rel)
        if rel != '..' and not rel.startswith('..' + os.sep)
        else (os.path.dirname(here), os.path.basename(here))
    )


def check(root, path):
    """Refuse, in the sentence, a file the kit is about to write or format that is a link, lies behind one or has a
    second name."""
    if why := refusal(*_split(root, path)) or unwritable(*_split(root, path)):
        raise common.FactoryError(why)


def put(root, path, data, **kw):
    """`write` for a path as a caller holds it (absolute, or under the project's root)."""
    write(*_split(root, path), data, **kw)
