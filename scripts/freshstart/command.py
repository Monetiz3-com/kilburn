"""`factory fresh`: the command line's one door into the take-over of a project. `--look` reads the project and says
what Kilburn would do, writing nothing; `--state NEW_HOME` says a take-over's state record in plain words. The
module imports nothing of the kit until it runs."""

import os
from pathlib import Path


def add(sub):
    p = sub.add_parser('fresh', help='what Kilburn would do with a project that has its own way of working')
    p.add_argument(
        '--look', action='store_true', help='read the project and say what I found and would do: writes nothing'
    )
    p.add_argument('what', nargs='?', choices=['uninstall'], help='uninstall: list what the kit made, with each undo')
    p.add_argument(
        '--undo',
        metavar='NUMBER:TOKEN[,NUMBER:TOKEN...]',
        help='with uninstall: remove those items in one run (the owner, at a terminal, who types the first token once)',
    )
    p.add_argument(
        '--plan', metavar='NAME', help='the name of the plan the look printed: --yes carries out that plan only'
    )
    p.add_argument('--yes', action='store_true', help='your yes to the plan --look printed: carry it out')
    p.add_argument('--records', metavar='PLACE', help='with --yes for a new home: where your yes is kept for this run')
    p.add_argument('--state', metavar='NEW_HOME', help="say a take-over's state record in plain words")
    p.add_argument('--answers', metavar='FILE', help='a file of answers, instead of being asked')
    p.add_argument('--folder', metavar='DIR', help='where a new home would be made (default: beside this folder)')
    p.add_argument('--repo-name', metavar='NAME', help="the new private repository's name (default: the folder's name)")
    p.add_argument('--must-stay', action='store_true', help='the repository must stay where it is')
    p.add_argument(
        '--new-home', action='store_true', help='say "new home" at a terminal when a deploy cannot be stopped'
    )
    p = sub.add_parser('names', help='an owner: say yes to the repeated names a plan shows (typed at a terminal)')
    p.add_argument('--yes', required=True, metavar='DIGEST', help='the set of names `plan open` printed')
    p.add_argument('--who', default='', help='the name you decide under (needed only with more than one owner)')


def report(home):
    """The state record of the take-over at `home` in plain words, and whether an unfinished one sits beside it. Every
    word taken from the record is shown without control characters."""
    from . import newhome, steps
    from .newhome import plain

    home, out = Path(home), []
    rec, why = newhome.record(home)
    if newhome.marker_path(home.resolve()).exists() and not rec:
        out.append('An earlier take-over did not finish here: its marker is still beside the new home.')
    if why:
        return out + [why]
    out += [
        'The take-over into %s:' % plain(home.resolve()),
        '  from the old project at commit %s' % plain(rec['commit']),
    ]
    for name in steps.STEPS:
        step = rec['steps'].get(name) or {'result': 'not reached yet'}
        out.append('  %s: %s (%s)' % (name, 'done' if step.get('done') is True else 'waiting', plain(step['result'])))
    out.append('  left out of the copy: %d file(s), list hash %s' % (len(rec['left_out']), rec['left_out_hash'][:12]))
    why_n = {}
    for why in rec['left_out'].values():
        why_n[why] = why_n.get(why, 0) + 1
    for why, n in sorted(why_n.items(), key=lambda x: (-x[1], x[0])):  # the reasons, with their counts
        out.append('    %d under: %s' % (n, plain(newhome.CAUSES.get(why, why or 'no reason kept'))))
    rec['left_out'] and out.append("  each file and its reason: in the plan's file and in what your yes showed")
    secrets = sorted(x for x, why in rec['left_out'].items() if why == 'secret')  # the ones the owner may add by hand
    if secrets:
        out.append('  left out, %s (%d files):' % (newhome.CAUSES['secret'], len(secrets)))
        out += ['    ' + plain(x) for x in secrets]
        out.append('  ' + newhome.KEEP_BACK)
    out += ['  not copied, uncommitted in the old folder: %s' % plain(', '.join(rec['dirty']))] * bool(rec['dirty'])
    out.append('This record is a report of what the kit did here, not a proof.')
    return out


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'names':  # the owner's yes to the repeated names a plan shows
        from . import namesyes

        print(namesyes.say_yes(cfg, root, a.yes, a.who))
        return 0
    if a.cmd != 'fresh':
        return None
    if a.look or a.yes:
        from . import repo

        repo.git_stop()  # before the look: with no git every question would answer "no history"
        if a.yes and '/' not in str(cfg.get('repo', '')):  # before anything is read: a yes needs the settings
            from . import callwords, look

            print(
                callwords.SETTINGS_WAIT + '; then run this again.' if look.waiting_pr(root) else callwords.NO_SETTINGS
            )
            return 1
    if a.look:
        from . import looking

        return looking.run(a, root, cfg)
    if a.yes:
        from . import carry

        return carry.yes(a, root, cfg, ready, runner_gh)
    if a.what == 'uninstall':
        return going_back(a.undo, root, cfg, runner_gh)
    if not a.state:
        print('Say what to do: --look reads the project; --state NEW_HOME says where a take-over stands.')
        return 1
    lines = report(a.state)
    print('\n'.join(lines))
    return 1 if lines[-1].startswith(('There is no take-over', 'The record is not', 'This is not this')) else 0


def remove_all(items, common):
    """`fresh uninstall --undo all`: the items the kit can show it made are listed, the owner types `all` once, and
    each is removed as `--undo` removes one (verified again, said before it goes); the rest (GitHub, the records, the
    owner's own files) are named last as the commands the owner runs, never run here."""
    from . import uninstall

    mine = [x for x in items if x.sure and x.path is not None]
    if not mine:
        print('There is nothing here for the kit to remove.')
        return 0
    print('These %d items will be removed:' % len(mine))
    print('\n'.join('%d. %s' % (x.slot, uninstall.say(x)) for x in mine))
    common.owner_asks('remove all %d items listed above' % len(mine), 'all')
    failed = 0
    for item in mine:
        print('Removing %s ...' % uninstall.say_what(item), flush=True)
        try:
            print(uninstall.undo(item), flush=True)
        except (
            common.FactoryError,
            OSError,
        ) as e:  # one that changed or the disk refuses is left, said; the rest go on
            print('not removed: %s' % e)
            failed += 1
    rest = [x for x in items if x not in mine]
    rest and print(
        'Left for you (the kit never runs these):\n' + '\n'.join('%d. %s' % (x.slot, uninstall.say(x)) for x in rest)
    )
    return 1 if failed else 0


def going_back(undo, root, cfg, gh):
    """`fresh uninstall`: the list, changing nothing, is open to anyone; `--undo NUMBER:TOKEN` removes one item and
    is the owner's: refused inside an agent's run and without a terminal, and the owner types the token."""
    from sfk import common

    from . import uninstall

    if undo:
        common.refuse_inside_agent('fresh uninstall --undo')
    var = (cfg.get('tokens') or {}).get('runner') or ''
    signed = callable(gh) and (bool(os.environ.get(var)) or common.run(['gh', 'auth', 'status']).returncode == 0)
    why = (
        ''
        if callable(gh) and signed
        else 'run `gh auth login` to let it look%s, then list again' % (' (or set %s)' % var if var else '')
    )  # noqa: E501
    try:  # GitHub is only read; through the runner's token if there is one, else through the login `gh` holds
        items = uninstall.listing(root, cfg, Path.home(), gh(cfg) if callable(gh) and signed else None, why)
    except (common.FactoryError, KeyError, OSError) as e:
        why = 'it could not be asked (%s): run `gh auth login`, then list again' % ' '.join(str(e).split())[:120]
        items = uninstall.listing(root, cfg, Path.home(), None, why)
    if not undo:
        print('\n'.join('%d. %s' % (x.slot, uninstall.say(x)) for x in items))
        can = any(x.sure and x.path is not None for x in items)
        print(
            'Nothing was removed. '
            + (
                'To remove one item: factory fresh uninstall --undo NUMBER:TOKEN (its token is shown in brackets); '
                'to remove every item the kit made: factory fresh uninstall --undo all'
                if can
                else 'There is nothing here for the kit to remove.'
            )  # noqa: E501
        )
        return 0
    if (
        undo.strip() == 'all'
    ):  # everything the kit can show it made: the list first, one typed word, each verified again
        return remove_all(items, common)
    asked = [
        x.partition(':')[::2] for x in undo.split(',') if x.strip()
    ]  # several in one run: one look, one typed token
    found = [next((x for x in items if str(x.slot) == n and uninstall.token(x) == w), None) for n, w in asked]
    if not found or None in found:  # a number never moves: another token means another item
        bad = next((n for (n, _), x in zip(asked, found) if x is None), undo)
        print('refused: item %s is not in the list now with that token; list it again' % bad)
        return 1
    common.owner_asks('remove %s' % ('this item' if len(found) == 1 else 'these %d items' % len(found)), asked[0][1])
    for item in found:  # said before each one: a big removal is not silent
        print('Removing %s ...' % uninstall.say_what(item), flush=True)
        print(uninstall.undo(item), flush=True)
    return 0
