"""The risk labels of an open card: the plan adds, an owner removes, and the plan saying so once is all it does."""

NOTE = 'The plan no longer names %s; an owner removes the label to release its review.'


def to_add(risk, labels):
    """The risk labels the plan names that the card does not have."""
    return [r for r in risk if r not in labels]


def dropped(risk, labels, risk_labels, added_by_kit):
    """The risk labels the card carries that the plan once named and no longer does: labels of the risk kind that the
    kit itself put on the card (a person's own label was never the plan's), which the plan's task does not list."""
    return [lb for lb in labels if lb in risk_labels and lb in added_by_kit and lb not in risk]


BACK = 'The plan still names %s, so it was put back after it was taken off; to release its review, change the plan.'


def _said(comments, logins):
    names = {x.lower() for x in ([logins] if isinstance(logins, str) else logins) if x}
    return ' '.join(
        c.get('body') or '' for c in comments if ((c.get('user') or {}).get('login') or '').lower() in names
    )


def unsaid(gone, comments, logins):
    """The dropped labels the kit's accounts (one name or several) have not yet said so of: one note each in all,
    however many passes and whichever account made them."""
    said = _said(comments, logins)
    return [lb for lb in gone if 'no longer names %s;' % lb not in said]


def unsaid_back(back, comments, logins):
    """The labels put back after someone took them off that the kit's accounts have not yet said so of: once each."""
    said = _said(comments, logins)
    return [lb for lb in back if 'still names %s,' % lb not in said]
