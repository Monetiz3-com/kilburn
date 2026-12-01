Set-up and adopt now read which test tool the project's files show (vitest or jest in package.json, pytest or
unittest, Maven, Gradle, sbt) and write the matching gate profile, for each gate of a project of several build tools
and for the project as a whole; an owner's own profile is never overwritten, a new TypeScript project gets the profile
of its starter, and adopt proposes the profile in the settings change. Where the files show no tool or two, nothing is
guessed: both say so in plain words and ask nothing technical. Doctor names a gate whose profile is not the one its
files show.
