"""readers: turn ONE file into names, imports and kind, by the language's parser or by rules; they hold no state of the
repository and know nothing of the map. The map (`codemap`) assembles what they read, stores, queries and renders it."""

from . import notebook, pyread, rules, scala  # noqa: E402, F401  (each registers the reader of its languages)
from .analyse import READERS  # noqa: E402


def is_read(lang):
    """Is this language read (by a parser or by rules), not only counted? One answer for the map, the plan check, the
    spec grade and the doctor."""
    return lang in READERS
