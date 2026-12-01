"""`factory oldplan` and `factory comeback`: an old plan made into Kilburn's plan, and the words for tomorrow's chat.
Their parser entries and what they do; both read and word, neither decides what lands."""


def add(sub):
    p = sub.add_parser(
        'oldplan', help='an old plan and task list become the plan: look, take one file, or read evidence'
    )
    p.add_argument('words', nargs='+', help="look; take FILE (the one plan file); evidence FILE (the chat's verdicts)")
    p.add_argument('--pattern', default='', help="take: the owner's own id pattern (a regular expression)")
    p.add_argument('--yes', action='store_true', help='take: your yes to lines written into your own master file')
    p.add_argument('--under', default='', help='take: only the rows under this heading of the file')
    p.add_argument(
        '--renumber', action='store_true', help='take: give the second and later uses of an old id a new one'
    )
    p = sub.add_parser('comeback', help="write the hand-over of a fixed name and print tomorrow's first words")
    p.add_argument('--call', default='', help='the call made at set-up, in words')
    p.add_argument('--next', default='', dest='nxt', help='the next thing the owner does, in words')
    p.add_argument('--tool', default=None, help='the tool this chat is: claude or codex')
    p.add_argument('--tasks', type=int, default=None, help='print what a wave of this many tasks takes, in words')
    p.add_argument('--show', action='store_true', help="print the note as it reads now, with the settings' own mode")


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'oldplan':
        from . import planconvert as pc

        action, files = a.words[0], a.words[1:]
        if action not in ('look', 'take', 'evidence'):
            print('oldplan takes look, take or evidence: %r is none of them.' % action)
            return 1
        if action == 'look':
            print('\n'.join([pc.READS] + pc.listing(pc.look(root, under=(files or [''])[0]))))
        elif action == 'take':
            pc.take(
                root,
                files,
                a.pattern or (cfg or {}).get('id_pattern') or '',
                pc.limit_of((cfg or {}).get('plan_requirements_max')),
                yes=a.yes,
                renumber=a.renumber,
                heading=a.under,
            )
        else:
            pc.evidence(root, (files or [''])[0])
        return 0
    if a.cmd == 'comeback':
        from . import family, handoff

        if a.tasks is not None:
            print(handoff.cost_line(a.tasks))
            return 0
        from pathlib import Path

        from sfk.common import FactoryError, load_config

        from . import endings

        if (here := endings.top(root)) is None:
            print("This folder is not inside a project (no git folder here or above): open the project's own folder.")
            return 1
        if here.resolve() != Path(root).resolve():  # from a folder inside the project: its own root and settings
            root = here
            try:
                cfg = load_config(root)
            except FactoryError:
                cfg = {}
        if a.show:
            print('\n'.join(handoff.show(root, cfg)))
            return 0
        handoff.plain('--tool', a.tool)
        if a.tool and not family.parse(a.tool):
            print('--tool takes claude or codex, one of them: %r is neither.' % a.tool)
            return 1
        print('\n'.join(handoff.write(root, cfg, a.call, a.nxt, family.parse(a.tool))))
        return 0
    return None
