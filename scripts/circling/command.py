"""`factory drill`: the command line's one door into the drill: its parser entry, and what it does."""


def add(sub):
    sub.add_parser(
        'drill',
        help='what this computer keeps for the project, and what losing each piece would cost (it only lists: '
        'the wipe case on a throwaway clone is not built)',
    )


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'drill':
        from . import drill

        print('\n'.join(drill.report(root, cfg)))
        return 0
    return None
