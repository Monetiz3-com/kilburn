"""freshstart.hookless: the words said when a model tool whose hook is not shown working is not started on a project
that can reach a cloud. The refusal is the core's (`agents.hookless_start`); this is what it says.

What it covers: a tool the kit has not wired a hook for, or has wired and shown with a stand-in only (docs/CODEX.md),
in a run that is not in a container, on a project whose answer to "can its tools change a cloud or a server" is yes
or not sure; with no answer, when the deploy scan finds signs or a cloud tool is on the path; and with the answer no,
unless the owner's own typed words are on record for the files as they are. What it does not: a tool whose hook a real
run has shown working, and a cloud reached by a tool the list here does not know."""

from sfk.common import FactoryError


class Refused(FactoryError):
    """The start this module's words refuse: the runner parks the card as one that cannot run, not as a failed try."""


STATE = {  # what the adapter's `hook_state()` says, in words
    'none': 'no guard is wired for its tools',
    'standin': 'the guard for this tool is wired and tested with a stand-in, not yet run against the real tool',
}
SAY = (
    'The %s tool does not run here: %s, and this project can reach a cloud or a server. Its commands would run '
    "with no guard shown working. Run the project's agents in a container (the sandbox setting), use a model tool the "
    'kit guards, or answer no, if it is true, to the question whether its tools can change a cloud or a server'
)


TOOLS = 'aws gcloud gsutil az doctl heroku flyctl wrangler kubectl helm terraform tofu pulumi'.split()


def is_refusal(why):
    """True when `why` is this module's sentence for a tool that does not run here (`SAY`)."""
    return str(why).startswith('The ') and ' tool does not run here: ' in str(why)
