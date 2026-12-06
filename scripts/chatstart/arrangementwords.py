"""The words of `arrangement`: what stops a day's work and each way out, one line for the way, a line for each thing the
owner decides, and what the way gives up. The names of settings come last, in a line for an engineer."""

from .family import NAMES

HEAD = "No tool may run these jobs of a day's work here: "
VOIDED = '%s since you gave your typed answer that nothing here reaches a cloud, so it no longer stands. '
STOPPED = 'Set-up stopped and wrote nothing. '
MEANS = 'The first card that needs one would go to a person, and nothing else said so'
NONE = 'Choose, when set-up asks which model builds or reviews, a tool that may run here.'
CHOOSE = 'Choose one of these ways, then run set-up again:'
ASK = 'Read this to the owner and ask which they choose; then run set-up again with the answers that go with it:'
TYPED_TITLE = (
    'Only if it is true: say yourself that no command of this project can change or delete anything in a cloud account '
    'or on a server, and that a merge here puts nothing live.'
)
PRACTICE_TITLE = (  # the typed way, first, for a practice project that shows no sign of a deploy
    'If this is a practice project with nothing real in it, say yourself that no command of this project can change or '
    'delete anything in a cloud account or on a server.'
)
PRACTICE_HINT = ' If this is a practice project with nothing real in it, type no.'
WAYS = {  # key: (the way in one line, what the owner does as lines (some need the context), what is given up, engineer)
    'box': (
        "Run the project's agents in a container, where the guard is the container.",
        ('Choose real work when set-up asks.',),
        'nothing; it needs %(box)s installed and answering, which it is',
        'sandbox.runtime, sandbox.image, mode real',
    ),
    'real': (
        'Choose real work.',
        (
            'Answer real when set-up asks whether this is practice or real work, and type the words it asks for.',
            'Type "this computer" when it asks where the agents run.',
        ),
        "the agents run as you, on this computer, with your account's reach, not in a container",
        'mode real, sandbox where this-computer',
    ),
    'typed': (
        TYPED_TITLE,
        (
            'Answer no when set-up asks whether any command of this project, run by an AI here, can change or delete '
            'something in a cloud account or on a server, and type '
            'the words "%(reach)s" when it asks.%(file)s',
        ),
        'you are saying that no command of this project can change or delete anything in a cloud account or on a '
        'server, and that a merge here puts nothing live; if that is wrong, an AI whose guard has not been shown could '
        'do it and nothing here would stop it; %(void)s',
        'destructive_reach no, with its typed record',
    ),
    'one': (
        'Let one tool do both the building and the reviewing.',
        (
            'When set-up lists what it decided (a numbered list, before it asks you to write), tell it you want to '
            'change the AI tools: give the number of the line that begins "I found" and names them.',
            'Name %(tool)s for who builds and who reviews.',
            'Answer yes when it asks whether one model family may do both.',
        ),
        'the second pair of eyes: the model family that wrote the work also checks it; and cards marked risky will be '
        'refused until a second tool or a second reviewing account is added',
        'models, require_two_families false',
    ),
}
REACH = (
    'A model tool whose guard is not yet shown on a real run is allowed only where nothing this project runs can '
    'reach a cloud or a server. %s Can any command of this project, run by an AI here, change or delete something '
    'in a cloud account or on a server? Answer no only if that is not so: you are then asked to type the words, and '
    'the record covers the exact text of the files that look like a deploy.%s%s Press Enter to keep it as yes'
)
CONTAINER = (
    'Or an engineer can prepare a container for the agents (a container program, here %s, and an image named in the '
    "project's settings): run set-up again after that and choose real work, and the container is then the guard."
)
FILE_NO = ' A no written in an answers file is not that record: only your own typed words are.'
NOT_KEPT = (
    'Your typed words are not kept: nothing is written before the yes; run set-up again with the arrangement you '
    'choose. '
)
REACH_BAD = 'answer no, or press Enter'


def found(tools, signs, files, unread=False):
    """What was found that counts as a way to a cloud: the tools on the path and the files that look like a deploy; or,
    where nothing was found because the scan was cut or could not read, that."""
    got = (['the cloud tools ' + ', '.join(tools)] if tools else []) + (
        ['files that look like a deploy: ' + ', '.join(signs)] if signs else []
    )
    if got:
        return 'I found %s.' % ' and '.join(got)
    return NOT_READ if unread else 'You answered that it can.'


NOT_READ = 'I could not read all the files of this project, so I cannot tell whether a command of it reaches a cloud.'


CHAT_TOOL = 'This is the tool this chat is, so prefer it where you can choose.'
OTHER_TOOL = 'This is not the tool this chat is (%(chat)s).'
MORE = {
    'box': (
        'When set-up asks where the agents run, press Enter and give %(box)s as the container program and an image '
        'with python3, git and the model tools (you build it): set-up asks for both, and keeps what is named.',
    ),
    'typed': ('Answer no when it asks whether a merge puts anything live, and type "no, nothing goes live here".',),
}


VOID = (
    'the record is void when the files that look like a deploy change (it covers the exact text of the %(files)s '
    'of them; factory fresh --look names the first)'
)
NO_FILE = 'this project has no file that looks like a deploy: the record stands until one appears'


def way(names, ctx):
    """One way out (the keys of the changes together) as lines of text: its title (a typed record always last, and
    always said as conditional), what the owner does, what is given up, and a line for an engineer."""
    keys = ['one' if k in NAMES else k for k in names]
    ctx = dict(ctx, tool=next((NAMES[k] for k in names if k in NAMES), ''))
    ctx['void'] = (VOID if ctx['files'] != '0' else NO_FILE) % ctx
    chat = [CHAT_TOOL if ctx['tool'] == ctx.get('chat') else OTHER_TOOL] if ctx.get('chat') and 'one' in keys else []
    more = {'box': not ctx['ready'], 'typed': ctx['live']}  # what a state adds to the way's own lines
    plain = ' and '.join(WAYS[k][0].rstrip('.').lower() for k in keys if k != 'typed')
    typed = (PRACTICE_TITLE if ctx.get('first') and keys == ['typed'] else TYPED_TITLE).rstrip('.')
    title = (
        typed
        if 'typed' in keys and not plain
        else plain + (', and ' + typed[0].lower() + typed[1:]) * ('typed' in keys)
    )
    lines = [title[0].upper() + title[1:] + '.']
    for k in keys:
        extra = list(MORE[k]) if more.get(k) else []
        lines += extra + list(WAYS[k][1]) if k == 'box' else list(WAYS[k][1]) + extra  # a container first
    give = [WAYS[k][2] for k in keys if not WAYS[k][2].startswith('nothing')] or [WAYS['box'][2]]
    lines += chat + [
        'What you give up: ' + '; and '.join(give),
        'For an engineer (%s).' % ', '.join(WAYS[k][3] for k in keys),
    ]
    return [x % ctx for x in lines]


def numbered(ways):
    """The ways as lines: a number on the first line of each, the others indented."""
    out = []
    for n, w in enumerate(ways, 1):
        out += ['%d. %s' % (n, w[0])] + [
            '   - ' + x if not x.startswith(('What you', 'For an')) else '   ' + x for x in w[1:]
        ]
    return out
