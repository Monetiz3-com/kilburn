"""How the greps read their words, as GNU `getopt` does: a long option may be spelled by any unique start of it
(`--rec` for `--recursive`), `-d recurse` and its kin may stand anywhere among the options, and an option that takes
a value takes the next word. From this: whether the command searches a tree, whether it follows the links it finds,
and which words are its operands (the pattern first, then the paths)."""

import os
import re

NAMES = ('grep', 'egrep', 'fgrep', 'rgrep', 'zgrep', 'zegrep', 'zfgrep', 'ugrep', 'ug')
WITH = (  # the long options that take a value
    'after-context before-context binary-files context devices directories exclude exclude-dir exclude-from file'
    ' group-separator include label max-count regexp'
).split()
LONG = set(WITH) | set(  # the others
    'basic-regexp binary byte-offset color colour count dereference-recursive extended-regexp files-with-matches'
    ' files-without-match fixed-strings help ignore-case initial-tab invert-match line-buffered line-number'
    ' line-regexp no-filename no-group-separator no-messages null null-data only-matching perl-regexp quiet recursive'
    ' silent text unix-byte-offsets version with-filename word-regexp'.split()
)
SHORT = 'efmABCdD'  # the short options that take a value


def long_option(word):
    """The long option a word spells: itself, or the one option it is the start of; '' when it is none or several."""
    name = word[2:]
    hits = [o for o in LONG if o.startswith(name)]
    return name if name in LONG else hits[0] if len(hits) == 1 and name else ''


def parse(args):
    """(searches a tree, follows links, the operands, whether an option gave the pattern) of a grep's words."""
    tree = follows = patterned = False
    operands, i = [], 0
    while i < len(args):
        a, i = args[i], i + 1
        if a == '--':
            rest = args[
                i:
            ]  # the pattern may follow `--` (`grep -r -- -x src`); a later word that starts with a dash is
            if rest and not operands and not patterned:  # a file that is not there
                operands, rest = [rest[0]], rest[1:]
            operands += [w for w in rest if w[:1] != '-']
            break
        if a.startswith('--'):
            word, _, value = a.partition('=')
            opt = long_option(word)
            if opt in WITH and not _ and i < len(args):
                value, i = args[i], i + 1
            follows |= opt == 'dereference-recursive'
            tree |= opt in ('recursive', 'dereference-recursive') or opt == 'directories' and recurse(value)
            patterned |= opt in ('regexp', 'file')
        elif a.startswith('-') and a != '-':
            for k, ch in enumerate(a[1:], 2):
                follows |= ch == 'R'
                tree |= ch in 'rR'
                if ch in SHORT:
                    value = a[k:].lstrip('=')
                    if not a[k:] and i < len(args):
                        value, i = args[i], i + 1
                    tree |= ch == 'd' and recurse(value)
                    patterned |= ch in 'ef'
                    break
        else:
            operands.append(a)
    return tree, follows, operands, patterned


def recurse(value):
    """True when `value` spells the action `recurse` (any start of it that no other action shares)."""
    return len(value) >= 3 and 'recurse'.startswith(value)


def route(name, args, cwd):
    """(whether it reads hidden files: None when it is no tree search, the paths it reads) of a grep command. A word
    built when the command runs may be `-r`, or the pattern: it is read as a tree search, and of the operands only
    those that are a path or a pattern of paths count (the pattern is not told from them)."""
    tree, _, operands, patterned = parse(args)
    built = any(re.search(r'\$|`', a) for a in args)
    if built:
        return True, [o for o in operands if re.search(r'[*?\[{]', o) or os.path.lexists(os.path.join(cwd, o))]
    return (True if tree or name == 'rgrep' else None), (operands if patterned else operands[1:])
