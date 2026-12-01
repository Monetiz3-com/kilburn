"""What stops the queue, in plain words for the page. Which task is held and which problem stops the plan as a whole
is worked out by `sfk/queue.py` (`stops`); this only says it."""

from sfk import queue, words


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
