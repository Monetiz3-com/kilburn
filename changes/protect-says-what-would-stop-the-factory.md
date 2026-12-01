`factory protect` now says which kept settings of an owner's protection would stop the factory landing work (a locked
branch, required conversation resolution, required linear history, a required number of approvals above what the
factory's accounts supply), in the look and in `doctor`, and `--apply` refuses until the owner changes them or adds
`--keep-blocking`. A repository ruleset no longer refuses everything: only what the rules and classic protection
together lack is listed and refused, and a complete pair reads ok. Accounts that may push besides the landing account
are named as staying. The reader of workflows that start on a push reads `branches:` only inside the push event. The
owners-file branch with other content now stops the command the way a failed proposal does and names unrelated files;
the in-memory GitHub refuses a branch that exists. The checks-only write and the empty dismissal lists are marked in the
real-run list as to be confirmed.
