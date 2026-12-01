"""The question set-up asks of an existing project: whether a model should describe its code. Asked only where a model
tool of the project has a sign-in on this computer (the subscription it would run on); it first says what describing the
code would take (the report with nothing described yet: areas, runs, hours), then that it starts model runs on the
subscription, and Enter means no. Nothing runs here: the answer is a setting, and the runner does the rest."""

from codemap import MapError

from analysis import report
from sfk import adapters
from sfk.common import FactoryError

QUESTION = (
    'Describe your code with a model, for the planners and builders to read? This starts model runs on your '
    'subscription (y/n)'
)


def signed_in(cfg):
    """True when a model tool of the settings has its sign-in file on this computer."""
    for side in cfg['models'].values():
        try:
            where = type(adapters.for_model(side)).signin_source()
        except FactoryError:
            continue
        if where is not None and where.exists():
            return True
    return False


def question(ask, cfg, root):
    """{'analysis': 'on'} when the owner said yes (`ask` is the interview's asker), else {}: the default is off, so
    no is not written; nothing is asked where no model tool is signed in, or when what it would take cannot be told."""
    if not signed_in(cfg):
        return {}
    try:
        ask.out('\n'.join(report.report(root, 'HEAD', dict(cfg, analysis='on'))))
    except MapError as e:  # git did not list or read the files: said in plain words, and no question
        ask.out(
            'I could not read the files of the project (%s), so I do not ask what describing the code would take.' % e
        )
        return {}
    except (FactoryError, OSError, KeyError, ValueError) as e:  # no map can be built here: no question
        ask.out('I could not tell what describing the code would take (%s), so I do not ask.' % e)
        return {}
    said = ask(
        'analysis',
        QUESTION,
        'n',
        lambda v: None if str(v).lower() in ('y', 'n', 'yes', 'no') else 'answer y or n',
    )
    return {'analysis': 'on'} if str(said).lower() in ('y', 'yes') else {}
