"""What the owner is told when a card is parked and what they may choose, and the words of a refused choice. Which
choices are allowed is decided by `sfk/flow.allowed_choices`, and which press is accepted by `sfk/decisions`, both in
the core: this only says it."""

from sfk import decisions
from sfk.flow import KINDS, SIDES, allowed_choices


def ran_words(state, cfg):
    """What was actually tried before a card was parked, in words."""
    side = state.get('parked') if state.get('parked') in SIDES else 'build'
    tries = min(state.get(SIDES[side][0], 0), cfg['max_failures']) or cfg['max_failures']
    out = ['%d %s by one AI model' % (tries, 'try' if tries == 1 else 'tries')]
    if side == 'build' and state.get('recut_used'):
        out.append('a re-cut of the task by the planning side')
    if state.get('other_' + side):
        out.append('one more try by a different AI model')
    return ', '.join(out[:-1]) + (' and ' if len(out) > 1 else '') + out[-1]


def choices_text(n, state, cfg):
    """The plain choice put to a person when a card is parked: for attempts used up, three choices (a choice that is
    no longer allowed is not offered); for a wait that ran past its deadline, two."""
    line = lambda word, text: '- %s (choose it on the page)' % text  # noqa: E731
    drop = line(
        'drop',
        'Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need it wait.',
    )
    if state.get('parked_why') == 'dropped_dep':
        deps = ', '.join('#%s' % d for d in state.get('dropped_deps') or [])
        return 'This card needs %s, which was dropped, so it cannot be built. You choose:\n' % deps + '\n'.join(
            [
                line('drop', 'Drop it too. This card is closed as dropped and nothing more is spent on it.'),
                line(
                    'restore',
                    'Restore %s. The dropped work comes back to the choice it had, and this card goes on.' % deps,
                ),
            ]
        )
    if state.get('parked_why') == 'closed':
        return 'A pull request of this card was closed by hand. You choose:\n' + '\n'.join(
            [drop, line('retry', 'Try again. The card builds again on a new pull request; no attempt was used.')]
        )
    if state.get('parked_why') == 'blocked':
        return (
            "The kit's own guard stopped a run of this card (%s), and not the card's work, so no attempt was used. "
            'You choose:\n' % (state.get('blocked_why') or 'a block')
        ) + '\n'.join([drop, line('retry', 'Try again. The card runs again; no attempt was used.')])
    if state.get('parked_why') == 'unguarded':
        head = 'A review of this card was made by a run that did not finish its guard check, so it is not counted. '
        return (
            head
            + 'You choose:\n'
            + '\n'.join(
                [drop, line('retry', 'Run this review again. It runs on the same pull request; no attempt was used.')]
            )
        )
    if state.get('parked_why') == 'arrangement':
        return arrangement_text(cfg) + '\n' + drop
    if state.get('parked_why') == 'wait':
        return 'This card has not run: it waited for %s for more than %d minutes. Fix that, then you choose:\n' % (
            state.get('wait_why') or 'something outside the task',
            cfg['wait_deadline_minutes'],
        ) + '\n'.join([drop, line('retry', 'Try again. The card runs again; no attempt was used.')])  # the page's order
    if state.get('parked_why') == 'plan':
        return 'The plan checker still has questions after %d checked rounds. You choose:\n' % cfg[
            'plan_rounds_notice'
        ] + '\n'.join(
            [drop]  # the page's order: drop, accept, more
            + (
                [
                    line(
                        'accept',
                        'Accept the plan as it stands, with the questions open. It still needs your approval of that '
                        'exact version before it lands.',
                    )
                ]
                if 'accept' in allowed_choices(state, cfg)
                else []
            )
            + [line('more', 'Keep going. Six more rounds with the plan checker; the plan stays open.')]
        )
    more = line(
        'more',
        'Allow more effort. It gets %d more tries by the same models, which costs more and may fail the same way. '
        'This can be used once per card.' % cfg['max_failures'],
    )
    simpler = line(
        'simpler',
        'Accept a simpler version. The task is cut smaller before anything is built again; until then the card '
        'waits and nothing runs. This is the recommended choice.',
    )
    offered = allowed_choices(state, cfg)
    rows = [drop] + ([simpler] if 'simpler' in offered else []) + ([more] if 'more' in offered else [])
    one = (KINDS.get(state.get('kind')) or {}).get('then') in ('person', 'change')  # one try, no second model
    head = (
        'This card did not get done on its one try. You choose:\n'
        if one
        else 'This card did not get done after %s. You choose:\n' % ran_words(state, cfg)
    )
    return head + '\n'.join(rows)


def refusal_text(choice, why, mark):
    """The comment that says the owner's choice was refused, and the park (`mark`, from `decisions.park_mark`) it was
    refused for, so it is not tried again (the marker is the core's: `decisions.refused_marker`)."""
    return "Factory: the owner's choice %s was refused: %s\n\n%s" % (
        choice,
        why,
        decisions.refused_marker(choice, mark),
    )


def repair_words(card):
    """What the owner is told to do about a staging that failed twice: wait for the machine's card (`card`, the open
    one for it, or None), or try again."""
    if card:
        return (
            "The machine's card %d is the fix: wait for it. Try again runs this same version once more, which only "
            'helps when the failure was outside the code, such as a service that was down.' % card['number']
        )
    return 'Try again runs it once more.'


def arrangement_text(cfg):
    """A card whose job no tool may run here is not the card's fault: what stops it, each way out that would let every
    job run (asked of the core again), then `retry` and `drop`. Simpler and more are not offered: neither would help."""
    from chatstart import arrangement
    from chatstart.arrangementwords import numbered

    from sfk.common import project_root

    head, out = arrangement.says(cfg, project_root())
    return (
        'This card did not run, and it is not at fault: the tools set for this project do not let its job run here, '
        'and it has used no try of its own. %s\n%s\nWhen that is changed you choose:\n- Retry (choose it on the page). '
        'The card runs again.'
        % (head or 'Nothing stops its job now, so retry will run it.', '\n'.join(numbered(out)) or '')
    )
