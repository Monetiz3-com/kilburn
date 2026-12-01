The build tools' caches kept between gate runs now hold only what they fetched (Maven's repository, ivy's cache,
sbt's boot folder, Gradle's caches and wrapper, npm's cache, coursier's), never a tool's settings or credential files,
which hold the passwords of private package hosts: a change's tests can no longer read them from their home folder,
and the run's own copy never replaces them. A change to `buildSrc` or to an sbt `project/*.scala` file now runs every
gate, like the other build files. The settings document warns that the value of a `gate_env` name reaches the tests
whole, so a variable that carries a password must not be listed.
