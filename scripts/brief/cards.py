"""The cards of a plan's tasks, found by the task's id, so a task moved to another wave file is still the same task."""

from .signature import task_key


class Cards(dict):
    """{`Wave task:` key: card}; a lookup by a key that is not there finds the card of the same task id in any wave.
    Ids are unique across waves, so a task moved to another file keeps its card and does not open a second one."""

    def _find(self, key):
        tid = task_key(key)
        return next((v for k, v in self.items() if task_key(k) == tid), None)

    def __contains__(self, key):
        return dict.__contains__(self, key) or self._find(key) is not None

    def get(self, key, default=None):
        if dict.__contains__(self, key):
            return dict.__getitem__(self, key)
        found = self._find(key)
        return default if found is None else found
