"""Prints the table of the first-day walk's known faults: for each mark, its reason, its test, and whether it still
fails at this tip. Run: `python3 tests/firstday_marks.py` (it runs the walks, about three minutes). Exit 1 when a
mark is stale (its test passes: the fault is fixed, remove the mark). With `--strict`: exit 1 when ANY mark stands,
still failing or stale, and say "N first-day faults are still marked: ..." (a release carries none: `known_fault`
reports success either way, so only this exit status shows a tree is clean)."""

import sys

import _paths  # noqa: F401  (puts scripts/ on the import path)

from firstday_steps import marks_table


def main(argv):
    table, stale = marks_table()
    print(table)
    if '--strict' in argv:
        marked = [x for x in table.split('\n') if x.startswith(('STILL FAILS', 'FIXED'))]
        if marked:
            print('%d first-day faults are still marked: %s' % (len(marked), '; '.join(x.split()[-1] for x in marked)))
            return 1
        return 0
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
