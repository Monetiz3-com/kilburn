"""The signature of a brief, and what changed between the one a card was built under and the one it has now."""

import hashlib
import re

from .text import normal

SIGNED = ('goal', 'acceptance', 'must not change', 'how it is undone')
VERSION = '2'
META = re.compile(r'^(?:Paths it may change:|Wave task:).*$', re.M)  # trail the last section: taken apart, not twice
ADDED_IN_2 = frozenset(('task:must_not', 'task:undo', 'task:depends', 'task:risk', 'task:reach'))


def brief_sig(sections, paths_line, answers=()):
    """Twelve characters taken of the normal form of what the reviewers were shown: the goal, the acceptance, the
    must-not and undo sections, the paths line and the owner's answers to the card's questions. A mark, a comment and
    a title are not in it."""
    parts = [k + '\n' + normal(META.sub('', sections.get(k, ''))) for k in SIGNED]
    parts += ['paths\n' + normal(paths_line)] + ['answer\n' + normal(a) for a in answers]
    return hashlib.sha256('\x1e'.join(parts).encode('utf-8')).hexdigest()[:12]


def task_key(marker):
    """The id of a task from its `Wave task: <wave>/<id>` marker. Ids are unique across waves, so a task moved to
    another wave is the same task."""
    return (marker or '').rsplit('/', 1)[-1]


def _risks(value):
    return {r for r in (value or '').split(',') if r}


def changed(stored, current):
    """The keys whose line is not what the card was built under: a key new to the card, one it no longer has and one
    that differs. A signature made before version 2 skips only the keys that version added (the task's own fields and
    the `depends:` keys of what it consumes), never a requirement or a name; a `depends:` key it has is still compared.
    A risk is compared as additions only: one the plan dropped is no change, because its label stays. A field whose
    words differ only in their whitespace (its `~n` twin is the same on both sides) is not changed."""
    old = '_v' not in stored
    keys = (set(stored) | set(current)) - {'_v'}
    out = []
    for k in sorted(keys):
        if k.endswith('~n'):  # a field's words with their whitespace collapsed: it settles the field's own key
            continue
        if k not in current:
            out.append(k)
        elif k not in stored:
            if not (old and (k in ADDED_IN_2 or k.startswith('depends:'))):  # keys the older reading did not have
                out.append(k)
        elif k == 'task:risk':
            if not _risks(current[k]) <= _risks(stored[k]):
                out.append(k)
        elif current[k] != stored[k]:
            twin = k + '~n'
            if not (twin in stored and twin in current and stored[twin] == current[twin]):  # not a whitespace edit
                out.append(k)
    return out


def words(keys, current):
    """What to say of each changed key: a requirement the task no longer has is `no longer assigned`, one that is
    retired or gone in the requirements file is `gone`, any other is `changed`."""
    out = []
    for k in keys:
        if k not in current:
            out.append('%s is no longer assigned to this task' % k)
        elif current[k] == 'gone':
            out.append('%s is gone' % k)
        else:
            out.append('%s changed' % k)
    return out
