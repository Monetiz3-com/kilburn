"""The steps of carrying out a call for a new home, with a state record in the new home, so the whole can be run again
without redoing what is done. This file owns three: making the folder, the project's own quick checks (red is reported,
never a stop) and the note in the old folder. The others have a named place: the caller supplies each as a function."""

import json
import re
import time
from pathlib import Path

from chatstart import filesafe

from sfk import setupstops
from sfk.common import FactoryError, clean_env, need_terminal, run

from . import newhome

STEPS = ('yes', 'copy', 'checks', 'repository', 'push', 'setup', 'install', 'doctor', 'note', 'first_words')
NOTE = 'PROJECT-MOVED.txt'
WHO = {  # the steps after the upload are not this command's: each says who runs it, and where
    'setup': 'you run `factory setup` in the new folder',
    'install': 'you run `factory install` there, after set-up',
    'doctor': 'you run `factory doctor` there, after install',
    'first_words': 'the chat says them once set-up is done',
}


def quick(home):
    """The project's own quick checks the folder shows: a test script in package.json, a `test` target in a Makefile."""
    try:
        has = (json.loads(Path(home, 'package.json').read_text(encoding='utf-8')).get('scripts') or {}).get('test')
    except (OSError, ValueError, AttributeError):
        has = None
    text = (
        Path(home, 'Makefile').read_text(errors='replace', encoding='utf-8') if Path(home, 'Makefile').is_file() else ''
    )
    make = re.search(r'^test:', text, re.M)
    return [['npm', 'test', '--silent']] * bool(has) + [['make', 'test']] * bool(make)


def said_yes(ask, question):
    """The owner's typed yes: the real input needs a terminal (a pipe or a chat is not the owner), and a reply that is
    not text is a no."""
    if ask is input:
        need_terminal()
    reply = ask(question) if ask else None
    return isinstance(reply, str) and reply.strip().lower() in newhome.YES


RUNNING = (
    "Running this project's own test commands in the new folder. They run as you: they can read your home folder "
    'and change any file you can; only your tokens and keys are left out of their environment.'
)
RUNS = (
    "Run this project's own test commands in the new folder now? They run as you: they can read your home folder and "
    'change any file you can, and only your tokens and keys are left out of their environment. Say yes only if you '
    "trust the project's own scripts (y/n)"
)


PROGRESS = {  # said before a step that can take a while, so the owner is not left looking at a silent screen
    'repository': 'Making the new private repository on GitHub ...',
    'push': 'Sending the files to the new repository (a large project takes a while) ...',
}


def checks(home, out, commands=None, ask=None, timeout=600):
    """Ask, then run them in the new folder and say what is red, without stopping. Returns (done, result) for the
    state record: not done when the owner did not say yes."""
    left, red, ok = newhome.record(home)[0].get('left_out') or {}, [], []
    todo = quick(home) if commands is None else commands
    if todo and not said_yes(ask, RUNS):
        out(
            "The project's own test commands were not run: your answer to the question above was not yes (or none "
            'came). To run them yourself, in the new folder: %s.' % ', '.join(' '.join(c) for c in todo)
        )
        return False, 'not run'
    if todo:
        out(RUNNING)
    for cmd in todo:
        r = run(list(cmd), cwd=str(home), env=clean_env(), timeout=timeout)
        (red if r.returncode else ok).append(' '.join(cmd))
        text = (r.stdout + r.stderr)[-2000:]
        if r.returncode:
            out(
                '  red: %s (exit %s); the last lines:\n    %s'
                % (cmd, r.returncode, '\n    '.join(text.strip().splitlines()[-6:]))
            )
            out(
                ''.join(
                    '  it names %s, left out on purpose: leave that check out or fix it\n' % p
                    for p in left
                    if p in text
                )
            )
    if not (red or ok):
        out("No quick check of the project's own was found, so none was run.")
    else:
        out(
            "Quick checks of the project's own, run in the new folder: %s."
            % ('red: ' + ', '.join(red) if red else 'none is red')
        )
    return True, 'red: %s; passed: %s' % (', '.join(red) or 'none', ', '.join(ok) or 'none')


def note(source, home, ask, out):
    """The file at the old folder's top, written only with the owner's yes (else printed as a proposal); a file already
    there is said, and replaced only on its own yes."""
    words = 'This project moved to %s on %s; work there. Do not set up here.' % (
        Path(home).resolve(),
        time.strftime('%Y-%m-%d'),
    )
    old = Path(source, NOTE)
    if old.is_symlink() or old.is_dir():
        out('The old folder has a link or a folder named %s: I will not write to it.' % NOTE)
        return False
    if old.exists():
        out('The old folder already has a %s, which writing would replace.' % NOTE)
    yes = said_yes(
        ask,
        'Write %s at the top of the old folder, which changes it%s (y/n)'
        % (NOTE, ' and replaces the file there' * old.exists()),
    )
    if yes:
        filesafe.write(source, NOTE, words + '\n')  # no link followed, no second name written
    out(
        '%s %s in %s: "%s"'
        % ('Written:' if yes else 'Proposed, not written (only your yes does):', NOTE, source, words)
    )
    return bool(yes)


def run_steps(
    source, commit, target, leave_out=(), hooks=None, out=print, ask=None, commands=None, keep_workflows=(), repo=''
):
    """Every step in order; one that is done is skipped. A step owned elsewhere runs only when `hooks` names it
    (a function of the new folder and the state, returning its result); otherwise it waits and is named. Returns the
    state record."""
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', str(commit)):  # before anything else
        raise FactoryError(
            "Name the commit by its id (all 40 characters), not by a branch, a tag or a short id: the owner's yes "
            'covers one exact commit, and a name can move. Nothing was done.'
        )
    hooks, home = hooks or {}, Path(target)
    if home.is_dir() and (home / '.git' / newhome.STATE).exists():
        have, why = newhome.record(home)
        if why:
            raise FactoryError(why)
        newhome.marker_path(home.resolve()).unlink(missing_ok=True)  # a kill after the rename left it behind
    else:
        have = {}
    sha = newhome.git(source, 'rev-parse', '--verify', '%s^{commit}' % commit).strip()
    plan = {
        'source': str(Path(source).resolve()),
        'commit': sha,
        'folder': str(home.resolve()),
        'repo': repo,
        'leave_out': list(leave_out),
        'keep_workflows': list(keep_workflows),
    }
    key = setupstops.plan_key(plan)[1]  # the core's one definition of a plan's key
    if have and have['commit'] != sha:
        raise FactoryError(
            '%s was made from commit %s, not %s: nothing changed. Use that commit or another folder.'
            % (home, have['commit'][:12], sha[:12])
        )
    made = Path(home, '.git', newhome.MADE)
    if have and not (have.get('token') and made.is_file() and made.read_text(encoding='utf-8') == have['token']):
        raise FactoryError("This folder was not made by the kit's copy of this plan: nothing changed.")
    if have and (have.get('plan_key', key) != key or have.get('plan', plan) != plan):
        raise FactoryError(
            "This folder's take-over was started for another plan: nothing changed. Use that plan or another folder."
        )
    # the record remembers what was done, never the owner's yes: the hook proves it on every run
    if 'yes' not in hooks:
        raise FactoryError(
            "Nothing is copied or run until the owner's yes to this plan is recorded: no step for it was given."
        )
    if hooks['yes'](home, dict(have, plan=plan)) is not True:
        raise FactoryError("The owner's yes to this plan is not recorded: nothing was copied or run.")
    if not have:
        newhome.make(source, sha, home, leave_out, keep_workflows, out, ask)
        have = newhome.record(home)[0]
    have.update(plan=plan, plan_key=key)
    have['steps']['yes'] = {'done': True, 'result': "the owner's yes to this plan"}
    newhome.write_state(home, have)
    out('The new home is %s' % home.resolve())
    done = have['steps']
    for name in STEPS:
        if done.get(name, {}).get('done'):
            continue
        if name == 'note' and not done.get('push', {}).get('done'):  # it says the work moved, so it waits for the push
            done[name] = {'done': False, 'result': 'waits for push'}
        elif name == 'checks':
            ran, result = checks(home, out, commands, ask)
            done[name] = {'done': ran, 'result': result}
        elif name == 'note':
            wrote = note(source, home, ask, out)
            done[name] = {'done': wrote, 'result': 'written' if wrote else 'proposed only'}
        elif name in hooks:
            name in PROGRESS and out(PROGRESS[name])
            done[name] = {'done': True, 'result': str(hooks[name](home, have))}  # the state holds the plan
        else:
            done[name] = {'done': False, 'result': WHO.get(name) or 'waiting for the owner of %s' % name}
        newhome.write_state(home, have)
    out(newhome.HISTORY_SAYS)
    out(newhome.MERGE_SAYS)
    todo = [n for n in STEPS if not done[n]['done']]
    out('Next: %s.' % (todo[0] if todo else 'nothing: every step is done'))
    return have
