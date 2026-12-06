"""What stops the queue, in plain words for the page. Which task is held and which problem stops the plan as a whole
is worked out by `sfk/queue.py` (`stops`); this only says it."""

from sfk import flow, queue, words
from sfk.common import FactoryError


def refusals(root, cfg):
    """What stops the queue, in plain words for the page: a wave file refused as a whole (a cycle, a repeated id, an
    unknown dependency), or a plan on main that does not pass its own check. [] when nothing stops it."""
    held, problems = queue.stops(root, cfg)
    if held and not problems:  # one task at fault holds that task; the others go on
        first = next(iter(held))
        return [
            words.say(
                'Task %s is held%s: %s'
                % (first, ', with %d more' % (len(held) - 1) if len(held) > 1 else '', held[first]),
                'The other tasks open as usual; the held ones open no card until the plan is fixed',
                'Fix the file it names, then open the plan change again',
            )
        ]
    if not problems:
        return []
    return [
        words.say(
            'The plan on main cannot be used: %s' % problems[0],
            'The queue opens no card until it is fixed%s'
            % (', and %d more problems wait behind it' % (len(problems) - 1) if len(problems) > 1 else ''),
            'Fix the file it names, then open the plan change again',
        )
    ]


def closer(gh, number):
    """The login GitHub's events name as the one who last closed issue or pull request `number`, '' when none is named
    or the events cannot be read."""
    try:
        return next(
            (
                ((e.get('actor') or {}).get('login') or '')
                for e in reversed(gh.label_events(number))
                if e.get('event') == 'closed'
            ),
            '',
        )
    except FactoryError:
        return ''


def ours(gh, cfg):
    """The logins of the factory's own accounts, lower case."""
    keys = ('builder', 'reviewer', 'reviewer2', 'merger', 'runner')
    return {gh.login().lower(), *((cfg['accounts'].get(k) or '').lower() for k in keys)} - {''}


def closed_by(gh, cfg, who):
    """'closed by ...' for the login that closed something: one of the factory's own accounts, someone else, or nobody
    named. Never "by hand": nothing here knows that a person did it."""
    if not who:
        return 'closed, and GitHub did not say by whom'
    if who.lower() in ours(gh, cfg):
        return "closed by the factory's account %s" % who
    return "closed by %s, not one of the factory's accounts" % who


def closed_words(gh, cfg, card):
    """What is known of why a card that did not land is closed, from who GitHub's events say closed it. A card marked
    done (a label anyone with triage may set) is said to be closed by the factory only when the closer is its own."""
    who = closer(gh, card['number'])
    if 'stage/done' not in flow.label_names(card):
        return closed_by(gh, cfg, who)
    if who and who.lower() in ours(gh, cfg):
        return 'the factory closed it as done, but its change is not on main'
    return 'marked done (stage/done) and %s' % (closed_by(gh, cfg, who) if who else 'GitHub did not say who closed it')
