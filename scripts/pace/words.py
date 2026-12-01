"""What the page says of the pace, in plain words: the ask when there is one, what went wrong in reading it, and the way
to run faster only while cards wait for an agent. It says what the budget decided and decides nothing."""

from pace import choice


def line(n, caps, facts):
    """The words to add to the page's sentence about the number of agents: `n` run at once, `caps` the budget's limits
    and `facts` the tick's (`pace` is what the owner asked for, `waiting` the cards that need an agent)."""
    asked, out = facts.get('pace'), ''
    if asked:
        out += ' You asked for %d at most (factory pace).' % asked
    if choice.NOTE['kept']:
        out += ' GitHub could not be read, so the pace of the last read stands.'
    if choice.NOTE['ignored'] is not None:
        out += ' The pace on GitHub is not a whole number of 1 or more, so the setting stands.'
    if facts.get('waiting', 0) > n:  # the hint only while cards wait for an agent
        out += (
            ' Cards wait for an agent: "factory pace faster" lets one more run.'
            if n == caps['parallel']
            else ' Cards wait for an agent, and a faster pace would not start more now.'
        )
    return out
