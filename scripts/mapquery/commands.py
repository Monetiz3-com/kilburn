"""The command line of the two questions put to a built map: `factory map find WORD...` and `factory map classes
PATH...`. The map's own command line (`codemap.cli`) adds them and runs them."""


def add(sub):
    s = sub.add_parser(
        'find', help='where words are in the code: in names, in paths, in text (ranked, bounded, each with its line)'
    )
    s.add_argument('words', nargs='+')
    s.add_argument('--commit', metavar='REV')
    s.add_argument('--limit', type=int, default=50, metavar='N', help='the most hits to list (default 50)')
    s = sub.add_parser('classes', help='what kind of file each named file is: code, document, data, lock, generated')
    s.add_argument('paths', nargs='+')
    s.add_argument('--commit', metavar='REV')
