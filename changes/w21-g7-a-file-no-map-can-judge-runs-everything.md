A change that touches a file no task owns, a build, lock, dependency or settings file, test infrastructure (conftest,
fixtures, the acceptance folder), the kit's own files, or that deletes or renames a file, runs every landed acceptance
command under `accept_scope: affected`, whatever the reader says: a file nothing imports reaches nothing, and that is
not the same as touching nothing. Documentation alone is let through when no task owns it.
