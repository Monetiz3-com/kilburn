`factory health` on the command line now has a test through the command itself. The merged pull requests it counts as
"not pruned" are the factory's own only (an old process's branch merged long ago is not ours to prune), and a branch
anyone has an open pull request on is never reported as left over, whoever opened that pull request.
