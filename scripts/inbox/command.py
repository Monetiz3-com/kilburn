"""`factory inbox`: the command line's one door into the inbox: its parser entry, and what it does."""


def add(sub):
    s = sub.add_parser('inbox', help='tell the team something: a need, a change, a question; it is kept until answered')
    s.add_argument('words', nargs='+', help='what you want to say, in your own words')


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'inbox':
        code, said = command(lambda: runner_gh(ready(cfg)), cfg, root, a.words)
        print(said)
        return code
    return None


def command(gh, cfg, root, said):
    """`factory inbox <words>` keeps what was said; `factory inbox answer <n> <words>` answers a question the team
    asked. (exit code, what to print), in the owner's words."""
    import os

    from sfk.common import FactoryError, refuse_inside_agent

    from . import answerwords, questions, store, words

    try:
        if said[0] == 'ask':  # a job asks the owner: allowed in a run; it only leaves the question in the run's folder
            questions.ask(cfg, root, ' '.join(said[1:]), os.environ)
            return 0, answerwords.ASKED_SAVED
        gh = gh() if callable(gh) else gh  # (the command line hands a way to sign in, which `ask` never needs)
        if said[0] == 'answer' and len(said) > 2 and said[1].isdigit():
            refuse_inside_agent('inbox answer')  # an agent may not answer its own question
            return 0, store.answer(gh, cfg, int(said[1]), ' '.join(said[2:]), root)
        who = 'an agent run' if os.environ.get('FACTORY_AGENT_RUN') else 'a person'
        return 0, words.kept(store.write(gh, cfg, ' '.join(said), who, root=root))
    except (store.Withheld, FactoryError) as e:
        return 1, str(e)
