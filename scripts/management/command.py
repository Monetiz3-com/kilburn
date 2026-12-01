"""The roster, and the owner's controls at a terminal: pause, first, other, halt, and resume (its own words end a
pause, none lifts the halt a security block set). Each press is a record the runner reads at its next tick
(`controls.py`)."""

import sys

CONTROLS = (
    ('pause', 'stop a card, a role, a side or everything from starting runs'),
    ('first', 'let this card take the next free place'),
    ('halt', 'stop everything: nothing starts and nothing lands until you resume'),
    ('other', 'let the other family run this card'),
)
WORDS = 'card 3, role builder or side primary (nothing: everything); first and other take a card number'
WHO = 'the name you decide under (needed only with more than one owner)'


def add(sub):
    s = sub.add_parser('handover', help='write the hand-over of a conversation, or start a new chat from one')
    s.add_argument('action', choices=['write', 'start'], help='write one, or print the first prompt of a new chat')
    s.add_argument('name', help='write: the conversation, in a word; start: the name of the hand-over')
    s.add_argument('--side', default='planning', help='the side the conversation was on (written in the header)')
    s.add_argument('--tool', default='', help='the chat tool it was in (written in the header)')
    s.add_argument(
        '--transcript',
        default='',
        help="the chat tool's own transcript, by a NAME: a path of this computer is refused (start one with ~/)",
    )
    s.add_argument('--saved', default='', help='the file of messages the tool adapter saved, one message per line')
    s.add_argument('--keep', type=int, default=20, help='how many of the last messages the local half keeps')
    sub.add_parser('roster', help='who runs now, what finished lately, what waits and why, the controls in force')
    s = sub.add_parser('resume', help='an owner lets the team start again after a security block, or ends a pause')
    s.add_argument(
        'words',
        nargs='*',
        help="nothing: starts the team again after a stop; everything: ends the whole team's pause; "
        'card 3, role builder or side primary: ends that pause',
    )
    s.add_argument('--who', default='', help=WHO)
    for word, what in CONTROLS:
        s = sub.add_parser(word, help='an owner: ' + what)
        s.add_argument('words', nargs='*', help=WORDS)
        s.add_argument('--who', default='', help=WHO)


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'handover':
        from . import handover

        if a.action == 'start':
            from chatstart import handoff

            if said := handoff.refresh(root, cfg):  # a stale note for tomorrow is written again, as set-up writes it
                print(said, file=sys.stderr)
            print(handover.start(root, cfg, a.name), end='')
            return 0
        from inbox import source

        open_items = source.open_lines(lambda: runner_gh(ready(cfg)), cfg)
        name, shown, local = handover.write(
            root, cfg, a.name, a.side, a.tool, a.transcript, a.saved, a.keep, inbox=open_items
        )
        print('hand-over %s: %s (for main, by a plan pull request) and %s (this computer only)' % (name, shown, local))
        return 0
    if a.cmd == 'records':  # `verify` and `export`
        from . import export

        return export.run(a, root, cfg)
    if a.cmd == 'roster':
        from management import roster, rosterwords

        for line in rosterwords.lines(roster.rows(runner_gh(ready(cfg)), cfg, root)):
            print(line)
        return 0
    if a.cmd not in ('resume',) + tuple(w for w, _ in CONTROLS):
        return None
    from commandline import refusals

    from sfk import records
    from sfk.common import FactoryError, config_path

    from . import controls

    if not config_path(root).is_file():
        raise FactoryError(refusals.no_settings())
    if a.cmd != 'resume' or a.words:
        print(controls.press(cfg, root, a.cmd, a.words, a.who, gh=lambda: runner_gh(cfg)))
        if a.cmd == 'halt':
            print(controls.hold_now(lambda: runner_gh(cfg), cfg, root))
    else:
        controls.resume_words(runner_gh(cfg), cfg, root, records.Records(records.records_dir(cfg, root)), a.who)
    return 0
