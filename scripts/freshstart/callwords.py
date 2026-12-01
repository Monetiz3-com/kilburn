"""The words of Kilburn's call, in plain sentences for an owner: one for each answer, one for every reason key and
one for every duty key that `sfk.freshcall.fresh_call` can return. A test binds them to the table: a key the
table can return
has a sentence here, a sentence here has a key in the table. A reason that carries a detail (a file's name) says it with
`%s`; a key that begins `unreadable:` is spoken by `UNREADABLE`."""

from .newhome import plain

ANSWERS = {
    'ask': 'I do not know from what is here whether to start new or to stay, so I need you to say what this folder is.',
    'new': 'This is a new project. I will ask what you want to build before I write anything.',
    'in_place': 'Stay where the project is and keep its history; nothing is moved.',
    'new_home': (
        'Make a new home: a new private repository that holds a verified copy of the code at one point of its history. '
        'The old repository is not touched.'
    ),
    'question': (
        'Yes or no to a new home is yours to say. In the new home %s; in place a merge may go live, guarded by the '
        'hazard line, the list of commands an agent may not run, and a watching period until you have seen it. '
        'Staying in place is what happens unless you say "new home".'
    ),
}
NOWHERE = 'a merge goes live nowhere until an engineer connects it, and the work does not ship'
KEPT = 'these hosted workflows come along and may run on GitHub: %s'
DISAGREE = 'The facts disagree: %s But something of an old way, or your wish to stay, was also found, so you decide.'
UNKNOWN = 'an entry Kilburn does not know'
UNREADABLE = 'I could not read "%s" in this project, so I did not guess: I ask you instead of taking it as safe.'
REASONS = {
    'notes_only': 'Everything here is notes or web pages, so I do not know whether this is a project.',
    'archive': "The only thing here is the kit's own archive, which is not your project.",
    'empty': 'The folder is empty.',
    'no_history': 'The folder is under git but has no history, no remote and no code.',
    'not_git': 'This folder holds files but is not under git, so it has no history to keep.',
    'healthy': 'It is small, and I found no deploy sign, no timed job, no older install and no hooks that act.',
    'harmless': "Your old instruction files are few and small: they are hidden from the factory's agents.",
    'must_stay': 'You said the repository must stay where it is.',
    'older_install': 'An older install of this kit is here, with its own settings.',
    'timed_job_writes': 'A job on a timer that I could not show harmless (it may write to the project): %s.',
    'merge_hooks': 'The project has hooks that act when work is merged or sent.',
    'checks_read_instruction_files': "The project's own checks read its old instruction files.",
    'deploy_sign': 'Something here looks like it deploys: %s.',
    'outside_wiring': 'A deploy is wired outside the repository, where no file here shows it.',
    'large': 'The old way of working is large.',
}
DUTIES = {
    'git_first': 'I do: start git here and say so before anything is written; none of your files is committed.',
    'keep_visible': "I do: hide them from the factory's agents and offer you their plain style rules; nothing else.",
    'every_gate': 'I do: keep every check on, whatever the old way allowed.',
    'older_install': (
        'I do: upgrade the older install in place: the settings this version knows are kept as they are, and I ask '
        'them again in set-up next.'
    ),
    'timed_job_writes': 'The administrator does: stop the timed job (%s) before work begins; it may write beside it.',
    'merge_hooks': "I do: hide the old hooks from the kit's agents; the project's own hooks stay for people.",
    'checks_read_instruction_files': 'I do: hide the old instruction files; the old checks run only in the full copy.',
    'deploy_sign': 'You do: answer once whether a merge here goes live by itself; I record it and show a warning line.',
    'outside_wiring': 'The administrator does: name what outside the repository deploys it, and who stops it.',
    'large': 'I do: leave the old way out of each work area, count the disk, and watch until you have seen it work.',
    'old_tests': (
        'The administrator does: retire or update these tests of the older install: they read the files it left and '
        'fail once those change: %s.'
    ),
}


def answer(key, kept=()):
    """The sentence for an answer; the question says what a new home does with hosted workflows that are kept."""
    text = ANSWERS[key]
    return text % (KEPT % ', '.join(map(plain, kept)) if kept else NOWHERE) if '%s' in text else text


def reason(key, detail=''):
    """One plain sentence for a reason key (`detail` fills a `%s`, else it is left out); a name is cleaned."""
    if key.startswith('unreadable:'):
        return UNREADABLE % plain(key.split(':', 1)[1])
    if key.startswith('disagree:'):
        return DISAGREE % reason(key.split(':', 1)[1])
    text = OUTSIDE_SEEN if key == 'outside_wiring' and detail else REASONS.get(key, UNKNOWN)
    return text % (plain(detail) or 'not named') if '%s' in text else text


def duty(key, detail=''):
    text = DUTIES.get(key, UNKNOWN)
    return text % (plain(detail) or 'not named') if '%s' in text else text


LABELS = {
    'files': 'files in the folder (tracked ones, and new ones that git does not ignore)',
    'notes_only': 'all of them notes or web pages',
    'archive': "the kit's own archive is here",
    'git': 'the folder is under git',
    'commits': 'commits of history',
    'origin': 'a remote repository is set',
    'source': "files in a language of code (by the kit's table: shell and SQL too)",
    'older_install': 'an older install of this kit',
    'timed_job_writes': 'a job on a timer that could not be shown harmless',
    'merge_hooks': 'hooks that act when work is merged or sent',
    'checks_read_instruction_files': 'checks that read the old instruction files',
    'deploy_sign': 'a sign that something deploys',
    'outside_wiring': 'a deploy wired outside the repository',
    'old_files': 'files of the old way of working',
    'old_bytes': 'bytes of the old way of working',
    'harmless': 'only a few small instruction files',
    'new_repo': 'a new private repository may be made',
    'must_stay': 'the repository must stay',
    'typed_new_home': 'you typed "new home"',
}
NEXT = {
    'ask': 'Tell me what this folder is, then look again: factory fresh --look',
    'new': 'To start the project: factory setup',
    'in_place': 'To stay in place with these duties: factory fresh --yes',
    'new_home': 'To make the new home: factory fresh --yes',
    'question': 'To stay in place: factory fresh --yes. To choose a new home instead: factory fresh --look --new-home',
}

NO_SETTINGS = 'No settings are on this project yet: run set-up first (factory setup), then run this again.'
SETTINGS_WAIT = (
    'The settings wait in the pull request set-up opened, not merged yet: merge it (the page says how), pull main'
)
FIX_FIRST = 'The yes would refuse these settings (%s): run set-up again to correct them first. Then: '
LOOK_AGAIN = 'run the look again, which prints the line to type: factory fresh --look'
OR_NEW_HOME = '. To choose a new home instead: factory fresh --look --new-home'
NEW_PROJECT_WORD = (
    'The folder is empty, so it may be a new project, and only your word makes it one: put `project: new` (or '
    '`project: existing`) in the answers file and look again: factory fresh --look --answers FILE'
)
READING = 'Reading the project, its history and what its origin holds (a large project takes a minute or more) ...'
GIT_FIRST = 'Run `git init` here yourself (nothing is written until then). Then: '
TOUCHED = (
    'Never touched: the old repository, its remotes, its deploy wiring, its issues and pull requests, or any file it '
    'tracks. Nothing is written in the old folder'
    ' unless you say yes to the note that the project moved.'
)
RESUME = 'To go on later, give the same records place again: %s'
RECORDS_PLACE = (  # the old project's settings name no records folder: the yes is kept where the owner names it
    'Your yes is kept in %s, beside the new home, with your own key, in no repository: you name it again with '
    '--records if this is run again.'
)
SET_UP_FIRST = 'No settings are on this project yet, so first: factory setup. Then: '


def value(v):
    """A fact's value in words: None is "could not be read", never a guess."""
    if type(v) is int and v >= 10**9:  # what `older.commits` says of a copy that holds only part of the history
        return 'this copy holds only part of the history, so there are more than I can count'
    return 'could not be read' if v is None else ('yes' if v is True else 'no' if v is False else str(v))


OUTSIDE_SEEN = 'These files describe a build that starts on a push: %s.'
TIMED_RUNS = 'Note: these jobs on a timer only run checks or reports, as far as their steps show: %s.'
KEEP_TIMED = (
    'To keep a job on a timer on purpose, name it in the settings as timers_checked after looking at its file; '
    'set-up prints each entry ready to copy.'
)
SKIPPED = '%d instruction files under dependency, generated or fixture folders were not counted.'
NOT_SEEN = (
    'Timers set anywhere but in GitHub workflows and infrastructure code are not looked for: a crontab, a systemd '
    "timer, a hosting service's own cron setting, another build service's schedule, a serverless schedule and a timer "
    'set in code are not seen, and the kit does not stop them.'
)
TIMED_WHY = 'Why a job on a timer could not be shown harmless: %s.'
TIMED_OUTSIDE = 'Timer rules defined outside GitHub (in infrastructure code): the kit does not stop these: %s.'
SAID_NO = (
    'You said no deploy is wired outside the repository. I take your word, and say what the files show: they describe '
    'a build that starts on a push: %s.'
)


def notes(facts, named):
    """The lines that say what the facts leave out: timed jobs that only run, timers outside GitHub, and files that
    contradict an owner's "no" to outside wiring."""
    out = [TIMED_RUNS % plain(named.get('timed_runs', ''))] * bool(named.get('timed_runs'))
    out += [SKIPPED % named.get('skipped_files', 0)] * bool(named.get('skipped_files'))
    out += [NOT_SEEN] * bool(named)
    out += [KEEP_TIMED] * bool(named.get('timed_job_writes'))
    out += [TIMED_WHY % plain(named.get('timed_why', ''))] * bool(named.get('timed_why'))
    out += [TIMED_OUTSIDE % plain(named.get('timed_outside', ''))] * bool(named.get('timed_outside'))
    return out + [SAID_NO % plain(named.get('outside_wiring', ''))] * bool(
        named.get('outside_wiring') and not facts['outside_wiring']
    )
