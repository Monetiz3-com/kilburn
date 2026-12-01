`factory protect --apply` now refuses before it writes or opens anything when GitHub cannot say who has write access to
the repository, when none of the owners is vouched for, or when no owner is named, with one plain sentence and the next
step; before, it could open an owners file that names nobody, which the owner could not then merge. The pull request
that `protect` opens for the owners file is now named by the merge loop as the owners file to merge ("not run: it is the
owners file that `protect` proposed: merge it yourself") instead of "not created by the factory", and the doctor says
to merge that pull request, not to run `protect` again. The owner's typed "no, nothing goes live here" in a first
set-up is the one typed in that run and held in memory; no other command believes it before the settings are on main,
and the sentence that says it is not yet believed now says an answer typed at set-up takes effect then.
