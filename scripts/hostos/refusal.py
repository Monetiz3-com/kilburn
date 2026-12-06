"""hostos.refusal: what is refused on a computer the kit's guard does not yet cover. The one sentence is said by every
command that would start an agent; whether an agent may start is decided by the callers in the core, which ask first."""

from . import host

AGENTS = (
    'The kit starts no agent on Windows itself yet: its guard does not judge PowerShell or cmd, and an agent that '
    'nothing guards is not what this kit is for. What only reads, and set-up, work here; to run agents, run the kit '
    'inside WSL.'
)
NOT_TESTED = 'not tested here: the kit starts no agent on Windows'


def agents_refused():
    """The sentence of AGENTS on a Windows host, else ''. It asks `host` by name so a test can force the answer."""
    return AGENTS if host.is_windows() else ''
