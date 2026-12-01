One function, `common.maker`, names the account that makes a mark (the machine's, or the runner's). Every reader of
marks goes through it (release marks and rollbacks, the gate marks of a merged change, the heartbeat, "main was not
tested", the merge-without-approval comment) and believes nothing when no account is named, so a status or comment
with no creator can never match an empty name.
