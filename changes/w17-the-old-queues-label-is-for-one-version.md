The old queue's label belongs to one exact approved version. The machine posts "handed to the old queue" on the head it
labelled; on a new head, or when an approval is lost, it takes the label off in the same pass and says so, so the old
queue can no longer merge a head nobody graded. The page's observation lines and the found-secret check read the
machine's own observation only (one shared reader), so a builder's or reviewer's `factory/observe` status rewrites
nothing. Status readers for one account share `common.made_by`.
