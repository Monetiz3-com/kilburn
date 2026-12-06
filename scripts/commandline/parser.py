"""The parser of `factory`: every command, its options and its help text, as definitions. The dispatch (what each
command does) stays in `scripts/factory.py`; nothing here decides anything."""

import argparse
from importlib import import_module

from sfk.common import CHOICES

# the packages that carry their own commands: each has a command.py with add(sub) and run(...); one that is named here
# and cannot be imported stops the kit, it is never skipped
PACKAGES = ('analysis', 'chatstart', 'circling', 'freshstart', 'inbox', 'management', 'mapquery', 'modelchoice', 'pace')


def build_parser(description, version):
    """The parser of the `factory` command: `description` is the first line of its module's docstring and `version`
    the kit's version."""
    p = argparse.ArgumentParser(prog='factory.py', description=description)
    p.add_argument('--version', action='version', version=version)
    sub = p.add_subparsers(dest='cmd', required=True, metavar='COMMAND')
    s = sub.add_parser(
        'init',
        help="show the files a project needs, and the lines that keep the factory's own files out of its history; "
        'with --apply, write them (set-up does this too)',
    )
    s.add_argument('--apply', action='store_true', help='write them; without it only list what would be written')
    s.add_argument('--labels', action='store_true', help='also create the factory labels on GitHub')
    s = sub.add_parser('setup', help='ask the set-up questions in plain words and save your answers; run this first')
    s.add_argument('--answers', metavar='FILE', help='a file of answers, instead of being asked')
    sub.add_parser(
        'doctor', help='check the settings, each role, the model tools and the secret scanner, and say what to do'
    )
    s = sub.add_parser('protect', help='show the rules main needs so only the factory merges, set them with --apply')
    s.add_argument('--apply', action='store_true', help='set it on GitHub; without it only list what would be set')
    s.add_argument('--replace-existing', action='store_true', help='keep the checks main already requires, add ours')
    s.add_argument('--keep-blocking', action='store_true', help='apply although kept settings block landing')
    s.add_argument('--json', action='store_true', help='print the settings as GitHub takes them, not in plain lines')
    s = sub.add_parser('run', help='the loop that moves cards forward, one runner at a time')
    s.add_argument('--once', action='store_true', help='one pass, then stop')
    s.add_argument('--card', type=int, help='work on this card number only')
    sub.add_parser('status', help='every open card: its stage, pull request, checks, reviews and what it waits for')
    s = sub.add_parser(
        'machine', help='one pass of the checks machine: test main, judge each change, land it, refresh the page'
    )
    mode = s.add_mutually_exclusive_group(required=True)
    mode.add_argument('--once', action='store_true', help='one pass, then exit')
    mode.add_argument(
        '--loop', action='store_true', help='keep passing until nothing has happened for a while, then exit'
    )
    sub.add_parser('summary', help="the owner's short daily message: what landed, what waits, what is stuck")
    s = sub.add_parser('learn', help='propose lessons from misses seen on two different cards')
    s.add_argument('--out', metavar='FILE', help='write the proposed lessons file here instead of showing it')
    sub.add_parser('adopt', help='record the facts of a half-built project you already have (its as-is report)')
    s = sub.add_parser('approve-local', help='your own approval, written on this computer (agents never run this)')
    s.add_argument('--item', required=True, help='the item the page names, for example plan/3')
    s.add_argument('--version', required=True, help='the exact version the page prints, which is what you approve')
    s.add_argument('--value', required=True, help='your answer, as the page prints it, for example approve')
    s.add_argument('--who', default='', help='the name you approve under (needed only with more than one owner)')
    s = sub.add_parser('cutover', help='hand landing from the old process to the factory, one checked step at a time')
    s.add_argument('--step', type=int, help='the step to check; an earlier unchecked step is refused')
    s.add_argument(
        '--none',
        choices=['label', 'workflow', 'agents'],
        help='say, typed at a terminal, that the old process has none',
    )
    s.add_argument(
        '--back', action='store_true', help='undo the checklist: start again from step 1, and say so on the page'
    )
    s = sub.add_parser(
        'choose', help='record where real work runs its agents (yours alone; you approve it on the page)'
    )
    s.add_argument('what', choices=['where'], help='what to choose')
    s.add_argument('place', choices=['this-computer', 'container'], help='where the agents run')
    s = sub.add_parser('report', help='the measures of a wave, computed from GitHub and main (nothing is written)')
    s.add_argument('--wave', required=True, help='the wave to report, for example 1')
    s = sub.add_parser(
        'install', help="put the factory's skills (its written instructions) and a short map of them into a model tool"
    )
    s.add_argument('--tool', required=True, help='the tool to install into: claude-code or codex')
    s.add_argument('--before-set-up', action='store_true', help='install although set-up has not been run here')
    s.add_argument(
        '--take-over',
        action='store_true',
        help='replace the skills another project left in your shared skills folder, when this kit is newer',
    )
    s.add_argument(
        '--force',
        action='store_true',
        help='replace a skill the kit wrote that was edited by hand (never a file the kit did not write)',
    )
    s = sub.add_parser(
        'hidden',
        help="copy the planning side's hidden checks to the checks machine, or make the machine's folder for them",
    )
    s.add_argument('action', choices=['sync', 'init'], help="sync copies the checks; init makes the machine's folder")
    s.add_argument(
        '--from', dest='source', default='', metavar='DIR', help='the folder to copy (default: the one in the settings)'
    )
    s = sub.add_parser(
        'plan',
        help='check the plan files (the requirement, the Master PRD and the wave files), or open them as a change',
    )
    s.add_argument(
        'action',
        choices=['check', 'open', 'open-lessons', 'brief', 'ids'],
        help='check the files (it looks for a number or a word like shows, returns, refuses in each acceptance line; it'
        ' does not judge whether the acceptance is right), open them as a change, print the brief or make ids',
    )
    s.add_argument('requirements', nargs='*', metavar='R-ID', help='brief: only these requirements; ids: the document')
    s.add_argument('--yes', action='store_true', help='ids: your yes to lines written into your own master file')
    s = sub.add_parser(
        'pack',
        help="the team's own skills, servers, test runners, conventions and words: list them, check them, "
        "add one of the kit's, or open a change for your own",
    )
    s.add_argument('action', choices=['list', 'check', 'add', 'open'], help='what to do with the packs')
    s.add_argument('name', nargs='?', help="the pack to add (one of the kit's)")
    s = sub.add_parser('change', help='what a change of requirements touches')
    s.add_argument(
        'action', choices=['impact'], help='impact lists the tasks, specs, tests and approvals a change touches'
    )
    sub.add_parser('queue', help='open the cards that are due from the approved wave files')
    s = sub.add_parser('page', help='write the status page (to its own issue)')
    s.add_argument('--out', metavar='DIR', help='write page.json and index.html here instead of the issue')
    hp = sub.add_parser(
        'health', help='a health report: changes waiting too long or too large, decisions due, branches left over'
    )
    hp.add_argument('--post', action='store_true', help='put the report on the status page instead of printing it')
    s = sub.add_parser('flow-table', help="for the kit's maintainers: the flow steps with the tests that prove each")
    mode = s.add_mutually_exclusive_group()
    mode.add_argument(
        '--check', action='store_true', help='fail when the PRD column or docs/FLOW.md disagrees with the tests'
    )
    mode.add_argument('--write', action='store_true', help='bring both files up to date from the tests')
    s.add_argument(
        '--no-run', action='store_true', help='do not run the named tests first (the whole suite already does)'
    )
    s = sub.add_parser(
        'publish-check',
        help="for the kit's maintainers: what would go out if this repository were published (changes nothing)",
    )
    s.add_argument(
        '--terms-from', action='append', default=[], metavar='DIR', help='also read the private names listed in DIR'
    )
    s.add_argument(
        '--public',
        action='append',
        default=[],
        metavar='ADDRESS',
        help="the public copy's address or raw file base: a private name is allowed inside it, and only there",
    )
    s = sub.add_parser(
        'ceilings', help="for the kit's maintainers: the size ceilings as they must read after a release"
    )
    s.add_argument('--ref', default='HEAD', help='the commit to count (default: HEAD)')
    s.add_argument(
        '--write', action='store_true', help='put the block in CONTRIBUTING.md and name the commit it follows'
    )
    s.add_argument('--check', action='store_true', help='fail when CONTRIBUTING.md is not what this prints')
    s = sub.add_parser('scan', help='look for secrets and private details in files or folders')
    s.add_argument('paths', nargs='+', help='the files or folders to scan')
    s.add_argument('--resume', action='store_true', help='go on after the last file a stopped scan had done')
    s.add_argument(
        '--history', nargs='?', type=int, const=1000, metavar='N', help='also scan what the last N commits added'
    )
    s = sub.add_parser('scan-diff', help='the same scan, over only the lines a change adds')
    s.add_argument('base', help='the commit the change starts from')
    s.add_argument('head', nargs='?', default='HEAD', help='the commit the change ends at (default: HEAD)')
    s = sub.add_parser('release-card', help='a person lets a card parked for attempts run again')
    s.add_argument('issue', type=int, help='the number of the parked card')
    s.add_argument('--choice', choices=list(CHOICES), help='what to do with a parked card')
    s = sub.add_parser('records', help='check the run records, or export them with secrets withheld')
    s.add_argument('action', choices=['verify', 'export'], help='verify checks the chain; export writes it out')
    s.add_argument('--redacted', action='store_true', help='export: withhold secrets and names; a copy never verifies')
    s = sub.add_parser('review-run', help="check one past run's records again against today's rules")
    s.add_argument('id', help='the run to replay')
    s = sub.add_parser('task-lint', help='check the manifests and contracts of tasks (docs/tasks/<id>/task.json)')
    s.add_argument('dirs', nargs='*', help='task folders to check (default: all of docs/tasks)')
    s = sub.add_parser('merge-job', help='a person lifts the stop on landing (landing itself is done by `machine`)')
    s.add_argument(
        '--clear',
        action='store_true',
        help='lift the stop set when main did not match what had been tested, after checking main',
    )
    s = sub.add_parser('takeover', help='the owner takes the project from another runner (it stops at its next tick)')
    s = sub.add_parser('prd-table', help="for the kit's maintainers: the table of tasks made from what is on main")
    s.add_argument(
        '--check', metavar='FILE', help='fail when the table in this file differs from the one made from main'
    )
    s = sub.add_parser('deploy-check', help="for the kit's maintainers: pass only for a commit that is on main")
    s.add_argument('sha', help='the commit to check')
    sub.add_parser('demo', help='walk a small project through every step, in plain words, with no network and no model')
    s = sub.add_parser(
        'fragments',
        help="for the kit's maintainers: the change notes (check a change adds its own, fold a release, make a table)",
    )
    s.add_argument('action', choices=('check', 'render', 'table'), help='what to do with the change notes')
    s.add_argument('dir', nargs='?', help='the folder of one-line notes (table only)')
    s.add_argument('--base', help='compare from this commit (default origin/<main>)')
    s.add_argument('--head', default='HEAD', help='compare to this commit (default HEAD)')
    for package in PACKAGES:
        known = dict(sub.choices)
        import_module(package + '.command').add(sub)
        if any(sub.choices[name] is not parser for name, parser in known.items()):
            raise RuntimeError('%s.command redefines a command of the kit' % package)
    return p
