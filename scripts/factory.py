"""Kilburn, a software factory kit: one runner moves cards from intake to the owner's approval; the machine lands them.

The commands: `python3 scripts/factory.py --help` lists them, and each takes `--help`; docs/COMMANDS.md says what each
does and who may run it.

Exit codes: 0 ok, 1 refused or problems found (reasons printed), 2 usage error.
"""

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # leaves no .pyc in the host project
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chatstart import kitid  # noqa: E402
from commandline import dispatch, refusals  # noqa: E402
from commandline.parser import build_parser  # noqa: E402
from onboarding import setup  # noqa: E402
from planning import idpattern  # noqa: E402

from sfk import (  # noqa: E402
    __version__,
    common,
    plan,
    words,
)
from sfk.common import (  # noqa: E402
    FactoryError,
    config_path,
    config_problems,
    kind_problems,
    load_config,
    project_root,
    refusal,
    refuse_inside_agent,
)
from sfk.github import GitHub  # noqa: E402
from sfk.hook import owner_only  # noqa: E402


def runner_gh(cfg):
    return GitHub(cfg['repo'], cfg['tokens'].get('runner', ''))


def merge_gh(cfg, dry=False):
    """The merge job acts as the merge credential; a dry run may read with the runner's login instead."""
    if '/' not in str(cfg.get('repo', '')):
        raise FactoryError(
            refusals.no_settings()
            if not config_path().is_file()
            else 'the repository (owner/name) is not set: run set-up and give it'
        )
    var = cfg['tokens'].get('merger', '')
    if dry and not os.environ.get(var):
        var = cfg['tokens'].get('runner', '')
    return GitHub(cfg['repo'], var)


def ready(cfg):
    if not config_path().is_file():
        raise FactoryError(refusals.no_settings())
    bad = config_problems(cfg)
    if bad:
        raise FactoryError(
            'settings problems (run doctor, it says what each one means; run set-up again to correct an answer):\n  '
            + '\n  '.join(bad)
        )
    return cfg


@idpattern.kept
def main(argv=None):
    p = build_parser(__doc__.split('\n')[0], __version__)
    a = p.parse_args(argv)
    root = project_root()
    try:
        if owner_only(a.cmd, getattr(a, 'words', None) or getattr(a, 'args', [])):
            refuse_inside_agent(a.cmd)
        if a.cmd in ('approve-local', 'cutover', 'release-card', 'resume'):  # forward: the owner at a terminal, by name
            common.owner_asks(a.cmd, getattr(a, 'item', None) or str(getattr(a, 'issue', a.cmd)))
        done = dispatch.early(a, root)
        if done is not None:
            return done
        try:
            cfg = load_config(root)
        except FactoryError as e:
            if a.cmd != 'doctor':
                raise
            print(
                'PROBLEM ' + str(e)
            )  # doctor is the one command that runs with unusable settings: it says so, it does not stop
            return 1
        bad = [] if a.cmd in ('doctor', 'precheck') else kind_problems(cfg)  # doctor says each one, precheck reads none
        if (
            bad and a.cmd == 'fresh' and (a.look or a.yes)
        ):  # an older install: its keys this version lacks are read around
            from freshstart import unknown

            cfg = unknown.without(cfg)
            bad = kind_problems(cfg)
        if bad:
            raise FactoryError(words.settings_unusable('; '.join(bad[:2])))
        plan.use_id_pattern(cfg.get('id_pattern'))  # the plan only: the kit's task ids stay card numbers
        if a.cmd in (
            'plan',
            'change',
            'queue',
            'run',
            'page',
            'health',
            'adopt',
            'merge-job',
            'machine',
            'summary',
            'protect',
            'status',
        ):
            try:
                setup.require_main_branch(root, cfg)  # the one place that says the branch of the settings is missing
            except FactoryError as e:
                raise FactoryError(refusals.no_settings() if not config_path(root).is_file() else e) from None
        if a.cmd == 'doctor':
            if not config_path(root).is_file():
                print('PROBLEM ' + refusals.no_settings(), kitid.line(), sep='\n')
                return 1
            try:
                missing = setup.require_main_branch(root, cfg)
            except FactoryError as e:  # one more problem among the rest, not a stop
                print('PROBLEM ' + str(e))
                missing = True
            return 1 if setup.doctor(cfg, root=root) or missing else 0
        if a.cmd == 'release-card' and cfg.get(
            'page_issue'
        ):  # with a page the owner answers there: an answer given here is not on its record
            raise FactoryError(
                words.say(
                    'This project has a page, and a card is answered there',
                    'An answer given here would be missing from the page and its records',
                    'Use the buttons on the page, or the command it prints',
                )
            )
        if a.cmd == 'health' and a.post and '/' not in str(cfg.get('repo', '')):
            raise FactoryError('health --post needs the repository: run set-up and give it')
        done = dispatch.run(a, root, cfg, ready, runner_gh, merge_gh)
        if done is not None:
            return done
    except FactoryError as e:
        print('refused: %s' % e, file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as e:  # a file the command needs is missing, unreadable or not UTF-8: one line
        print('refused: %s' % refusal(e), file=sys.stderr)
        return 1
    return 2


if __name__ == '__main__':
    sys.exit(main())
