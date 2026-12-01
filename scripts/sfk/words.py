"""One owner-facing message in three plain sentences: what happened, what it means, what to do next. A setting's or
variable's name may follow in brackets; it never leads. A reason is words, a version only in brackets."""


def say(happened, means, todo):
    """The three parts as one line. Each part is one sentence and ends with a full stop."""
    return ' '.join(part.strip().rstrip('.') + '.' for part in (happened, means, todo))


def ago(stamp):
    """A time stamp the way an owner reads it: how long ago, and the local clock time ("2 hours ago, at 14:05"). A
    stamp that cannot be read is said not to be known."""
    from datetime import datetime, timezone

    from .common import now

    try:
        then = datetime.strptime(str(stamp), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        return 'at a time that is not known'
    seconds = max(0, int((now() - then).total_seconds()))
    for size, unit in ((86400, 'day'), (3600, 'hour'), (60, 'minute')):
        if seconds >= size:
            n = seconds // size
            span = '%d %s%s ago' % (n, unit, '' if n == 1 else 's')
            break
    else:
        span = 'just now'
    return '%s, at %s' % (span, then.astimezone().strftime('%H:%M on %d %b'))


def settings_unusable(why):
    """What the owner reads when a setting cannot be used: the one sentence set-up, doctor and every command say."""
    from chatstart import endings
    from freshstart import unknown  # at the call: it reads the settings through this module

    return unknown.said(why) or say(
        'Something in your settings cannot be used (%s)' % why,
        'The factory will not start until it is fixed',
        'If it is a misspelling of a setting, correct the spelling first; else run set-up, which keeps a setting of '
        'your own' + endings.key_advice()
        if 'is not a setting the kit knows' in why
        else 'Run set-up again and correct that answer',
    )


def problem(*parts):
    """A doctor line that is a problem: the three sentences of `say` after the word PROBLEM."""
    return 'PROBLEM ' + say(*parts)


def three(message, means, todo):
    """`message` as it is when it already has three sentences, else it with `means` and `todo` added."""
    parts = [x for x in message.replace('. ', '.\n').split('\n') if x.strip()]
    return message if len(parts) >= 3 else say(message, means, todo)
