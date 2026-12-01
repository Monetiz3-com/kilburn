"""Lists the map cuts: how many rows are shown at once, which rows (`window`) and the one plain sentence that says "N of
M" and how to see the rest (`cut_note`)."""

MAX_PARTS, MAX_AREAS, MAX_FILES, MAX_TESTS = 30, 40, 40, 15  # rows shown at once; the rest is paged with `--from`


def window(rows, start, size):
    return rows[start : start + size]


def cut_note(noun, start, size, total, order, command, opens='', matching=False):
    """'' when everything is shown; else "Files 41 to 80 of 100, largest first; `cmd --from 81` shows the next, ..."."""
    if total <= size and not start and not matching:
        return ''
    if start >= total:
        return '%s: there are only %d, so --from %d shows none.' % (noun, total, start + 1)
    first, end = start + 1, min(start + size, total)
    head = '%s %d to %d of %d%s, %s' % (noun, first, end, total, ' that match' if matching else '', order)
    if end >= total:
        return head + ', the last of them.'
    return '%s; `%s --from %d` shows the next%s.' % (head, command, end + 1, ', ' + opens if opens else '')
