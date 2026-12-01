"""codemap: a computed map of a project's code, a pure function of one commit. See INTERFACE.md for the functions.

Standard library only, Python 3.9+. It reads git's objects, never the working tree; it runs nothing from the project;
it says how it read each file (by the language's parser, by rules, by size only) and never claims more."""


class MapError(Exception):
    """A problem to tell the person in plain words (not a git repository, no such commit, a link out of the tree)."""


from .builder import build, ensure  # noqa: E402
from .gitio import commit_of as resolve_commit  # noqa: E402
from .query import area, file_record, matching, owner_text, top  # noqa: E402

__all__ = [
    'MapError',
    'build',
    'ensure',
    'top',
    'area',
    'file_record',
    'matching',
    'owner_text',
    'resolve_commit',
]
