"""What the page says to the owner about an item waiting for them: what each choice on a parked card does, and what
approving or holding a plan, a note or a pack lets in. Which choices are allowed and which press counts are decided in
`sfk/flow` and `sfk/decisions`, in the core: this only says it."""

from sfk.words import say

CHOICE_WORDS = {
    'drop': 'drop it for now (nothing more is spent on it, and cards that need it wait)',
    'simpler': 'accept a simpler version (the task is cut smaller and nothing runs meanwhile)',
    'more': 'allow more effort (more tries by the same models, which costs more; once per card)',
    'retry': 'try again (no attempt was used)',
    'restore': 'restore the dropped card it needs (it comes back to the choice it had)',
    'accept': "accept the plan as it stands and land it now, with the checker's questions still open",
}


ADVICE_ACCEPT = "accept this version as it stands (the agent's request is dismissed and the version is not asked again)"
READBACK_ACCEPT = 'accept the read-back as it stands and let the build go on (nothing was checked that it did not show)'


def choice_word(value, state):
    """What a choice does on a parked card: `accept` is a plan's, or a card's own when a review named no blocker."""
    if value == 'accept' and state.get('parked_why') == 'readback':
        return READBACK_ACCEPT
    if value == 'accept' and state.get('parked_why') in ('advisory', 'inherited'):
        return ADVICE_ACCEPT
    return CHOICE_WORDS[value]


APPROVED_SENTENCE = (
    'You approved this exact version, and it has not landed yet. Nothing more is needed from you; taking the '
    'approval back keeps it from landing. '
)
NOTES_SENTENCE = (
    '%d notes about the code are waiting for you. Approving lets them land on main exactly as they are; holding keeps '
    'them from landing. '
)
PACK_SENTENCE = (
    "A pack of your own is waiting for you: %s. Approving lets exactly these files in, as your project's own rules; "
    'holding keeps them out. '
)
PACK_PROVED = (
    'These commands have not been run yet: the server is started and checked when you approve, before the change '
    'lands. '
)
PLAN_SENTENCE = {
    'merge': 'Approving lets this exact version of the plan land on main; holding keeps it from landing. ',
    'held': 'The plan checker still has questions on this exact version. Holding keeps it from landing. ',
    'questions': 'The plan checker still has questions on this exact version. Accepting it as it stands lands it '
    'with the questions open; holding keeps it from landing. ',
}


def wave_tasks(cfg, head):
    """How many tasks the wave files a plan pull request adds hold, read at its exact head; 0 when they cannot be read
    here (the head is not fetched, or a file is not one)."""
    import json

    from sfk import queue
    from sfk.common import FactoryError, git, project_root

    root, base = project_root(), cfg.get('wave_dir') or 'docs/plan'

    def names(ref):
        got = git(root, 'ls-tree', '-r', '--name-only', ref, '--', base, check=False)
        return [] if got.returncode else [x for x in got.stdout.splitlines() if queue.is_wave_file(x)]

    try:
        new = [n for n in names(head) if n not in names('refs/remotes/origin/' + cfg['main'])]
        return sum(len(json.loads(git(root, 'show', '%s:%s' % (head, n)).stdout)['tasks']) for n in new)
    except (FactoryError, KeyError, TypeError, ValueError):
        return 0


def press_sentence(cfg, item):
    """What approving a plan costs when waves come with it, then how the owner presses this item."""
    cost = ''
    if str(item.get('item')).startswith('plan/') and 'approve' in item.get('values', ()):
        from chatstart import handoff  # not at the top: the page reads these words

        n = wave_tasks(cfg, item.get('version') or '')
        cost = (handoff.cost_line(n) if n else handoff.cost_each()) + ' '
    return cost + _press(cfg, item)


def _press(cfg, item):
    """How the owner presses this item, in one sentence that never points to a button that is off: the buttons where
    the page has an address for them, the one command on the owner's own computer where it has none."""
    from sfk import page  # not at the top: the page reads these words

    if page.approve_url(cfg):
        return 'Use the buttons on this page.'
    if cfg.get('approval_public_key') or cfg.get('checks_on') == 'machine':
        return (
            'The buttons are off because the page has no address for them: '
            'run set-up again and give it the address the cloud set-up printed.'
        )
    many = item['values'][0] != 'approve' and len(item['values']) > 1  # a parked card: the owner picks one of several
    return (
        'There are no buttons here: type this yourself in a terminal on the computer that runs the factory '
        '(a chat never runs it for you): `%s`%s. It then asks you to type the name of the item once more, as the '
        'command has it: that shows a person is at the keyboard.'
        % (
            approve_command(item['item'], item['version'], 'VALUE' if many else item['values'][0]),
            ', VALUE being one of ' + ', '.join(item['values']) if many else '',
        )
    )


def approve_command(item, version, value='approve', kit='$KIT'):
    """The one line the owner types to approve (or hold) an item: every page, status and hand-over prints this one."""
    return 'python3 %s/scripts/factory.py approve-local --item %s --version %s --value %s' % (kit, item, version, value)


HALTED = {  # the item of each halt: its title and what the owner reads (`sfk/decisions` decides which stands)
    'team': (
        'The team is stopped',
        say(
            'The team stopped itself because an agent tried something the safety rules block',
            'No agent starts and no card moves until you let it go on',
            'Look at what it tried before you let it go on',
        ),
    ),
    'lander': (
        'Landing is stopped',
        say(
            'Landing stopped because what reached main was not what had been checked',
            'Nothing lands until you let it start again',
            'Have someone look at main before you let it start again',
        ),
    ),
}
MAIN_RED = (  # the item of a main that stayed red: its title and what the owner reads
    'Main is failing its own tests',
    say(
        'Main has failed its own tests twice',
        'Nothing lands until it passes, and the factory does not test it a third time by itself',
        'Fix what it names, or ask for main to be tested again',
    ),
)

HONEST_LIMIT = (
    'A chat that can use your computer can type for you and can read what you can read, so an approval given on this '
    'computer is only as safe as that chat. In real mode your approval is your signed click on the page.'
)
PRACTICE_LINE = (
    'Practice mode does not stop an agent that sets out to read a sign-in on this machine or to approve its own work; '
    "real mode's container is built to stop that; it is tested with scripted tools, not yet run on a real "
    'container tool. Use practice mode on a practice repository only.'
)
NO_MACHINE = (
    'No machine account is named, so no mark the machine makes is believed',
    'Nothing shows as staged, held or ready to land',
    'Run set-up again and name the login the machine runs as',
)
RECORDS_NOTE = (  # on the page when the owner's records cannot be copied in: an approval given may be among them
    "The owner's approval records could not be read (the sync command failed%s). "
    'An approval already given does not count until they can be read, so nothing that waits on one will land. '
    'Check the approval_sync command and the network, and the next pass reads them again.'
)

CHOICE_LABELS = {
    'drop': 'Drop it for now',
    'simpler': 'Accept a simpler version',
    'more': 'Allow more effort',
    'retry': 'Try again',
    'accept': 'Accept and land it as it stands',
    'restore': 'Restore the dropped card',
}
