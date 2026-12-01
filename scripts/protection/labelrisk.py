"""The risk a card carries, read from the card's own history: a risk label counts once anyone added it, and only an
owner's removal takes it off (a builder with a token to write issues cannot lower what its own change needs). The
words of the refusals; the reading is `carried` in `sfk/mergejob.py`."""

NOT_WHOLE = (
    "the card's history from GitHub does not account for the label %s: if the label was renamed, take it off this card "
    'and put it back (that makes the event this check needs); otherwise waiting and reading again'
)
MARK = '<!-- risk-label-removed:%s -->'
SAID = 'Factory: the risk label %s was removed by %s, who is not an owner: it still counts.\n\n' + MARK
