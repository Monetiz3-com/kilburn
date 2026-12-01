# W22 infrastructure: the drift check and the spend limit

A plan's cost is read from the project's cost command and shown on the page; a plan whose cost plus the cost of the plans
already applied is over the spend limit is refused outright, with the numbers in words, and cannot be approved or applied
(equal to the limit is allowed). A cost that is missing, or that the command prints in a form nobody can read, is said to
be unknown and needs the owner; it is never counted as zero. When no limit is set the page says so. Every few hours the
machine also checks the account against main's version with the drift command; a difference that no change of the factory
made opens one urgent card for the whole run of drift (a fixed drift ends the run, a later one opens a new card), offering
to put it in the code or to undo it with a plan the owner approves. Nothing is applied by the check. Also: after "the
account changed since the plan" the words now say that nothing was applied and that the change must be made again to be
planned again, which is what happens.
