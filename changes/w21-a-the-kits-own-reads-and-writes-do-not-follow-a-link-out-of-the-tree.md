# The kit's own reads, writes and unlinks do not follow a link out of the tree

After every command of the change the job looks for a symbolic link that leaves the tree and refuses it in plain words
(one call with the moved commit and the git settings). The kit's own writes into the tree after a command (the stub
and its restore, the canary's file and its removal) go through the no-follow write, the unlink of the acceptance files
checks the folders on the way by their real path, a judging command that names an absolute or climbing path is
refused without echoing that path, and a cache folder a command made a link is not followed into the kept caches.
`THREAT_MODEL.md` says where the judge's tars sit and what a command in practice mode can do to them.
