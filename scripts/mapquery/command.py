"""The `map` command: its parser entry, and what it does."""

import argparse


def add(sub):
    s = sub.add_parser(
        'map', help="a computed map of the project's code: build, show, lines, reach, find, classes, ask, check"
    )
    s.add_argument(
        'args',
        nargs=argparse.REMAINDER,
        help="build, show, lines, reach, find, classes, ask or check, then that command's own options",
    )


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'map':
        from sfk import codemap, setupstops
        from sfk.common import FactoryError

        if not {'-h', '--help'} & set(a.args) and (said := setupstops.not_a_project(root)):  # help reads nothing
            raise FactoryError(said)
        return codemap.run(root, a.args, cfg.get('main') or 'main')
    return None
