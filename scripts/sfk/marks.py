"""A mark the factory keeps on GitHub: one comment on the page issue that holds a small JSON state, edited in place.

Anything the owner needs to see, or a second computer needs to know, lives here and not in a file on one machine: the
daily summary's "last sent", the cut-over's checklist. A mark is read from the logins given (the one that writes it, or
every account of the factory) and written by the login that runs, so a comment anyone else posts is never believed.
"""

import json

from . import page
from .common import FactoryError


def find(gh, cfg, root, marker, readers):
    """(issue number, comment id, state) of the mark, or (n, None, {}) when it is not there yet. Raises FactoryError
    when no page issue is set: there is nowhere to keep it."""
    n = page.page_issue(root, cfg)
    for c in gh.comments(n):
        body = c.get('body') or ''
        if body.startswith(marker) and ((c.get('user') or {}).get('login') or '').lower() in readers:
            last = gh.comment_last_editor(c['id'])
            if last is not None and last.lower() not in readers:
                continue  # the latest edit is someone else's (a factory write replaces the whole body): not its word
            try:
                state = json.loads(body[len(marker) :].split(' -->')[0])
            except ValueError:
                state = {}
            return n, c['id'], state if isinstance(state, dict) else {}
    return n, None, {}


def write(gh, cfg, root, marker, state, note, readers):
    """Edit the mark in place (a comment the writer owns), or post it the first time."""
    n, cid, _ = find(gh, cfg, root, marker, readers)
    body = '%s%s -->\n%s' % (marker, json.dumps(state, sort_keys=True), note)
    if cid:
        gh.edit_comment(cid, body)
    else:
        gh.comment(n, body)


__all__ = ['find', 'write', 'FactoryError']
