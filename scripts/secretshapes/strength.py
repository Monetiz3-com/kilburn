"""How strong a find is and how a list of finds is said: a value of a secret's shape, then a secret beside its name,
then a credential file known only by its name (not opened). It words; the core decides what to withhold."""

WEAK = ('a secret written out beside its name', 'a password in an address')  # the kinds that go by a name
NAMED = 'a credential file by its name'
FIRST = 5  # entries said of one tier


def tier(kind):  # 0 a value of a secret's shape, 1 a secret beside its name, 2 a credential file by its name only
    return 2 if kind == NAMED else 1 if kind in WEAK else 0


def say(names):
    """At most `FIRST` entries: a folder of three or more names is one with its count; then `and N more`."""
    tops = {}
    for n in names:
        tops.setdefault(n.split('/', 1)[0] + '/' if '/' in n else '', []).append(n)
    big = [(d, v) for d, v in tops.items() if d and len(v) >= 3 and len(names) > FIRST][:FIRST]
    lone = [n for n in names if not any(n in v for _, v in big)]
    more = len(lone) - FIRST + len(big)
    got = ['%s (%d files)' % (d, len(v)) for d, v in big] + lone[: FIRST - len(big)]
    return ', '.join(got) + ' and %d more' % more * (more > 0)


def sentence(found, kinds, read, total, unread=False):
    """The item for whoever administers GitHub: the finds by strength, the strongest first."""
    out = []
    for t, what, todo in (
        (0, 'hold a key or a token of a known shape', 'each must be rotated first: revoked and replaced, not deleted'),
        (1, 'hold a password or a secret written beside its name', 'each must be rotated too'),
        (2, 'are credential files by their name (`.env`, a key file) and were not opened', 'rotate only what is real'),
    ):
        names = [n for n in found if tier(kinds.get(n, '')) == t]
        names and out.append('%d file(s) %s: %s (%s)' % (len(names), what, say(names), todo))
    more = '; the files not read may hold more' * bool(unread)
    head = "In the %d of %d tracked files I read, %d look like secrets: %%s. They are in the project's history%s"
    return head % (read, total, len(found), more) % '; '.join(out)
