"""What the plan reader takes out of a plan before anything is judged: facts only (the parts of a change, the statements
of a policy, the prefixes of address ranges, the names that differ), never a verdict. The core judges them."""

import ipaddress
import json
import re
import shlex
from pathlib import Path


def leaves(v):
    """The values at the bottom of a list or an object: strings, numbers, true, false, null."""
    inner = v.values() if isinstance(v, dict) else v
    return [x for y in inner for x in leaves(y)] if isinstance(v, (dict, list)) else [v]


def unknown(v):
    """Whether any part of an `after_unknown` value is true: it is not known until the apply."""
    return any(x is True for x in leaves(v))


def flat(v):
    """A value as one lower-case text without spaces, for the entries of the list that match by text."""
    return ''.join((v if isinstance(v, str) else json.dumps(v, sort_keys=True)).split()).lower()


def policy(doc):
    """[(effect, actions, principals, negated parts)] of the statements of a policy document (JSON, or read already);
    anything else raises."""
    st = (json.loads(doc) if isinstance(doc, str) else doc)['Statement']
    return [
        (
            s.get('Effect'),
            set(leaves(s.get('Action'))),
            set(leaves(s.get('Principal'))),
            {'NotAction', 'NotPrincipal'} & set(s),
        )
        for s in ([st] if isinstance(st, dict) else st)
    ]


def ports(rule, none=(0, 65535)):
    """(first, last) of the ports a rule covers: (0, 65535) for every port, `none` when it names none, () for a kind of
    message with no port."""
    proto, first, last = (
        str(rule.get('protocol', rule.get('ip_protocol'))).lower(),
        rule.get('from_port', rule.get('port')),
        rule.get('to_port'),
    )
    if proto in ('icmp', 'icmpv6', '1', '58'):
        return ()
    if proto in ('-1', 'all') or first in (-1, 0):
        return (0, 65535)
    return none if first is None else (first, first if last is None else last)


def ranges(v, rule, none=(0, 65535)):
    """[(prefix length, private, ports)] of each address range in `v`, in the ports of the object it sits in (`rule` for
    what sits in no object of `v`). A string with host bits set is no range, and 0.0.0.0/N is public."""
    if isinstance(v, str):
        try:
            net = ipaddress.ip_network(v)
        except ValueError:
            return []
        return [(net.prefixlen, net.is_private and int(net.network_address) != 0, ports(rule, none))]
    if isinstance(v, dict):
        return [r for x in v.values() for r in ranges(x, v, none)]
    return [r for x in v for r in ranges(x, rule, none)] if isinstance(v, list) else []


def pairs(v, key=''):
    """[(the nearest name above it, lower case, the value)] of each value at the bottom of `v`."""
    if isinstance(v, dict):
        return [p for k, x in v.items() for p in pairs(x, str(k).lower())]
    return [p for x in v for p in pairs(x, key)] if isinstance(v, list) else [(key, v)]


def documents(v):
    """The policy documents (a text or a mapping) under a name that holds `policy`, at any depth."""
    out = []
    for key, x in v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ():
        for doc in x if 'polic' in str(key).lower() and isinstance(x, list) else [x]:
            try:
                if 'polic' in str(key).lower() and isinstance(doc, (str, dict)) and policy(doc):
                    out.append(doc)
                    continue
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
            out += documents(doc)
    return out


def shape(rc):
    """(address, type, change, actions as one text) of an entry of resource_changes; a shape not expected raises."""
    name, kind, ch = rc.get('address', '?'), rc.get('type', '?'), rc.get('change') or {}
    sides = [ch.get(k) for k in ('before', 'after', 'after_unknown')]
    if not (isinstance(name, str) and isinstance(kind, str)) or any(
        x is not None and not isinstance(x, dict) for x in sides
    ):
        raise TypeError('the shape of a change')
    return name, kind, ch, '+'.join(ch.get('actions') or ())


def changed(change):
    """The sorted names whose value differs before and after, or is only known after the apply."""
    before, after, later = (change.get(k) or {} for k in ('before', 'after', 'after_unknown'))
    return sorted(
        k for k in set(before) | set(after) | set(later) if before.get(k) != after.get(k) or unknown(later.get(k))
    )


def computed(name, rules):
    """Whether a name is one the provider fills in (an id, an arn, a status), by the list."""
    return name in rules['harmless'] or name.endswith(tuple(rules['harmless_end']))


def unsure(rules, kind, later):
    """The attributes the list judges this kind on that are only known after the apply."""
    return sorted({r['attr'] for r in rules if r['type'] == kind and unknown(later.get(r['attr']))})


def named(kind, words):
    """Whether a name of a kind of resource holds one of `words` as a whole part of it."""
    return any('_%s_' % w in '_%s_' % kind for w in words)


ASSIGN = re.compile(r'[A-Za-z_]\w*=')


def lex(text):
    """The words of a command line, with `&&`, `||`, `;` and `|` as words of their own."""
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return text.split()


def one(words, rules, depth):
    """The words that name a program in one command: its first (after assignments, wrappers such as `sudo` and their
    options), and the script a runner is given (after its options, inside a `-c` text, or the module of `-m`)."""
    while words and (
        words[0] in rules['wrapper_args']
        or words[0].startswith('-')
        or ASSIGN.match(words[0])
        or Path(words[0]).name in rules['wrappers']
    ):
        del words[: 2 if words[0] in rules['wrapper_args'] else 1]
    if not words or Path(words[0]).name not in rules['runners']:
        return words[:1]
    for i, w in enumerate(words[1:], 1):
        if re.fullmatch(r'-\w*c', w) and words[i + 1 : i + 2] and depth < 3:
            return words[:1] + program(words[i + 1], rules, depth + 1)
        if w == '-m' and words[i + 1 : i + 2]:
            return words[:1] + ['./' + words[i + 1].replace('.', '/')]
        if not w.startswith('-'):
            return [words[0], w]
    return words[:1]


def program(cmd, rules, depth=0):
    """The words that name a program in each part of a command (a list is one command; a text is cut at `&&`, `||`, `;`
    and `|`)."""
    words, out, now = (list(map(str, cmd)) if isinstance(cmd, list) else lex(str(cmd or ''))), [], []
    for w in words if isinstance(cmd, list) else words + [';']:
        if w in ('&&', '||', ';', '|', '&'):
            out, now = out + one(now, rules, depth), []
        else:
            now.append(w)
    return out + (one(now, rules, depth) if isinstance(cmd, list) else [])
