"""The owner's answers on the way to set-up: the yes parser, the answers file's place and template, and the words that
keep an owner from being steered into practice mode on a real project. It words and parses; what refuses is core."""

import json
import re
import tempfile
from pathlib import Path

YES = frozenset('y yes yeah yep yup ok okay sure fine correct'.split())
NO = frozenset('n no nope nah'.split())
ASK_AGAIN = 'I did not catch that. Answer yes or no, in your own words if you like (yes, ok, sure, no, nope).'
# said in the owner's own typed words, never from a file: each is the owner's yes or choice, and a chat wrote the file
TYPED = (
    'where',
    'gates_unproven_ok',
    'deploy_goes_live',
    'deploy_vouch',  # the owner's own check over a scan cut by its budget: typed words, never a file's
    'write',
    'publish',
    'mode',
    'merger_real',  # the account that lands real work, asked at a terminal when the first answer was the owner's own
    'understood',  # the yes to "I understand this has not run for real", asked when the mode is real
    'one_family_ok',
    'reach_here',  # the owner's no to reaching a cloud, asked where the guard of a tool is not shown
    'hide_old_files',
    'accounts_ok',  # a file may still say no, to stop; it never says yes
    'repo_same',  # the remote is the repository the owner named
    'accounts_pool',  # two accounts, not three: a weaker arrangement, the owner's own choice
    'first_commit',  # the empty first commit of an empty repository
)
KIT_DECIDES = (  # asked of nobody: the kit works each out from the project, or leaves it off; none is in the template
    'approval_public_key approval_sync approve_url format_cmd gate_server_ready gate_server_start gate_server_stop '
    'grade_setup_cmd id_pattern old_queue_handover old_queue_label old_queue_workflow org page_address risk_extra '
    'secret_cmd services summary_cmd test_timeout_minutes'.split()
)
AGAIN = (  # said with a refusal the owner can correct, when the answers came from a file
    ' Nothing was written, so the answers file is kept: correct the one this refusal is about as it says and run '
    'set-up again. (A file that holds what looks like a secret is deleted at once, and set-up says so.)'
)
KEPT = (
    'The answers file was kept, because set-up refused before it wrote anything: correct the answer named above and '
    'run it again. It is deleted when set-up ends.'
)
LANDER_REAL = (
    'The account or app that lands work in real work: its own account, never your own sign-in, which the machine must '
    'never hold'
)
LANDER_OWN = (
    'setup: The account or app that lands work (answer "merger"): real work needs its own landing account, the one '
    'that lands work: the machine must never hold your own sign-in'
)
ROLE_CLASH = 'that login already has another role: each role needs its own account, so give a different login'
POOL_OWN = (
    'setup: with two accounts, real work needs an account for account two that is not the one you sign in with, '
    'because the machine holds its sign-in (three GitHub identities in all: yours, and two that the machine and the '
    'agents hold). Two accounts with your own login as account two is for practice mode. Nothing was written.'
)
AGENT_OWN = (
    'setup: in real work the %s account is held by the machine or an agent, so it must not be your own sign-in: give '
    'it another account. Nothing was written.'
)
NO_COMMIT = (
    'setup: you said the repository already holds work, but it has no commit yet, so there is nothing for me to '
    'read: commit that work first and run set-up again, or answer new if the repository is to start empty. Nothing was '
    'written.'
)
NEEDS_PROJECT = (
    'The answers file has no "project": answer existing if the repository already holds work to keep, new if it is '
    'empty. I do not choose that for you, so nothing was written.'
)
KEPT_RULE = 'keep_rule:'  # a key that starts so is the owner's too: carry this rule of an old file
NEGATIONS = frozenset(
    "not don't dont never but however cannot can't wont won't without except stop wait later unless hold cancel "
    'nevermind rather'.split()
)  # a word after a yes that takes it back, or leaves it open: the owner is asked again
KEYS = {  # the keys of the answers file that an owner answers, each with what it is
    'repo': 'owner/name of the GitHub repository',
    'merger': 'GitHub login that lands work (not the builder, the reviewer or the owner)',
    'builder': 'GitHub login the building AI acts as',
    'reviewer': 'GitHub login the reviewing AI acts as (not the builder)',
    'runner': 'GitHub login the runner acts as',
    'logins_in': 'config',
    'mode': 'practice or real (typed by the owner: never from this file)',
    'understood': 'y or n, asked when the mode is real (typed by the owner: never from this file)',
    'owners': 'the name each owner approves under (no spaces, commas between several)',
    'about': 'one sentence on what a new project is for',
    'test_cmd': 'the command that runs the tests',
    'gate_profile': 'the test tool the project uses, when its files do not show it (python-pytest, ts-jest, maven ...)',
    'one_family_ok': 'y or n: one AI family on both sides (typed by the owner: never from this file)',
    'reach_here': 'no: nothing here reaches a cloud (typed by the owner: never from this file)',
    'revise': 'y or n',
    'write': 'y or n, the default is n (typed by the owner: never from this file)',
    'publish': 'y or n (typed by the owner: never from this file)',
    'doctor': 'y or n',
    'destructive_reach': "yes, no or not sure (a no is kept only when typed; a file's no is kept as not sure)",
    'repo_same': 'y or n: the remote is the repository named (typed by the owner: never from this file)',
    'deploy_vouch': 'I have checked: nothing here goes live (typed by the owner over a cut scan: never from this file)',
    'sandbox_runtime': 'docker or podman: the container runtime of real work, asked when real work has no container',
    'sandbox_image': 'the image the agents of real work run in (python3, git and the model tools; you build it)',
    'accounts_pool': 'y or n: two accounts, not three (typed by the owner: never from this file)',
    'first_commit': 'y or n: make the first commit of an empty repository (typed by the owner: never from this file)',
    'accounts_ok': 'y or n: the table of which account runs what is right (the default is y)',
    'private_names': 'names that must never be posted, separated by commas, or none',
    'loaded': 'FILES,HOOKS,RULES: how many the chat says its tool loaded (stated, never measured)',
    'tool': 'claude or codex: the tool this chat is, as the chat states it',
    'project': 'existing if the repository already holds work to keep, new if it is empty (required)',
    'builder_model': 'claude or gpt (or the tool: claude-code, codex): the family that writes specs and builds code',
    'reviewer_model': 'claude or gpt (or the tool: claude-code, codex): the family that reviews, the other by default',
    'checks_on': "computer, practice or machine: where the project's checks run",
    'language': 'the starter language of a new project (python, node, ...)',
    'parallel': 'how many cards may be worked on at once',
}


def first_word(text):
    found = re.findall(r'[a-z]+', str(text).lower())
    return found[0] if found else ''


def yes(text):
    """True for a yes, False for a no, None for neither. The first word decides ("yes pls", "nope"), unless a later
    word disagrees or negates it ("yes, but no"): then nothing is decided and the owner is asked again."""
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", re.sub('[\u2018\u2019\u02bc\x60\u00b4]', "'", str(text).lower()))
    first = words[0] if words else ''
    rest = words[1:]
    if first in YES:  # more than three words after a yes is not a plain yes: ask again
        return None if len(rest) > 3 or any(w in NO or w in NEGATIONS for w in rest) else True
    if first in NO:
        return None if any(w in YES for w in rest) else False
    return None


def check(value):
    """The wizard's check of a yes/no question: None when it is an answer, else the plain words to ask again."""
    return None if yes(value) is not None else ASK_AGAIN


def place(root):
    """The one place for the answers file: beside the project, never inside it, and never holding a secret."""
    here = Path(root).resolve()
    return here.parent / 'kilburn-answers' / (here.name + '.json')


def template():
    """The answers file as text with every key; an owner's answer is typed into it, a secret never is."""
    return json.dumps({k: '' for k in KEYS}, indent=2) + '\n'


def finish(path, secret):
    """What set-up says when it ends and has been given the answers file `path`, and what it does to it: deletes it,
    run or refused, when it is a plain file (never through a link) in the place `place` gives or in the temp folder; any
    other file is left, and the owner is told to delete it. `secret` is whether it holds what looks like a secret."""
    p, warn = Path(path), ' It held what looks like a secret: revoke that secret.' if secret else ''
    low = Path(tempfile.gettempdir()).resolve()
    here = p.parent.name == 'kilburn-answers' or low in p.resolve().parents
    if p.is_symlink() or p.parent.is_symlink() or not here:
        return (
            'Your answers file %s was left where it is: set-up deletes only a file in the folder it names or in the '
            'temp folder, so delete it yourself.%s' % (path, warn)
        )
    other = ' (another name of this file, if you made one, is not touched)' * (p.stat().st_nlink > 1)
    try:
        p.unlink()
    except OSError as e:
        return 'The answers file could not be deleted (%s): delete it yourself, now.%s' % (e.strerror, warn)
    return 'The answers file was deleted.' + other + warn


def plain_name(key, prompt=''):
    """A question in plain words, for the answer a file left out: its prompt up to the first bracket or colon, else the
    key with its underscores taken out."""
    said = re.split(r'\s*[(:,]', str(prompt or ''))[0].strip()
    return (said[:1].lower() + said[1:])[:70] if said else str(key).replace('_', ' ')


def default_words(keys, prompts=None):
    """What set-up says in its summary of the answers the file left out: the kit used its own for each, named in words
    (the first eight, and how many more)."""
    names = sorted({plain_name(k, (prompts or {}).get(k)) for k in keys})
    more = ' and %d more' % (len(names) - 8) if len(names) > 8 else ''
    return 'The answers file did not give an answer to: %s%s, so the kit used its own answer for each.' % (
        '; '.join(names[:8]),
        more,
    )


def own_words(keys):
    """What set-up says in its summary of the settings of the project's own that it keeps."""
    return (
        'Kept as yours, and not read by the factory: %s. If one is a misspelling of a setting, correct it and run '
        'set-up again.' % ', '.join(keys)
    )


PRACTICE_OWN = (
    'In practice mode your own login (%s) lands work and is also the name you approve under, as the first-hour guide '
    'says; real work needs the account that lands work to be another one.'
)


def owner_clash(name, roles):
    """The refusal of a name to approve under that an AI account already holds: which roles, and what follows."""
    held = ' and '.join(sorted(set(roles))) or 'an AI'
    return (
        "%s is an account the AIs use (it is the %s account): an approval under it would be an AI's own, so the name "
        'you approve under must be another, such as "owner"' % (name, held)
    )


def suggest_owner(value):
    """A name for an owner's name with a space in it, or '' when it needs none."""
    names = [x.strip() for x in str(value).split(',') if x.strip()]
    return ','.join(re.sub(r'\s+', '-', x.lower()) for x in names) if any(' ' in x for x in names) else ''


def typed_refusals(answers):
    """A sentence for each key of an answers file that only the owner's own typed words may give: the file is refused
    for it, whatever it says (a chat wrote the file; its yes is not the owner's)."""
    return [
        'The answer "%s" must be typed by you, the owner, in your own words: an answers file cannot give it, so it is '
        'refused.' % k
        for k in typed_in(answers)
    ]


def typed_in(answers):
    """The keys of an answers file that only the owner's typed words may give."""
    return sorted(
        k
        for k, v in (answers or {}).items()
        if (k in TYPED or k.startswith(KEPT_RULE))
        and v not in (None, '')
        and not (k == 'accounts_ok' and yes(v) is False)
    )


def live_no_refused(answer, signs, typed):
    """Words refusing a "no" to "does a merge go live by itself" when the scan found signs of a deploy and the "no"
    did not come as the owner's own typed words (an answers file, or the chat, is not that)."""
    if signs and yes(answer) is False and not typed:
        return (
            'This project shows signs of a deploy (%s): say no in your own typed words, not from a file.'
            % ', '.join(signs)
        )
    return ''


def landing_words(have):
    """What is said when the account that lands work is asked, first: with none, real work waits."""
    if have:
        return ''
    return (
        'Real work needs an account of its own that lands it: your own sign-in is never used for that. Without one, '
        'real work waits: make one, or stop here. Practice mode is not the safe choice.'
    )


ONE_ACCOUNT = 'One account in every role is refused by design.'
NO_LEAVE = 'practice mode is not left and real work does not begin'  # the page and the skill say these words too


def opening(accounts, terminal):
    """What the owner is told at once, with the first questions: the words the page and the skill repeat."""
    said = []
    if accounts < 3:
        said.append(
            'Practice mode needs two GitHub accounts at least; three is the stronger arrangement '
            '(docs/TWO-ACCOUNTS.md) and you have %d; the demo (`factory demo`) needs none. %s' % (accounts, ONE_ACCOUNT)
        )
    if not terminal:
        said.append(
            'Approving needs a terminal window on your computer; if you have none, %s; the demo needs none.' % NO_LEAVE
        )
    return said


def mode_line(mode, chosen):
    return 'mode: %s%s' % (mode, '' if chosen else ' (you did not choose)')


def unknown_login(role):
    return 'No login is set for the %s. Create the account on GitHub and give me its login; I do not invent one.' % role


def template_lines(root):
    """What `factory precheck --template` prints: the place, who runs which line, and the template."""
    f = place(root)
    return [
        'The answers file goes at %s: outside the project, and it never holds a token or a password.' % f,
        'You write each answer into it as the owner gives it, then show the owner every answer in plain words. The '
        'owner runs `factory setup --answers %s` (you never do), and set-up deletes the file when it ends, run or '
        'refused, if it is in that place or in the temp folder: a file you keep in either on purpose is deleted too, '
        'so keep yours elsewhere.' % f,
        "The words that need the owner's own typing (%s) are never taken from this file." % ', '.join(TYPED),
        'The kit decides these from the project, and says so in its summary when it used its own answer: %s. Give one '
        'only to change it.' % ', '.join(KIT_DECIDES),
        template().rstrip(),
    ]
