"""`factory precheck` (the check before set-up) and `factory practice` (what the practice run has shown): the command
line's one door into each, its parser entry and what it does. Precheck needs no settings; practice reads them. The
module imports nothing of the kit until it runs."""

import os
from pathlib import Path


def add(sub):
    from . import practice

    practice.add(sub)
    p = sub.add_parser('precheck', help='before set-up: what this computer and this folder hold, said plainly')
    p.add_argument(
        '--kit', default=None, metavar='ADDRESS', help='only: is the kit the repository and commit the address names'
    )
    p.add_argument(
        '--kit-dev', action='store_true', help='only: say that this copy of the kit is not a published version'
    )
    p.add_argument(
        '--owner-says-go-on',
        action='store_true',
        help='you, the chat, report that the owner said go on to what is loaded everywhere (the kit does not check who '
        'said it; it does not lift a block for a file it could not read)',
    )
    p.add_argument('--loaded', default=None, metavar='FILES,HOOKS,RULES', help='how many your tool loaded, as stated')
    p.add_argument('--template', action='store_true', help='print the answers file place and a template of every key')
    p.add_argument(
        '--private-names', default=None, metavar='NAMES', help="keep the owner's private names, comma separated"
    )
    p.add_argument(
        '--repeated', default=None, metavar='FILE', help='the names and links a file repeats, shown before a post'
    )
    p.add_argument('--tool', default=None, help='the tool this chat is, as the chat states it: claude or codex')
    from . import commands

    commands.add(sub)


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd in ('oldplan', 'comeback'):
        from . import commands

        return commands.run(a, root, cfg, ready, runner_gh, merge_gh)
    if a.cmd == 'practice':
        from sfk import __version__

        from . import practice

        return practice.go(a, root, cfg, runner_gh, ready, __version__)
    if a.cmd != 'precheck':
        return None
    from . import answers, family, namefold, names, precheck

    if getattr(a, 'private_names', None) is not None:
        keep, said = names.prepare(names.parse(a.private_names))
        new = names.store(root, keep)
        many = len([x for x in new if not namefold._is_drop(x)])
        shown = [
            'Kept %d new private name(s) in the list the privacy scan reads; git is told to leave it alone.' % many
        ]
        print('\n'.join(said + shown * bool(many or not new) + namefold.drops_told(root, new)))
        return 1 if any('too short' in x for x in said) else 0
    if getattr(a, 'repeated', None):
        from sfk import leaks

        got = names.lines(Path(a.repeated).read_text(errors='replace', encoding='utf-8'), leaks.listed_terms(root))
        print('\n'.join(got))
        return 1 if got[0].startswith('REFUSED') else 0
    if getattr(a, 'template', False):
        print('\n'.join(answers.template_lines(root)))
        return 0

    if getattr(a, 'kit', None) is not None and getattr(a, 'kit_dev', False):
        print(precheck.KIT_SAY['both'])
        return 1
    if getattr(a, 'kit', None) is not None or getattr(a, 'kit_dev', False):  # the kit's folder, before the rest
        said, bad = precheck.kit_lines(a.kit, dev=getattr(a, 'kit_dev', False))
        print('\n'.join(said))
        return 1 if bad else 0
    loaded = precheck.stated_loaded(getattr(a, 'loaded', None))
    if getattr(a, 'loaded', None) and not loaded:
        print('--loaded takes three whole numbers, FILES,HOOKS,RULES: %r is not that.' % a.loaded)
        return 1
    lines, bad = precheck.report(
        root, dict(os.environ), os.path.expanduser('~'), loaded, getattr(a, 'owner_says_go_on', False)
    )
    chat = family.parse(getattr(a, 'tool', None))
    if getattr(a, 'tool', None) and not chat:
        print('--tool takes claude or codex, one of them: %r is neither.' % a.tool)
        return 1
    if getattr(a, 'owner_says_go_on', False):
        listed = [r[0] for r in precheck.everywhere(os.path.expanduser('~'))]
        lines.append(
            {
                'kept': 'Kept in %s: lines of the shape the kit writes; the file is not a proof of who wrote them.'
                % precheck.REPORTED,
                'none': 'Not recorded: this folder has no `.factory` folder yet (set-up has not run). Run this again, '
                "in the project's folder, once set-up has made it.",
                'link': 'Not recorded: %s or its folder is a link, which the kit does not follow.' % precheck.REPORTED,
                'large': "The record is too large to be the kit's record: nothing is added to it.",
                'nothing': 'Nothing was listed, so nothing is kept.',
                'again': 'The same list is already kept for today in %s.' % precheck.REPORTED,
            }[precheck.record_reported(root, listed)]
        )
    print('\n'.join(lines + family.lines(chat)))
    return 1 if bad else 0
