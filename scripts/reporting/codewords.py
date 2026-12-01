"""The doctor's line about the code, with the same numbers as the page's paragraph (`codemap/ownerwords.py`). It says
what the reader counted and decides nothing; whether the map is on is `sfk/codemap.on`, in the core."""

from sfk import codemap as kit


def counted_note(t):
    """', and N% of it (Scala) only counted by size and never read' for the doctor's line, or '' when all was read."""
    try:
        from mapquery import say

        names, lines, share = say.counted_only(t)
    except Exception:  # noqa: BLE001  (no reader: nothing is said)
        return ''
    if not names or not lines:
        return ''
    return ', %s of it (%s) only counted by size and never read' % (
        '%d%%' % round(share * 100) if round(share * 100) else 'under 1%',
        ', '.join(names),
    )


def unread_note(t):
    """'; the map could not read tsconfig.json: the reach of TypeScript files under . cannot be told' or ''."""
    got = (t.get('limits') or {}).get('unread_configs') or []
    return '; the map could not read %s: the reach of TypeScript files under %s cannot be told' % (
        ', '.join(got[:3]),
        ', '.join(sorted({c.rpartition('/')[0] or 'the project root' for c in got[:3]})),
    ) if got else ''  # fmt: skip


def one_line(root, cfg):
    """The doctor's line with the same numbers as `paragraph` ('' when there is none)."""
    t = kit.ask(root, 'refs/remotes/origin/' + cfg['main'], 'top') if kit.on(cfg, root) else None
    if not t:
        return ''
    langs, skipped = (
        t['totals'].get('languages') or {},
        sum(v.get('files', 0) for v in (t.get('skipped') or {}).values()),
    )
    return (
        'info    the code: %d areas, about %s lines of code%s; %d with no tests found; %d files not read closely%s'
        % (
            len(t['areas']),
            format(t['totals'].get('code_lines', 0), ','),
            counted_note(t),
            sum(bool(a.get('code_files')) and a.get('has_tests') is False for a in t['areas']),
            skipped + sum((v.get('how') or {}).get('size', 0) for v in langs.values()),
            unread_note(t),
        )
    )
