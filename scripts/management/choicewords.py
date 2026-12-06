"""What the owner is told when a card is parked and what they may choose, and the words of a refused choice. Which
choices are allowed is decided by `sfk/flow.allowed_choices`, and which press is accepted by `sfk/decisions`, both in
the core: this only says it."""

from sfk import decisions
from sfk.flow import KINDS, SIDES, allowed_choices


def ran_words(state, cfg, tries=0):
    """What was actually tried before a card was parked, in words. `tries`: the builds made before its re-cut, when it
    had one (the counters were reset by it)."""
    side = state.get('parked') if state.get('parked') in SIDES else 'build'
    tries = tries or min(state.get(SIDES[side][0], 0), cfg['max_failures']) or cfg['max_failures']
    out = ['%d %s by one AI model' % (tries, 'try' if tries == 1 else 'tries')]
    if side == 'build' and state.get('recut_used'):
        out.append('a re-cut of the task by the planning side')
    if state.get('other_' + side):
        out.append('one more try by a different AI model')
    return ', '.join(out[:-1]) + (' and ' if len(out) > 1 else '') + out[-1]


def how(n, state, cfg, word):
    """One choice's parenthesis: the page, or (a page with no buttons) the page's own command for this choice."""
    from sfk import page

    from . import pagewords

    buttons = page.approve_url(cfg) or cfg.get('approval_public_key') or cfg.get('checks_on') == 'machine'
    if not cfg.get('page_issue') or buttons:
        return 'choose it on the page'
    return 'the page has no buttons here: type `%s` in a terminal on the computer that runs the factory' % (
        pagewords.approve_command('card/%d' % n, decisions.version_of(n, state), word)
    )


def choices_text(n, state, cfg, tries=0):
    """The plain choice put to a person when a card is parked: for attempts used up, three choices (a choice that is
    no longer allowed is not offered); for a wait that ran past its deadline, two."""
    line = lambda word, text: '- %s (%s)' % (text, how(n, state, cfg, word))  # noqa: E731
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
    if state.get('parked_why') == 'readback':
        return (
            "The builder's read-back named callers that the code on main does not show, even when it was asked twice; "
            'no attempt was used. You choose:\n'
            + drop
            + '\n'
            + line(
                'accept',
                'Accept it as it stands. The build goes on; nothing was checked that the read-back did not show.',
            )
        )
    if state.get('parked_why') in ('advisory', 'inherited'):
        said = (
            'A defect found while reviewing this card belongs to work it builds on, not to this card'
            if state.get('parked_why') == 'inherited'
            else 'A review of this card asked for changes but named no blocker'
        )
        return (
            said
            + '; no attempt was used. You choose:\n'
            + '\n'.join(
                [
                    drop,
                    line(
                        'accept',
                        "Accept this version as it stands. The agent's request is dismissed (a person's never is), "
                        'this version is not asked again, and the card goes on to the merge.',
                    ),
                ]
            )
        )
    if state.get('parked_why') == 'closed':
        return 'A pull request of this card was %s. You choose:\n' % (state.get('closed_why') or 'closed') + '\n'.join(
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
        return arrangement_text(cfg, n, state) + '\n' + drop
    if state.get('parked_why') == 'planless':
        return (
            "This card's task is not found in the plan on main (%s), so nothing is built from it. Put the task back or "
            'fix the plan, then you choose:\n' % (state.get('wait_why') or 'moved or gone')
        ) + '\n'.join(
            [drop, line('retry', 'Try again. The card is checked against the plan again; no attempt was used.')]
        )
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
        else 'This card did not get done after %s. You choose:\n' % ran_words(state, cfg, tries)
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


def arrangement_text(cfg, n=0, state=None):
    """A card whose job no tool may run here is not the card's fault: what stops it, each way out that would let every
    job run (asked of the core again), then `retry` and `drop`. Simpler and more are not offered: neither would help."""
    from chatstart import arrangement
    from chatstart.arrangementwords import numbered

    from sfk.common import project_root

    head, out = arrangement.says(cfg, project_root())
    return (
        'This card did not run, and it is not at fault: the tools set for this project do not let its job run here, '
        'and it has used no try of its own. %s\n%s\nWhen that is changed you choose:\n- Retry (%s). '
        'The card runs again.'
        % (
            head or 'Nothing stops its job now, so retry will run it.',
            '\n'.join(numbered(out)) or '',
            how(n, state or {}, cfg, 'retry'),
        )
    )
