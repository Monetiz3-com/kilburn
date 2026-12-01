"""freshstart.namesyes: `factory names --yes <digest>`: the owner's yes to the names and old links a plan repeats. It
shows the names once more, asks the owner to type yes at a terminal (a chat has none; an agent's run refuses), and
writes the owner's marked answer for each name (`sfk.answers`), so a later version of the plan holding the same names
is not asked again. What it does not: lift a name on the owner's private list, or say yes to a set that is not the one
shown now."""

from chatstart import endings

from sfk import answers, common, plan


def say_yes(cfg, root, digest, who=''):
    """The line to print after the owner's yes is written."""
    common.refuse_inside_agent('an answer')
    if endings.top(root) is None:
        raise common.FactoryError(
            'This folder is not inside a project (no git folder here or above): run it in the project'
        )
    common.need_terminal()  # a yes is the owner's: with no terminal it is refused at once, before the plan is read
    left = answers.unanswered(cfg, root, plan.pending_text(root))
    if not left or digest != answers.set_digest(left):
        raise common.FactoryError(
            'that line matches no names the plan shows now, so nothing was said yes to: run `factory plan open` again'
        )
    from chatstart import namegroups

    got = namegroups.groups(left, cfg.get('repo') or '', namegroups.tracked(root))
    namegroups.keep(root, got)
    for kind, names in got.items():  # one typed yes for each group
        shown = ', '.join(names) if kind in namegroups.WHOLE else '%d (all in %s)' % (len(names), namegroups.LIST_FILE)
        label = namegroups.LABELS[kind]
        print('%s, not yet said to be private or not: %s' % (label, shown))
        common.owner_asks('say that none of these %d %s is private' % (len(names), label), answers.NAMES_TYPED)
        for n in names:
            answers.record(cfg, root, answers.NAME_ITEM, answers.name_version(n), who)
    return 'Said yes to %d name(s): `factory plan open` goes on.' % len(left)
