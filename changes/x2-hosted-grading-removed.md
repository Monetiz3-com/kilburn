# The hosted grading and landing paths and their workflow templates are removed (X2, wave 15)

The owner refuses hosted runs, and a public repository can add its own later. Removed: `merge-job --hosted`,
`merge-job --grade-only` (grading a `pull_request` event from Actions), `mergejob.hosted_grade` and the hosted branch of
`process`, the `hosted_check` setting, the `hosted` entry of the page's "who stands behind the checks", and the grading
and merging workflow templates (`templates/workflows/factory-grade.yml`, `factory-merge.yml`). `lander_kind` no longer
accepts `hosted`. What an owner loses: grading and landing inside GitHub Actions with the merge credential in an
environment secret; the machine pass and the merge-job loop grade in the operator's container. The tests of those paths
are removed with them.
