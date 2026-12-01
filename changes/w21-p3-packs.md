A team can now add its own knowledge to the kit without changing the kit: a pack is a folder on main under
`.factory/packs/` holding skills, conventions, services, test-runner profiles and a glossary. `factory pack list` names
the packs, `factory pack check` reads them and says what is wrong, `factory pack add NAME` copies one of the packs the
kit ships (for sbt, for Maven or Gradle, for a React interface) and `factory pack open` opens the change for a pack of
your own. A pack changes only through a change of its own that you approve on the page, which says in words what it adds
and shows every command it would have the kit run, each in full; a builder's pull request can never touch it, and
everything in it is read from main only, limited in size and scanned for secrets. `docs/PACKS.md` explains how to write
one.
