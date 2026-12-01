"""`factory pace`: the command line's door to the pace: its parser entries, and the branch that reaches what it does."""


def add(sub):
    s = sub.add_parser('pace', help='run faster or slower: ask for more or fewer agents at once, for a time')
    s.add_argument('words', nargs='*', help='faster, slower, auto or a number of agents; nothing shows the pace')
    s.add_argument('--for', dest='hours', type=int, default=8, help='hours it lasts (default 8), then the setting')
    s.add_argument('--who', default='', help='the owner who asks (needed only with more than one owner)')


def run(a, root, cfg, ready, runner_gh, merge_gh):
    if a.cmd == 'pace':
        from . import act

        return act.act(a, root, cfg, runner_gh(ready(cfg)))
    return None
