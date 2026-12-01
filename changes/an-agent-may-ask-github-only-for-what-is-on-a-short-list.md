What an agent may ask GitHub to do is now a short list, and the hook refuses everything else: `gh` may read, open a
pull request, comment and review, and `gh api` may only read, open a pull request, comment or review. A GraphQL
mutation, a write to a branch through the contents API, a ref or protection change, a status, a label and every
other `gh` verb are refused, whatever they are called. The upload rule also catches `curl -d`, `-sd` and `-F` when the
data flag comes first.
