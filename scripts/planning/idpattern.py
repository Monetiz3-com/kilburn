"""A command that reads a project's own requirement ids leaves the plan's id pattern as it found it.

The pattern is one setting of the plan (`plan.REQ_LINE`). Reading the settings of a project sets it, so whatever ran
before in the same process must not decide what the next command reads: an entry that reads settings puts it back
when it returns, or when it fails.
"""

from functools import wraps


def kept(entry):
    """`entry`, run so that the plan's id pattern is the same after it as before it."""

    @wraps(entry)
    def run(*args, **kwargs):
        from sfk import plan

        before = plan.REQ_LINE
        try:
            return entry(*args, **kwargs)
        finally:
            plan.REQ_LINE = before

    return run
