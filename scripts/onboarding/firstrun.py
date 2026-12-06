"""What set-up says to someone meeting it for the first time, beside set-up: that GitHub cannot be reached as it needs,
what a refused set-up still leaves in the project, which AI tools it found and which are not installed, and what install
says before it writes outside the project. Words and small questions of the computer only; nothing here decides."""

import re
import shutil
from pathlib import Path

from freshstart import older

from sfk import approvals, leaks, words
from sfk.common import FactoryError, config_path

TOOL_NAMES = {'claude': 'Claude Code', 'gpt': 'Codex'}  # the names the pages use for the tool of each model family


def github_problem(repo, run):
    """What stops set-up from reaching GitHub, in a stranger's words, or '': the tool signed in and, once the repository
    is named, the repository there and this account allowed to write to it (to open a pull request)."""
    if run(['gh', 'auth', 'status']).returncode:
        return words.say(
            'You are not signed in to GitHub on this computer (or its tool gh is not installed)',
            'Set-up opens a pull request there, and cannot without it',
            'Install gh and run gh auth login, then run set-up again',
        )
    got = run(['gh', 'api', 'repos/%s' % repo, '--jq', '.permissions.push']) if repo else None
    if got and (got.returncode or got.stdout.strip() != 'true'):
        return words.say(
            'GitHub has no repository %s that this account can write to' % repo,
            'Set-up would have nowhere to open its pull request',
            'Create the repository on GitHub or ask its owner to let this account write there, then run set-up again',
        )
    return ''


def behind_main(root, main, run):
    """Why set-up stops when this copy of the project is behind `main` and the settings on main are not the ones this
    copy committed, or '': it writes from the settings it holds, so it would put back a setting that was just merged."""
    git, path = ['git', '-C', str(root)], config_path(root).relative_to(root).as_posix()
    run(git + ['fetch', '-q', 'origin', main], timeout=20)  # (no origin or no network: nothing to compare, go on)
    there, mine = (run(git + ['show', '%s:%s' % (ref, path)]) for ref in ('refs/remotes/origin/' + main, 'HEAD'))
    if there.returncode or mine.returncode or there.stdout == mine.stdout:
        return ''
    if run(git + ['merge-base', '--is-ancestor', 'refs/remotes/origin/%s' % main, 'HEAD']).returncode == 0:
        return ''
    return words.say(
        'Your copy of the project is behind %s, and its settings changed there' % main,
        'Set-up writes from the settings in your copy, so it would put back what was merged',
        'Update your copy (git pull), then run set-up again',
    )


def kept(root, cfg):
    """What the kit keeps on this computer outside the project after set-up put its files back, said exactly (the next
    run goes on from them): its copy of the settings' digest, the key the approvals are signed with, and the records of
    typed answers and approvals. '' when none is there."""
    found, store = [], (cfg or {}).get('approval_store')
    if (digest := older.kept_path(root)).is_file():
        found.append("the kit's copy of the settings' digest (%s)" % digest)
    if store and (key := approvals.key_file(Path(root) / store)).is_file():
        found.append('the key your approvals are signed with (%s)' % key)
    if store and (Path(root) / store).is_dir() and any((Path(root) / store).iterdir()):
        found.append('the answers you typed and the approvals recorded (%s)' % (Path(root) / store).resolve())
    return (
        ' Kept on this computer, outside your files, for the next run to go on from: %s.'
        % '; '.join(found)
        * bool(found)
    )


def stays(root, cfg=None):
    """What of the factory's own is still in the project after set-up put everything back: the log of what GitHub
    answered (said, because it explains the refusal); and what the kit keeps beside the project (`kept`)."""
    log = Path(root) / '.factory' / 'runs' / 'github-errors.log'
    if not log.exists():
        return kept(root, cfg)
    first = next(
        (x.strip()[:160] for x in log.read_text(errors='replace', encoding='utf-8').splitlines() if x.strip()), ''
    )
    if leaks.scan_text(first, [], 'builtin'):
        first = ''  # a line that looks like a secret is never repeated
    return (
        ' In your project only %s stays: it holds what GitHub answered, which explains the problem%s.'
        % (log.relative_to(root), ' (its first line: %s)' % first if first else '')
    ) + kept(root, cfg)


CHAT_FAMILY = {'gpt': 'codex'}  # the runner's family name for the Codex tool, as the chat's words call it


def tools_sentence(builds, reviews, families, chat=None):
    """What set-up says of the AI tools, as one sentence: each tool by the name the pages use, found on this computer or
    said as not found (with the page that tells how to install it); never a default put as a finding."""
    here = lambda f: bool(shutil.which(families[f][0]))  # noqa: E731
    gone = sorted({TOOL_NAMES[f] for f in (builds, reviews) if not here(f)})
    saw = sorted({TOOL_NAMES[f] for f in (builds, reviews) if here(f)})
    found = 'I found %s' % ' and '.join(saw) if saw else 'I found neither'
    missing = (
        '; %s %s not installed on this computer (install it from its own site, then sign in once; '
        'docs/FIRST_HOUR.md lists what the factory needs)' % (' and '.join(gone), 'is' if len(gone) < 2 else 'are')
        if gone
        else ''
    )
    if CHAT_FAMILY.get(builds, builds) == CHAT_FAMILY.get(reviews, reviews):  # one family on both sides: said as it is
        from chatstart import family  # at the call: chatstart reads this package

        return '%s%s. %s' % (found, missing, family.sentence(chat, *(CHAT_FAMILY.get(f, f) for f in (builds, reviews))))
    once = lambda f: '' if here(f) else ' once it is installed'  # noqa: E731
    return '%s%s, so %s will write and build%s and %s will review%s, and neither judges its own work.' % (
        found,
        missing,
        TOOL_NAMES[builds],
        once(builds),
        TOOL_NAMES[reviews],
        once(reviews),
    )


def before_writing(root, where, set_up, out):
    """What install says or refuses before it writes: no settings (it can only guess where) is a refusal; a folder
    outside the project is said first."""
    if not set_up:
        raise FactoryError(install_before_set_up())
    if Path(root).resolve() not in where.resolve().parents:
        out(outside(where))


def install_before_set_up():
    """The refusal of install in a folder where set-up has not been run."""
    return words.say(
        'Set-up has not been run in this folder, and install may write into a folder shared by every project '
        '(your home folder)',
        "Without the project's settings it can only guess which folder, and the skills are shared",
        'Run set-up first, as docs/INSTALL.md says; if you mean it, add --before-set-up',
    )


def outside(where):
    """What install says before it writes into a folder that is not the project's."""
    return words.say(
        'Install writes the skills into %s, which is outside this project' % where,
        'Every project that uses that folder sees them',
        'To undo it, delete the folders named factory-flow-... there',
    )


REPO_BAD = 'answer owner/name, like acme/widgets (letters, digits, dashes, dots)'
NO_RUNNER = 'I could not find how your tests run. What command runs them? (an engineer knows it; for example make test)'
NO_RUNNER_BAD = 'name the command that runs your tests, like make test'


def repo_prompt(found):
    """The question for the repository, saying when the folder has no GitHub address of its own to propose."""
    return 'GitHub repository (owner/name, like acme/widgets)' + (
        '' if found else '; this folder has no GitHub address of its own (a git remote named origin) to propose'
    )


def stuck(asker, why):
    """True when the owner goes on as a dry look that keeps nothing; else the sentence is the refusal."""
    asker.extra.add('dry')  # asked even when the kit could answer
    answer = asker(
        'dry',
        '%s Carry on just to see what set-up would do, keeping nothing? y goes on; n, or Enter, stops here (y/n)' % why,
        'n',
        lambda v: None if str(v).lower() in ('y', 'yes', 'n', 'no') else 'answer y or n',
    )
    if str(answer).lower() not in ('y', 'yes'):
        raise FactoryError(why)
    return True


def refused(said, repo):
    """What set-up says when GitHub refused the pull request: a refusal for lack of a right names the repository."""
    return said + (' (set-up needs the right to open pull requests in %s)' % repo) * ('not allowed' in said)


def unittest_command(root):
    """The standard library's runner for a project whose tests are unittest files (a file that defines a TestCase, not
    one that only mentions unittest) and nothing else names a runner: the
    discover form of the unittest profile, over the folder that holds them (tests, test or the project's own), or ''."""
    for folder in ('tests', 'test', '.'):
        found = sorted((Path(root) / folder).glob('test_*.py'))
        if any(
            re.search(r'(?m)^class \w+\([^)]*TestCase[^)]*\)', f.read_text(errors='replace', encoding='utf-8'))
            for f in found
        ):
            return 'python3 -m unittest discover -s %s -p "test_*.py"' % folder
    return ''
