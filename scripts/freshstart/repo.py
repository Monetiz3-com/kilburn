"""Which repository set-up, install and `init` act on: the folder's own address, the words when it is not the one the
settings name, and the stops before a question or a write. What decides is `sfk/setupstops.py`; this module prints."""

import json
import os
import re

from sfk import common, setupstops, words
from sfk.common import FactoryError, config_path, hide_login, run

from . import chatside

PUSH_RULES = r'^url\..*\.pushinsteadof$'  # for `git config --get-regexp`: a POSIX expression (a Mac's is not glibc's)
NO_NEEDS_OWNER = (
    'deploy_goes_live is no, but these files can put the project live (%s) and the owner has not typed that nothing '
    'does: a line in a file, the answers file included, is no proof (type the answer at a terminal in set-up; an '
    'answer typed there takes effect when its settings are on main)'
)
READ_FAILED = (
    "I could not read the project's files this time, so I do not know whether your answer still holds: run doctor"
)
FIRST_COMMIT = (
    'I could not read the project from the origin, which holds no commit I could see: push the first commit to the '
    'origin (or fetch it, if it has one), then answer again'
)
CONFIRM_ADDRESS = (
    'I could not read the project from the origin, because its address was not confirmed: confirm the address of '
    'origin in set-up, then answer again'
)
TOO_LARGE = (
    'Your project holds more than one scan of it reads, so I do not know what is in the rest and I do not keep your '
    '"no" over it. The size of a scan can be lowered (FACTORY_SCAN_BYTES), not raised: choose real work, where a '
    '"not sure" is accepted, or give the scan less to read'
)
PRACTICE_CUT = (
    'this project is larger than the scan reads, so I do not know that nothing goes live, and practice mode has no '
    'sandbox: run set-up again and, where it says the project is larger than the scan reads, type your own check (%s), '
    'or choose real work, where "not sure" is accepted'
)
UNREACHED = (
    'I could not reach the origin, so I do not record your answer for files I did not see: try again when the network '
    'is back'
)
NO_NEEDS_SETTINGS = (
    'deploy_goes_live is no, but your own settings run a release after a landing (%s) and the owner has not typed that '
    'nothing goes live: type the answer at a terminal in set-up (a line in a file is no proof)'
)
PRACTICE_RELEASE = (
    'mode is practice, and your own settings run a release after a landing (%s): in practice mode nothing guards what '
    'those commands do. Type your answer in set-up: does a merge here put anything live? Answer no, in your own typed '
    'words, only if the commands touch nothing outside a folder on this computer'
)
PRACTICE_GOES_LIVE = (
    'mode is practice, but a merge here may put the project live (deploy_goes_live is yes or not sure, or the scan '
    'found deploy files): practice mode has no sandbox, so set mode real or record that nothing goes live'
)


def read_failed_words(found):
    """The sentence for a read that failed, with the way forward that fits what failed: an address to confirm, a first
    commit to push, or (a list or a search that failed) the doctor."""
    from freshstart import signscan

    if signscan.NO_ORIGIN_FILES in found and any('confirm' in str(x) and x != signscan.NO_ORIGIN_FILES for x in found):
        return CONFIRM_ADDRESS
    if any(' more files were left' in str(x) for x in found):  # the scan's own budget, not a read that failed
        return TOO_LARGE
    return FIRST_COMMIT if signscan.NO_BRANCH_HERE in found else READ_FAILED


def which_changed(changed):
    """The files added or changed since the owner's answer, as words ("a.yml was added or changed")."""
    names = ', '.join(changed[:3]) + (' and %d more' % (len(changed) - 3)) * (len(changed) > 3)
    return '%s %s added or changed' % (names, 'was' if len(changed) == 1 else 'were')


def no_needs(found, changed=()):
    """The sentence for a "no" over signs that nobody typed: it names the settings that run a release when those are
    the whole of what was found, and the files otherwise; a read that failed says that."""
    from freshstart import deploysigns

    if deploysigns.read_failed(found):
        return read_failed_words(found)
    keys = [x[10:] for x in found if str(x).startswith('settings: ')]
    said = NO_NEEDS_SETTINGS % ', '.join(keys) if len(keys) == len(found) else NO_NEEDS_OWNER % ', '.join(found[:3])
    return (which_changed(list(changed)) + ' since you answered. ') * bool(changed) + said


def partly_read(cfg, root):
    """The sentences for a typed answer that stands only as the owner's own check over a scan that was cut ([]
    otherwise): the "no" over what deploys, and the "no" over what reaches a cloud. Doctor and the page say them for as
    long as they are the ones that hold."""
    from freshstart import deploysigns, signscan
    from sfk import answers, setupstops

    if root is None or 'no' not in (cfg.get('deploy_goes_live'), cfg.get('destructive_reach')):
        return []  # nothing was answered "no": nothing is read for it
    seen = deploysigns.signs(root, cfg)
    if not deploysigns.cut_only(seen):
        return []
    done = signscan.COUNTS
    out = []
    if cfg.get('deploy_goes_live') == 'no' and setupstops.stands(cfg, root, setupstops.VOUCH_ITEM)[0]:
        out.append(
            'Your "no" over what deploys here stands as your own check, marked partly read: the scan read %d of the %d '
            'files that might say whether anything goes live' % (done['read'], done['of'])
        )
    if cfg.get('destructive_reach') == 'no' and setupstops.stands(cfg, root, answers.REACH_ITEM)[0]:
        out.append(
            'Your "no" over what reaches a cloud or a server stands as your own check, marked partly read: the scan '
            'read %d of the %d files that might say whether a command reaches one' % (done['read'], done['of'])
        )
    return out


def practice_stop(cfg, root):
    """The stop for practice mode when a merge may put the project live: when nothing was answered and every entry of
    the scan is a place it could not read, the cause is the network or the origin, not a deploy file."""
    from freshstart import deploysigns

    seen = deploysigns.signs(root, cfg)
    if deploysigns.cut_only(
        seen
    ):  # the scan was cut by its budget: the ways that work are said, never a question unasked
        return PRACTICE_CUT % deploysigns.VOUCH
    found = [] if cfg.get('deploy_goes_live') else seen
    if found and all(str(x).startswith('not read:') for x in found):
        return (
            'I could not read the project from GitHub just now: %s; try again when the network is back' % found[0][10:]
        )
    keys = [x[10:] for x in found if str(x).startswith('settings: ')]
    return PRACTICE_RELEASE % ', '.join(keys) if found and len(keys) == len(found) else PRACTICE_GOES_LIVE


LANDER_NEEDS_HANDLING = (
    'lander is factory, but a merge here may put the project live and no handling of that is recorded: run set-up '
    'and say how it is handled before the factory lands changes'
)
UNREAD = (
    'Set the remote to the address of the repository (`git remote set-url origin https://github.com/owner/name.git`)'
)
START = 'Run `git init` here yourself, then run it again; nothing is written until then'
FOLDERS = {  # why a folder is not the project's: what happened, and what to do
    'home': ('This is your home folder, not a project', 'Open the folder of the project and run it there'),
    'kit': ("This is the kit's own folder, not a project", 'Run it from the folder of the project you mean'),
    'parent': ('This folder holds other repositories and is not one itself', 'Run it inside the one you mean'),
    'deep': (
        'This folder holds more than I look through, and is not a git repository',
        "I cannot tell whether repositories stand in it: run set-up inside the project's own folder",
    ),
    'empty': ('This folder is empty, so it is a new project, and it is not a git repository yet', START),
    'notes': ('This folder holds only notes or pages, and is not a git repository', START),
    'files': (
        'This folder holds files of an existing project, and is not a git repository',
        'It is an existing project, so nothing is written until git is started: run `git init` here, then run it again',
    ),
    'bare': (
        'This folder is a bare repository, which holds history and no files to work in',
        'Clone it, then run this in the clone',
    ),
    'below': ('This folder is inside a repository, below its top', 'Run it from the top folder of the repository'),
}
LABELS = {'settings': 'the settings name', 'answer': 'you said', 'folder': 'this folder is a copy of'}


ADDRESS = re.compile(  # [scheme://][user@]host[:port](:|/)owner/name[.git][/]: the host is kept, to be compared
    r'(?:[a-z][a-z0-9+.-]*://)?(?:[^@/\s]+@)?([^/:@\s]+)(?::\d+)?[:/]([^/\s:@]+)/([^/\s]+?)(?:\.git)?/*', re.I
)
GITHUB = ('github.com', 'www.github.com')
NOT_HOSTED = chatside.NOT_GITHUB.split(' Is origin')[0]  # the typed question's own words, without the question


def parse_remote(url):
    """`owner/name` from a remote's address in any of its spellings (https, ssh, scp-like, any letter case, a trailing
    slash, `.git` or a query) when it is on github.com; `host/owner/name` for any other host, an ssh alias included, so
    that it never equals a repository the settings name; '' when there is none or it is a folder on this computer;
    None when there is one and it cannot be read (a name GitHub does not allow, `.git.git`, `..`, a NUL or full-width
    letters among them). The one reader of an address."""
    url = re.sub(r'[?#].*$', '', url.strip())
    if not url or re.match(r'(?:file:|[/.~]|[a-z]:[\\/])', url, re.I):  # a folder on this computer names no hosted one
        return ''
    m = ADDRESS.fullmatch(url)
    if not m:
        return None
    host, owner, name = m.groups()
    if not common.REPO_NAME.fullmatch('%s/%s' % (owner, name)) or name.endswith('.git') or {owner, name} & {'.', '..'}:
        return None
    return '%s/%s' % (owner, name) if host.lower() in GITHUB else '%s/%s/%s' % (host.lower(), owner, name)


def detect_repo(root):
    """The repository the folder's `origin` names, '' with none; stops, in words, at an address it cannot read."""
    r = run(['git', '-C', str(root), 'remote', 'get-url', 'origin'])
    url = r.stdout.strip() if r.returncode == 0 else ''
    if (name := parse_remote(url)) is None:
        raise FactoryError(
            words.say('I cannot read this remote: %s' % hide_login(url), 'Nothing was asked or written', UNREAD)
        )
    return name


def push_stop(root, here, out=print):
    """Refuse, in words, when pushes from the folder go to another repository than fetches come from: any one of its
    push addresses (a `pushurl` of its own, a second one, or a rewrite rule, which `git remote get-url --push --all`
    resolves). Without the kit's own git settings the owner's git may still send them elsewhere (a rewrite rule of the
    owner's own): that is said once, and refused by nothing, since the kit's push never reads it."""
    r = run(['git', '-C', str(root), 'remote', 'get-url', '--push', '--all', 'origin'])
    urls = r.stdout.split() if r.returncode == 0 else []
    if here and (odd := [u for u in urls if parse_remote(u) != here]):
        raise FactoryError(
            words.say(
                'Pushes from this folder go to %s, and fetches come from %s' % (', '.join(map(hide_login, odd)), here),
                'The kit would read one repository and write to another: nothing was asked, sent or written',
                'Take the push address (`git remote set-url --push origin ...`, every one of them) or the rewrite rule '
                'that sets it away, so that all name the one repository, then run it again',
            )
        )
    rules = run(['git', 'config', '--file', os.path.expanduser('~/.gitconfig'), '--get-regexp', PUSH_RULES])
    found = [(k[4 : -len('.pushinsteadof')], v) for k, _, v in (x.partition(' ') for x in rules.stdout.splitlines())]
    seen = []  # what the owner's own `pushInsteadOf` rules make of each push address (the longest prefix wins)
    for u in urls:
        if best := max((f for f in found if f[1] and u.startswith(f[1])), key=lambda f: len(f[1]), default=None):
            seen.append(best[0] + u[len(best[1]) :])
    if here and seen:
        out(
            'Your own git sends pushes from this folder to %s (read from the rules of your main git configuration; '
            'a rule in an included file or in the second place git looks is not read); the kit pushes to the '
            'repository named in the settings.' % ', '.join(map(hide_login, seen))
        )


def repo_address_problems(cfg, root, out):
    """The repository the folder is a copy of must be the one the settings name: else the factory would read one
    repository and write another."""
    here = detect_repo(root)
    if not here or here.lower() == str(cfg.get('repo') or '').lower():
        return []
    out(
        words.problem(
            'This folder is a copy of %s, but the settings name %s' % (here, cfg.get('repo')),
            'The factory would read one repository and write to another',
            'Run it from a copy of the right repository, or run set-up again and give the right repository',
        )
    )
    return ['repo address']


GIT_BROKEN = (
    'git does not work on this computer (`git --version` ended with code %d). Repair or reinstall it, then run this '
    'again.'
)


def git_stop():
    """The first stop of `fresh` and of set-up: with git not found, every other question would be answered as "no
    history", so the one sentence of the check of the computer is said and nothing is asked or written."""
    from chatstart import precheck

    code = run(['git', '--version']).returncode
    if code:  # not found (127), not able to run (126) or failing: every other answer would be built on a wrong one
        say = precheck.SAY['git missing'] if code == 127 else GIT_BROKEN % code
        raise FactoryError(say + ' Nothing was asked or written.')


def stop(root, named=None, said='', out=print, folder=False):
    """Say which repository the work is for, and refuse, before anything is asked or written, when the settings, the
    owner's answer and the folder's remote do not name one repository. `named` is the repository the settings name;
    None reads it from the settings file. A remote on another host is compared with the settings, never with the
    owner's answer alone: with no settings the owner is asked about that address in set-up's typed question."""
    git_stop()
    if named is None:
        try:
            named = json.loads(config_path(root).read_text(encoding='utf-8')).get('repo') or ''
        except (OSError, ValueError, AttributeError):
            named = ''
    if folder and (why := setupstops.folder_stop(root)):
        raise FactoryError(words.say(FOLDERS[why][0] + ' (%s)' % root, 'Nothing was asked or written', FOLDERS[why][1]))
    here = detect_repo(root)
    push_stop(root, here, out)
    if bad := setupstops.repo_stop(named, said, '' if here.count('/') > 1 and not named else here):  # see below
        one, a, two, b = bad
        hosted = NOT_HOSTED + ' ' if here.count('/') > 1 and here in (a, b) else ''  # a remote on another host
        raise FactoryError(
            words.say(
                'Two repositories are named here: %s %s, and %s %s' % (LABELS[one], a, LABELS[two], b),
                hosted
                + 'Nothing was asked, sent to GitHub or written, because the kit would read one and write to the '
                'other',
                'To make the folder the one the settings name, run `git remote set-url origin https://github.com/%s.git`'
                % (named or a),
            )
        )
    if not said:
        where = os.path.relpath(config_path(root))  # the short form when the folder is where the owner stands
        out(
            'settings are at %s; repository: %s%s'
            % (
                where if where[:2] != '..' else config_path(root),
                named or here or 'none (no GitHub address)',
                '; this folder is a clone of %s, as any other clone of it is' % here if here else '',
            )
        )


def init_stop(root, writing, out=print):
    """What `init` checks first: the same, and that a project it writes in has no history (a dry run only says)."""
    from . import older

    stop(root, None, '', out)
    if writing and setupstops.shallow(root):
        raise FactoryError(
            words.say(
                'This repository is a shallow clone, which holds only part of its history',
                'Its count of commits says nothing about whether the project is new',
                'Run `git fetch --unshallow`, then run it again, or run `setup`',
            )
        )
    if writing and older.commits(root) > 1:  # `init` is for a new project: more than its first commit is history
        raise FactoryError(
            words.say(
                'This project already has a history of commits, and `init` is for a new one',
                'Nothing was written',
                'Run `setup`, which finds what is there and asks before it writes',
            )
        )
