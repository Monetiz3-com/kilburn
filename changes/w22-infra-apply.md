# W22 infrastructure: the apply of an approved plan

The plan the machine makes is kept on the machine under its hash. When a change that touched the infrastructure files
lands, the release applies it before staging's own steps (and production's apply is part of the owner's promote), and
only when an owner's record for that exact plan exists: a comment is never the approval, a plan that changed after the
press is not applied, and a change that removes data or opens access needs a second, separate yes that the page offers
only after the first. The apply runs with only the apply environment's secrets, writes what it is about to do before it
does it, and a cut-off apply is read on the next pass. A failed apply is a failed staging: landings wait and the
machine opens its one repair card for the run of failures. "The account changed since the plan" is said in those words,
and the kept plan is dropped.
