"""What a task may not name: a size far from the lines it names, more areas than one reviewer holds, a path the team
closed (`closed.json` in a pack, read from main). The code map answers how many lines and areas; this holds the task
to it. The plan check calls it for each task, and says which path is the large one and which areas it counted."""

from teampack import closed, reader

DUMP = 1000  # a data file over this many lines is a dump, not a setting
FLOOR = 2000  # below this many lines a task is never "naming a great deal", whatever it says it changes


def closed_paths(root, ref, cfg):
    """[(pattern, reason)] the packs on main closed to tasks."""
    return closed.paths(reader.files(root, cfg, 'closed', ref))


def task_problems(where, t, m, cfg, shut, made):
    """Problems of one task `t` (`where` is `file:line: task X`) given the map's answer `m` for its paths and `made`,
    its answer for what kind of file each is."""
    from . import queue  # (here, not above: the queue reaches the map's own module)
    from .codemap import plain

    out, code, size = [], m['code_lines'] + m['skipped_code_lines'], t.get('size')
    ratio, most = cfg.get('task_size_ratio') or 0, cfg.get('task_areas_max') or 0
    if ratio and isinstance(size, int) and code > max(FLOOR, size * ratio) and m.get('by_pattern'):
        big = max(sorted(m['by_pattern']), key=lambda p: m['by_pattern'][p]['lines'])
        out.append(
            '%s names %s lines of code but says it changes %d: the largest path is %s (%s lines). Name the part it '
            'changes, or say how much it really changes; a path is a whole file, so if it changes a '
            'little of one large file, the planner asks the owner to approve a higher limit (task_size_ratio, now %d)'
            % (where, format(code, ','), size, plain(big, None), format(m['by_pattern'][big]['lines'], ','), ratio)
        )
    if most and len(m['areas']) > most:
        out.append(
            '%s names %d areas (%s); one reviewer holds %d. Cut it by area'
            % (where, len(m['areas']), ', '.join(plain(a) for a in sorted(m['areas'])), most)
        )
    # data counts when it is a dump (a build or settings file is data too, and a task may change one)
    gen = [
        f
        for f in (made or {}).get('files', [])
        if f['class'] in ('generated', 'lock') or (f['class'] == 'data' and f['lines'] > DUMP)
    ]
    if gen and not str(t.get('regenerates') or '').strip():
        out.append(
            '%s names %s, a %s file%s: what the code makes is changed by changing the code. If the task makes it '
            'again, say how in "regenerates" (the command)'
            % (
                where,
                plain(gen[0]['path'], None),
                gen[0]['class'],
                ' (and %d more such files)' % (len(gen) - 1) * (len(gen) > 1),
            )
        )
    for p in t.get('paths') or []:
        why = next((why for pat, why in shut if queue.overlap(pat, p)), None)
        if why:
            out.append('%s names %s, which the team closed: %s' % (where, plain(p, None), why))
    return out
