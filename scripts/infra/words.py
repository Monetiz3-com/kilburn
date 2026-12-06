"""What the settings check says when a project's infrastructure settings cannot work, each with the one fix."""

NOT_ON_MACHINE = (
    'infra_plan_cmd, infra_apply_cmd and infra_drift_cmd run only on the separate checks machine, because the account '
    "they change must never be reachable from the computer the agents run on: set checks_on to 'machine' (and set the "
    'machine up) or empty these commands'
)
APPLY_NEEDS_PLAN = 'infra_apply_cmd applies only a saved plan, so it needs infra_plan_cmd to make one: set that command'
APPLY_NEEDS_STAGING = (
    'infra_apply_cmd is a step of the release, before staging, so it runs only where staging does: set staging_cmd '
    'too, or the apply would wait without a word'
)
NEEDS_BACKEND = (
    'infra_backend must name the one place the infrastructure state lives (for example s3://bucket/key), so that a '
    'change cannot move it somewhere you did not choose: set it'
)

REFUSED = 'The change to the infrastructure is refused before any plan is made: %s'
PLAN_FAILED = 'The plan could not be made (%s), so nothing can be approved: fix what it names and push again'
NO_WRAPPER = (
    "No plan is made: the code of a change must not run without the owner's container wrapper, and none is set on "
    'the checks machine. Set it there (FACTORY_GRADE_WRAPPER, docs/SETTINGS.md), then push again'
)
SUMMARY = '%d made, %d changed, %d removed, %d replaced'
TITLE = 'Approve the plan for infrastructure change #%d'
CHANGED = 'The plan changed since you looked: please look at the new one.'
ONCE = (
    'The kit applies infrastructure once, at the step before staging, to the one account the command names; it does '
    'not apply it again at production: a project with a separate production account runs that through its own '
    'production_cmd.'
)
APPROVES = 'Approving says you accept exactly this plan and no other. ' + ONCE
APPROVED = 'the owner approved plan %s of change #%d'
GONE = 'the plan of change #%d is gone, so there is nothing to approve'

SUPERSEDED = 'Change #%d is superseded by this one: nothing to approve for it.'
LANDED = 'This change has landed; its apply waits for your %s.'
DATA_TITLE = 'Approve the removal that cannot be undone in infrastructure change #%d'
DATA = (
    'Yes, remove %s: its data cannot be recovered. This second yes is separate from the first, and only it allows that.'
)
REMOVAL = 'the owner said yes to the removal of data in plan %s of change #%d'
NO_PLAN = 'the landed infrastructure change has no plan that was made for it, so it is not applied'
NOT_APPROVED = 'plan %s of the landed infrastructure change has no yes from an owner, so it is not applied'
NEEDS_SECOND = 'plan %s removes data or opens access (%s) and needs the second, separate yes of an owner: not applied'
GONE_FILE = 'the saved plan %s is gone or cannot be read, so it is not applied: please look again'
CHANGED_FILE = 'the saved plan %s is not the plan the owner approved, so it is not applied: please look again'
NEEDS_UNCHECKED = (
    'plan %s cannot be checked against the spend limit, because the record of what was spent is lost, and needs the '
    'second, separate yes of an owner: not applied'
)
NO_REFUSED = 'the list of changes that need a second yes cannot be read, so nothing is applied'
MOVED = 'the account changed since the plan, so nothing was applied: make the change again so that it is planned again'
REPLANNED = 'the account changed since the plan, so nothing was applied: a new plan %s was made and needs your yes'
CUT = 'the machine stopped in the middle of applying plan %s: it is looked at again before anything more is applied'
APPLYING = 'applying %s; was %s'
APPLIED = 'applied %s'
COSTED = ' cost %r'  # the cost the apply spent, kept in the status so that the total can be rebuilt from GitHub
FAILED = 'the infrastructure apply failed: %s'

PAUSED = 'the owner paused the team, so no infrastructure plan or apply runs until the owner resumes it'
HELD = 'the owner holds plan %s of the landed infrastructure change, so it is not applied: approve it to let it go'
HOLDING = 'the owner holds plan %s of change #%d: it is not applied until the owner approves it'

NO_LIMIT = 'No spend limit is set.'
UNCHECKED = (
    'The total spent so far cannot be checked, because the record of it kept on this computer is shorter than what '
    'GitHub shows was applied, so the spend limit cannot be checked: your second yes for this apply stands in for it.'
)
REBUILT = 'The record of what was spent on this computer was lost: %.2f of the total is rebuilt from what GitHub shows.'
UNCHECKED_TITLE = 'Approve infrastructure change #%d without a check of the spend limit'
COST_UNKNOWN = 'The cost is unknown, so this needs you.'
COST = 'The plan costs %.2f and %.2f is already spent, %.2f in all, within the limit of %.2f.'
OVER = 'Over the spend limit: costs %.2f, %.2f already spent, %.2f in all, limit %.2f; no approval can apply it'

DRIFT_TITLE = 'The account changed outside the factory'
DRIFT_WHY = (
    'The check of the account found a difference that no change of the factory made: %s. Nothing was changed by the '
    'machine. Two ways out: put it in the code (a change to the infrastructure files so that they say what the account '
    'now is), or undo it (a plan that goes back, which needs the approval of an owner like any plan).'
)
DRIFT_ACCEPT = ('the difference is in the code, or a plan that undoes it is approved and applied',)
# The contract of infra_drift_cmd: it writes a plan where FACTORY_INFRA_PLAN says, as infra_plan_cmd does, from a
# refresh-only run. It exits 0 when it could check. A plan with anything made, changed, removed or replaced is a
# difference; any other exit code means the check failed (said in the pass, no card, tried again at the next time).
DRIFT_FAILED = 'the check of the account could not be made (%s): it is tried again at the next time'

NEEDS_SHOW = (
    "infra_show_cmd must be the tool's own reading of the saved plan (for example tofu show -json), so that the words "
    'the owner approves come from the plan itself and not from a file the change wrote: set it'
)
IN_REPO = (
    '%s starts with a path inside the repository (%s): a tool is found on the machine, never in the change, so no '
    'plan is made. Name the tool by its name alone'
)
