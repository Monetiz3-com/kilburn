"""`factory analysis` and `factory map ask`: the analysis's entries in the command line: its parser entry and what they
do. The words of a question are chosen by a model, which is run only through the runner's own launch and never from the
map, so `ask` is routed here and not into the map's own commands."""

import argparse


def add(sub):
    s = sub.add_parser('analysis', help="what a model's description of the code holds, and how much of it is stale")
    s.add_argument('args', nargs=argparse.REMAINDER, help='status, then its own options')


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'analysis':
        from analysis import report

        return report.status(root, a.args)
    if a.cmd == 'map' and a.args[:1] == ['ask']:
        return ask(root, a.args[1:], cfg)
    return None


def ask(root, args, cfg):
    """`factory map ask "<question>" [--commit REV]`: the answer in plain lines. It starts model runs (through the
    runner's own launch, `model.real`, with the project's settings), so it starts none where no agent may: not while a
    halt or a pause of the team stands (the core's `halts.agents_held`), and not with the setting `analysis` off. The
    runs count in the day's `analysis_runs_per_day` with the refresh's. Inside an agent's run the command line refuses
    it before it gets here (the core's table of the owner's commands). 0 when it answered, 2 for one not typed whole."""
    from analysis import ask as asking
    from analysis import model, report, run
    from sfk import halts
    from sfk.common import FactoryError

    commit, words = report.commit_of(args, None)
    question = ' '.join(words or []).strip()
    if words is None or not question:
        print('factory map ask: give the question in words, in quotes; --commit takes a commit, such as HEAD')
        return 2
    if cfg.get('analysis') != 'on':
        raise FactoryError(
            'map ask is off: the setting `analysis` is off. To turn it on, tell the team: '
            '`factory inbox turn the analysis on`'
        )
    held = halts.agents_held(cfg, root)
    if held:
        raise FactoryError(
            'map ask starts a model run, and none starts now: %s. `factory resume`, or the owner on the page, lifts it'
            % held
        )
    limit = int(cfg.get('analysis_runs_per_day', 40))
    if run.runs_today(root) >= limit:
        raise FactoryError(
            "map ask: the day's model runs of the analysis are used (`analysis_runs_per_day` is %d)" % limit
        )
    for text in asking.ask(root, commit, question, run.metered(root, limit, model.real(cfg, root))):
        print(text)
    return 0
