"""The plan reader's contract for tests of the infrastructure's pass, apply, drift and spend: a plan file holding a
count (`{"made": 1}`) is read as the reader returns it, with lists, no unknown part, the cost from the sibling file
`<path>.cost` (None when there is none or it holds no number) and the hash of the bytes."""

import hashlib
import json
import sys
from pathlib import Path
from unittest import mock


def read(path, root):
    raw = (Path(root) / path).read_bytes()
    plan = json.loads(raw)
    try:
        cost = float((Path(root) / (path + '.cost')).read_text())
    except (OSError, ValueError):
        cost = None
    lists = {
        k: [('thing%d' % i, 'a_type') for i in range(int(plan.get(k, 0) or 0))] for k in ('made', 'changed', 'removed')
    }
    return dict(plan, **lists, replaced=[], wide=[], unknown=[], cost=cost, hash=hashlib.sha256(raw).hexdigest())


def says(plan):
    return 'The plan makes %d, changes %d and removes %d. %s' % (
        len(plan['made']),
        len(plan['changed']),
        len(plan['removed']),
        plan.get('note', ''),
    )


class OwnEntries(mock._patch_dict):
    """`patch.dict` of the module table that puts back only the entries it set. The plain one restores the whole
    table to what it was when it started, so a module first imported while the stand-ins were on (`infra.lint`, say)
    left the table while the package still held it, and the next import made a second module object: a test patched
    one and the code read the other, or not, by which files had run before."""

    def _unpatch_dict(self):
        for name in self.values:
            if name in self._original:
                sys.modules[name] = self._original[name]
            else:
                sys.modules.pop(name, None)


def start(modules):
    """The infrastructure modules named (`'infra.plan'`, `'infra.lint'`) replaced by stand-ins where the code reads them
    from: the module table and the package's own attribute (`from . import lint` takes the attribute once any earlier
    test in the same process has imported the real one). Undone by `mock.patch.stopall`."""
    import infra

    OwnEntries(sys.modules, modules).start()
    for name, module in modules.items():
        mock.patch.object(infra, name.split('.')[1], module, create=True).start()
