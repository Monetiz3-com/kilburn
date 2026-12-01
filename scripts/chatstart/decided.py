"""What set-up's summary says the kit decided without asking: one sentence for each thing it found or took as its own
answer, said before anything is written. It words and lists; it decides nothing. The names it needs from set-up are
taken at the call, since set-up imports this module."""

from sfk import leaks

from . import answers as chat_said


def decided_lines(body, asker, root, current, language=None):
    """([(the keys that ask it again, a sentence)], what was seen): what the kit decided without asking, each as "I
    found ... so I will ...", said before anything is written. A key the owner was asked is not listed."""
    from onboarding import wizard

    kind, seen = wizard.detect_project(root)
    models = body['models']
    rows = []

    def add(keys, sentence):
        if not (set(keys) & asker.asked):
            rows.append((keys, sentence))

    add(('project',), seen)
    if body.get('own_keys'):  # the project's own settings, kept: each named, for a misspelling to be seen
        add((), chat_said.own_words(body['own_keys']))
    if asker.defaulted:  # a chat's file left keys out: said, with the keys
        add((), chat_said.default_words(asker.defaulted, asker.prompts))
    if not current.get('repo'):  # a repository the settings already name is not news
        got = 'You said the repository is %s' if (asker.answers or {}).get('repo') else 'I found the repository %s'
        add(('repo',), got % body['repo'] + ', so I will set the factory up for it.')
    add(
        ('builder_model', 'reviewer_model'),
        wizard.firstrun.tools_sentence(
            models['secondary']['family'],
            models['primary']['family'],
            wizard.FAMILIES,
            (asker.answers or {}).get('chat_family'),
        ),
    )
    t = body.get('test_cmd')
    starter = bool(language and t == wizard.STARTERS.get(language))  # the command is the starter's: nothing was found
    add(
        ('language', 'test_cmd') if starter else ('test_cmd',),
        (
            'I will write a small %s starter project with its first test, so the check is %s.'
            % (wizard.NAMES[language], t)
            if starter
            else '%s that your tests run with %s, so I will use that as the check.'
            % (('You said', 'I found')[not (asker.answers or {}).get('test_cmd')], leaks.withhold(t))
        )
        if t
        else 'I did not find how your tests run, so I will start with no check and put it on the list for your '
        'administrator.',
    )
    if body.get('grade_setup_cmd'):
        add(
            ('grade_setup_cmd',),
            '%s that a fresh copy of your project needs its packages installed first, so I will run %s before '
            'the tests.'
            % (
                ('You said', 'I found')[not (asker.answers or {}).get('grade_setup_cmd')],
                leaks.withhold(body['grade_setup_cmd']),
            ),
        )
    add(
        ('parallel', 'max_failures'),
        'I will let %d changes be worked on at once, and give each %d attempts and %d review rounds before the '
        'owner is asked.' % (body.get('parallel', 2), body['max_failures'], body['max_review_rounds']),
    )
    where = 'on a checks machine in the cloud' if body.get('checks_on') == 'machine' else 'on this computer'
    add(('checks_on',), 'I will run tests, merging and deploys %s.' % where)
    return rows, seen
