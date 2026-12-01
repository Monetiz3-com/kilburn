"""`factory map ...`: build, show, check. The core's one module calls `main(argv, root)` and nothing else."""

import argparse
import sys

from mapquery import classes, commands, find, reach
from mapquery import say as words

from . import MapError, areas, assemble, gitio, query, render
from . import builder as build_mod


def say(text, end='\n'):
    """Print, never failing on a file name that is not text (bytes git allows are shown as `?`)."""
    sys.stdout.write(text.encode('utf-8', 'replace').decode('utf-8') + end)


def line(text):
    """One line for a person: a control character in a file name cannot break it into two."""
    say(render.plain(text))


def main(argv, root, main='main'):
    p = argparse.ArgumentParser(prog='factory map', description="a computed map of the project's code")
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('build', help='read the code of one commit and keep the map')
    s.add_argument('--commit', metavar='REV', help="the commit to read (default: main's head)")
    s.add_argument('--again', action='store_true', help='build it again even if a map is kept for the commit')
    s = sub.add_parser('show', help='the whole project; or one area; or one file')
    s.add_argument('target', nargs='?')
    s.add_argument('--area', action='store_true', help='the name is an area id, even if a top-level part has that name')
    s.add_argument('--commit', metavar='REV')
    s.add_argument('--from', dest='start', type=int, default=1, metavar='N', help='a long list: start at its Nth row')
    s.add_argument(
        '--match',
        metavar='PATH',
        help='an area: only the files of a path (a file, or a folder) or of a pattern (* ? **); not part of a name',
    )
    s = sub.add_parser(
        'lines', help='how many files and lines some task paths cover (a path, or a pattern with * and **)'
    )
    s.add_argument('paths', nargs='+')
    s.add_argument('--commit', metavar='REV')
    s = sub.add_parser(
        'reach', help='who imports these files, and which tests cover them (it lowers risk, proves nothing)'
    )
    s.add_argument('paths', nargs='+')
    s.add_argument('--commit', metavar='REV')
    s.add_argument('--all', action='store_true', help='list every importer, not the first twenty')
    commands.add(sub)  # find and classes: the questions put to a built map
    s = sub.add_parser('check', help="is a map kept for main's head? exit 0 yes, 1 no")
    s.add_argument('--commit', metavar='REV')
    a = p.parse_args(argv)
    gitio.MAIN = main
    try:
        return COMMANDS[a.cmd](root, a)
    except MapError as e:
        line('map: %s' % e)
        return 2


def head_note(root, a, commit):
    """When the commit mapped is not the one this copy has checked out, say so in one plain line."""
    if not a.commit and gitio.commit_of(root, 'HEAD') != commit:
        line(
            'Note: this copy has commit %s checked out, and that is not the commit mapped above; '
            '`factory map build --commit HEAD` maps it.' % gitio.commit_of(root, 'HEAD')[:12]
        )


def cmd_build(root, a):
    commit, name = gitio.resolve(root, a.commit)
    why = gitio.which(name, a.commit) + ('' if a.commit else '; use --commit for another')
    if not a.again and build_mod.kept(root, commit):  # the same commit gives the same bytes: nothing to write
        line(
            'The map for commit %s (%s) is already kept; nothing was done (--again builds it again).'
            % (commit[:12], why)
        )
        head_note(root, a, commit)
        return 0
    r = build_mod.build(root, a.commit)
    line(
        'Map built for commit %s (%s): %s files, of which %s were read now and %s reused from the cache (%s seconds).'
        % (
            r['commit'][:12],
            why,
            '{:,}'.format(r['files']),
            '{:,}'.format(r['read']),
            '{:,}'.format(r['reused']),
            r['seconds'],
        )
    )
    h = r['history']
    line(
        'History: %s.'
        % (
            '%s commits of the last year, %s of them new to the kept list'
            % ('{:,}'.format(h['commits']), '{:,}'.format(h['new']))
            if h['used']
            else 'not read (%s)' % h['reason']
        )
    )
    head_note(root, a, r['commit'])
    return 0


def cmd_show(root, a):
    commit = build_mod.ensure(root, a.commit)
    start = max(a.start, 1) - 1
    keep = (lambda p: query.glob_match(a.match, p.split('/'))) if a.match else None
    if not a.target:
        say(render.top_text(query.top(root, commit), start) if start else query.owner_text(root, commit), end='')
        return 0
    m = query.top(root, commit)
    name = a.target.strip('/')
    members = [x for x in m['areas'] if assemble.groups([x])[0]['name'] == name]
    group = next((g for g in m['groups'] if g['name'] == name), None)
    if group and not a.area:  # a top-level part, with or without the slash: its areas, largest first
        if len(members) == 1:  # a part that is one area is that area
            say(render.area_text(query.area(root, commit, members[0]['id']), start, keep, a.match), end='')
        else:
            say(render.group_text(group, members, start), end='')
        return 0
    found = query.area(root, commit, areas.area_id(a.target)) or query.area(root, commit, a.target)
    if found:  # an area of the same name as a part is reached with --area
        say(render.area_text(found, start, keep, a.match), end='')
        return 0
    f = query.file_record(root, commit, a.target)
    if f:
        say(render.file_text(f), end='')
        return 0
    raise MapError('there is no area or file called %s in commit %s' % (a.target, commit[:12]))


def cmd_lines(root, a):
    commit = build_mod.ensure(root, a.commit)
    m = query.matching(root, commit, a.paths)
    for p, c in m['by_pattern'].items():
        if c['files']:
            line('%s: %s, %s' % (p, render.plural(c['files'], 'file'), render.plural(c['lines'], 'line')))
        else:
            near = m['closest'][p]
            line('%s: matches no file%s' % (p, '; the closest folder is %s' % near if near else ''))
    line(
        'Together %s, %s in files the map read, %s of them code.'
        % (render.plural(m['files'], 'file'), render.plural(m['lines'], 'line'), '{:,}'.format(m['code_lines']))
    )
    if m.get('submodules'):
        line(
            '%s: its code is not in this map and its size is unknown.'
            % render.plural(m['submodules'], 'is a submodule', 'are submodules')
        )
    if m['skipped_files']:
        line(
            '%s of them were not read (copied in, generated or too large); %s at full size, %s of code%s.'
            % (
                m['skipped_files'],
                ('about ' if m['skipped_estimated'] else '') + render.plural(m['skipped_lines'], 'line'),
                '{:,}'.format(m['skipped_code_lines']),
                ' (an estimate from their size)' if m['skipped_estimated'] else '',
            )
        )
    return 0


def cmd_reach(root, a):
    commit = build_mod.ensure(root, a.commit)
    r = reach.reach(root, commit, a.paths, None if a.all else reach.REACH_TOP)
    if r['unmatched'] == a.paths:
        raise MapError('there is no file or folder called %s in commit %s' % (', '.join(a.paths), commit[:12]))
    far = sum(r['outside'].values())
    line(
        '%s %s import %s: %s, %s outside its own area%s.'
        % (
            render.plural(r['importers_total'], 'file'),
            'in total' if r['importers_total'] else '',
            ', '.join(a.paths) if len(a.paths) < 3 else '%d files' % len(a.paths),
            'none found' if not r['importers_total'] else 'listed below',
            far,
            ' in %s' % ', '.join(r['outside']) if r['outside'] else '',
        )
    )
    for i in r['importers']:
        line(
            '  %s (%s)%s%s'
            % (i['path'], i['area'], ', through ' + i['via'] if i.get('via') else '', ', may' * bool(i.get('may')))
        )
    if r['cut']:
        line('  ... the list is cut at %d of %d' % (len(r['importers']), r['importers_total']))
    if r['may_total']:
        line(
            'Marked "may": %d of these import a name declared in more than one file, and the build files do not say '
            'which one they use, so each is listed for every candidate.' % r['may_total']
        )
    for t in r['tests']:
        line('  test: %s (by %s)' % (t['path'], t['by']))
    if not r['tests']:
        line('No test was found for these files, by import or by name; there may be tests it cannot see.')
    if r['cannot_tell']:
        line(
            'For %s it cannot tell: not read closely enough (a language read by name only, or a file left out as '
            'generated or too large), so "none found" means nothing.' % ', '.join(r['cannot_tell'])
        )
    for path, original in r['copies'].items():
        line(
            '%s is a copy of %s: the files above import this very path; ask about %s for the rest.'
            % (path, original, original)
        )
    line('This follows %s.' % r['how'])
    return 0


def cmd_find(root, a):
    commit = build_mod.ensure(root, a.commit)
    for text in words.find_lines(find.find(root, commit, a.words, max(a.limit, 1)), commit, find.MAX_TEXT_HITS):
        line(text)
    return 0


def cmd_classes(root, a):
    for text in words.classes_lines(classes.classes(root, build_mod.ensure(root, a.commit), a.paths, 200)):
        line(text)
    return 0


def cmd_check(root, a):
    commit = gitio.commit_of(root, a.commit)
    if build_mod.kept(root, commit):
        line('A map is kept for commit %s.' % commit[:12])
        return 0
    line('No map is kept for commit %s; `factory map build` makes one.' % commit[:12])
    return 1


COMMANDS = {
    'build': cmd_build,
    'show': cmd_show,
    'lines': cmd_lines,
    'reach': cmd_reach,
    'find': cmd_find,
    'classes': cmd_classes,
    'check': cmd_check,
}
