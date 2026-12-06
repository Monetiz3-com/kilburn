"""freshstart.namecheck: the words of a plan that look like names, for the owner to look over before anything is posted.
It is a list of words that look like names, in any script that has capitals: it does not know which words are private.
A candidate is a run of capitalised, all-capitals or mixed-case words (a digit may be part of it), said at least once,
that is not a requirement number, not one of the kit's own words standing alone and not one of the ordinary words of
ORDINARY (a fixed list: never decided by what the text itself holds); every web link and e-mail address is one too.

What it covers: those words, in the text a plan change would post. What it does not: a name written without capitals
(a script that has none), a name that is also one of the ordinary words of ORDINARY, and a private word that looks
like none: the owner's own list (`factory precheck --private-names`) is for those."""

import re
import unicodedata

WORD = re.compile(r"[^\W_](?:[^\W_]|['’.-])*")
LINK = re.compile(
    r'https?://[^\s)>\]"\'`]+|(?<![\w.+-])[\w.+-]{1,64}@[\w-]+(?:\.[\w-]+)+'
)  # a bounded start, so that a long token with no @ in it is not tried from each of its letters
ID = re.compile(r'^[A-Z]{1,4}-?\d+$')
KIT = (
    frozenset(  # the kit's own words: hidden only when one stands alone, shown whole inside a run ("Factory Holdings")
        'Goal Goals Acceptance Requirement Requirements Wave Waves Task Tasks Card Cards Plan Plans Spec Specs Build '
        'Review Owner Factory Kilburn Closing Reopening Reopen Status Notes Summary Overview Scope Risk Risks Later '
        'Retired Done PRD README TBD TODO'.split()
    )
)
ORDINARY = frozenset(  # ordinary words that start a sentence, a heading or a title: never shown as a name
    'The This That These Those When Where What Which Who Whom Whose Why How While With Without Within Each Every '
    'Any All Not No Yes And But Or For From Then There Here They Their Them Its It If In On At As An A Is Are Was '
    'Were Be We Us You Our Your My Me I He She His Her Use Using Add Adds Set See Run Make After Before Because '
    'Since Also Only Both Some Such Step Steps Never Always Must Should Will Can May Might Could Would Do Does '
    'Did Has Have Had Let Once Client Customer Customers User Users Team Teams Dr Mr Mrs Ms Prof Sir Note Notes '
    'Example Examples Please Thanks Today Tomorrow Yesterday First Second Third Next Last New Old One Two Three '
    'Other Another Many Most More Less Instead Otherwise However Therefore Thus So Yet Still Even Just Now Soon '
    'Later Again Too Very Much Little Check Checks Test Tests Fix Fixes Update Updates Remove Removes Create '
    'Creates Read Write Open Close Start Stop January February March April June July August September October November '
    'December Monday Tuesday Wednesday Thursday Friday Saturday Sunday Ask Asks Give Keep Put Take Say Tell Describe '
    'Name Names Explain List Show Write Choose Decide Define Include Exclude Allow Ensure Provide Support Handle Store '
    'Send Receive Return Accept Reject Approve Verify Validate Delete Edit View Save Load Import Export Install '
    'Architecture Services Service Outside Inside Data Design Process Rules Rule Goal Part Parts Area Areas Item Items '
    'Section Sections Document Documents File Files Page Pages Key Keys Value Values Type Types Field Fields '
    'Final Prohibited Deciding Environment Number'.split()  # (the labels of the goal contract)
)
LOOKS = (
    'This is a list of words that look like names, for you to look over; it does not know which words are private: add '
    'your own with `factory precheck --private-names "Name, Other Name"`. A name written without capitals is not on '
    'this list, nor a name that is an ordinary word: put those on your own list.'
)


def ask(left, digest, cfg=None, root=None):
    """What `plan open` says when it stops: the words and links in groups, what the check is, and the yes to say."""
    from chatstart import namegroups

    got = namegroups.groups(left, (cfg or {}).get('repo') or '', namegroups.tracked(root) if root else ())
    root is None or namegroups.keep(root, got)
    return (
        'Words and links to say yes to: %d groups, one typed yes for each:\n%s\n%s\nNothing is posted until you '
        'say yes, yourself at a terminal: factory names --yes %s   (this says yes to %d names and links)'
    ) % (len(got), '\n'.join(namegroups.words(got)), LOOKS, digest, len(left))


def _looks(word):
    letters = [c for c in word if c.isalpha()]
    first = next((c for c in word if c.isalnum()), '')
    mixed = any(c.islower() for c in word) and any(c.isupper() for c in word[1:])
    return bool(letters) and (first.isupper() or mixed or (len(letters) > 1 and all(c.isupper() for c in letters)))


def _word(text):
    return text.strip(".'’-")


LITERALS = frozenset('None True False Null NULL NaN'.split())  # the values of code, written with a capital in prose
START = re.compile(
    r"""(?:.*[.!?:;|]\s+)?(?:(?:[#>*+\-`"'(\[_]|\d+[.)])(?:[#>*+\-`"'(\[_\s]|\d+[.)])*)?"""
)  # what may stand before a word that starts: a marker, then markers and spaces (no quantifier inside a quantifier)


def _starts(plain, at):
    """True when the word at `at` starts a line, a sentence, a heading, a list item or a table cell."""
    return bool(START.fullmatch(line_before(plain, at)))


def line_before(plain, at):
    """The text before `at` on its line, the last 200 characters of it at most (the search stops there)."""
    low = max(0, at - 200)
    return plain[plain.rfind('\n', low, at) + 1 if plain.rfind('\n', low, at) >= 0 else low : at]


def _run(words, found, mid=None, first=True, seen=None, weight=1):
    """Put a closed run into `found`: without the ordinary words at its front, and not a lone word of the kit's own.
    A run cut at its front stands after another word; `first` says whether it began where a sentence does, and `mid`
    collects the lone words seen anywhere else (a word is counted in `seen` each time it starts a sentence)."""
    lit = [w for w in words if w in LITERALS]
    words = [w for w in words if w not in LITERALS]
    if lit and len(words) == 1 and first:
        return  # "Counting None gives 0": a sentence about a value of the code, not a name
    cut = False
    while words and words[0] in ORDINARY:
        words, cut = words[1:], True
    if words and not (len(words) == 1 and words[0] in KIT):
        found.add(' '.join(words))
        if mid is not None and len(words) == 1 and (cut or not first):
            mid.add(words[0])
        elif mid is not None and len(words) == 1:
            seen[words[0]] = seen.get(words[0], 0) + weight


def candidates(text):
    """Every capitalised run, other word that looks like a name, link and address of `text`, sorted. A run of
    capitalised words on one line is one entry ("Acme Corp"); a full stop or a word that is no name ends it. A word
    is left out when it is in ORDINARY (an ordinary word that starts a sentence or a title, a month, a weekday), or in
    KIT and stands alone, or when it stands alone, only ever begins a sentence, a heading, a list item or a table cell,
    and is there more than once, or is the first word of a heading, or is also written in small letters (a name written
    once at the start of a sentence is still shown)."""
    text = re.sub(r'\\u[0-9a-fA-F]{4}', ' ', text)  # a character written as an escape (\u201c) is no word
    links, plain, run, after, begin = set(LINK.findall(text)), LINK.sub(' ', text), [], 0, 0
    runs, mid, seen = set(), set(), {}

    def close():
        nonlocal run
        head = re.fullmatch(r'\s{0,3}#{1,6}\s*', line_before(plain, begin))  # a heading's first word
        _run(run, runs, mid, _starts(plain, begin), seen, 2 if head else 1)
        run = []

    for m in WORD.finditer(plain):
        word = _word(m.group(0))
        name = len(word) > 1 and not ID.match(word) and _looks(word)
        if not (name and run and not plain[after : m.start()].strip(' \t')):  # not the same run: the last one is closed
            close()
        if name and not run:
            begin = m.start()
        run += [word] * name
        after = m.end()
        if not name or m.group(0).endswith('.'):  # a word that is no name, or a full stop, closes the run
            close()
    close()
    lower = set(re.findall(r'[a-z]\w*', plain))  # a word that only starts sentences and is also written small is plain
    plain_word = {x for x in runs if ' ' not in x and x not in mid and (seen.get(x, 0) > 1 or x.lower() in lower)}
    plain_word |= {x for x in runs if x.isupper() and len(x) > 1 and x.capitalize() in ORDINARY}  # BEFORE, ALWAYS
    return sorted(links | (runs - plain_word))


def invisible(text):
    """The sentence that refuses a text holding a character that is not shown (a zero-width one, say), or ''."""
    hidden = sorted({c for c in text if unicodedata.category(c) == 'Cf'})
    if hidden:
        return 'The plan holds a character that does not show (%s): a name could hide in it. Take it out.' % ', '.join(
            'U+%04X' % ord(c) for c in hidden
        )
    return ''
