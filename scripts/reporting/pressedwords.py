"""What a refused press means to the owner, in plain words. The refusals themselves are decided in
`sfk/decisions.py`; this says what each means and what to do."""


def in_words(why):
    """What a refusal means to the owner, with what to do: the reader's own reasons name items and versions."""
    why = str(why)
    if 'is not the current version' in why:
        return 'the change moved on after you pressed, so press again on the version now shown'
    if 'is not waiting for the owner' in why:
        return 'it is not waiting for you any more, so there is nothing to do'
    if 'does not offer' in why:
        return 'that choice is not one this item offers, so press one of the buttons shown'
    if 'hold ran out' in why:
        return 'your hold ran out, so press again if you still want to hold it'
    if 'later decision replaced' in why:
        return 'a later press of yours replaced it, so nothing is needed'
    if 'conflicting decisions' in why:
        return 'you pressed two different choices for it, so a person has to look at it'
    if 'agent account' in why or 'is not an owner' in why or 'signature' in why or 'signed' in why:
        return 'it could not be believed as yours, so press again on the page'
    return 'it could not be used, so press again on the page'
