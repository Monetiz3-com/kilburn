The in-memory GitHub the tests use now answers as GitHub's documentation says: a list of pull requests has no
`merged_by`, `mergeable`, `additions` or `deletions`, and one pull request read by number has `mergeable` null for a
while after a push; an empty body is null; a check run or workflow run that has not finished has no conclusion; a
branch protection is read back in its nested form; a refused merge carries the text and code GitHub gives. This found
two faults in the kit. A change someone else merged, without the factory's approval, was said to be merged by
"someone" (and the factory's own merges were listed as unapproved) because who merged it was read from the list of
closed pull requests, where GitHub does not give it; it is now read from the pull request itself, and only when the
cheaper checks do not already show it approved. A merge GitHub refused for its own rules (a check, a review) or because
the branch moved was told as "an answer that could not be used"; it now says what happened in plain words.
