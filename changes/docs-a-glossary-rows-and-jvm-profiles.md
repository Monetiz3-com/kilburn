### Changed
- The glossary rows builder 14 added (profile, functional spec, trace, pack, server recipe) say where each is kept and
  who acts on it.

### Added
- `docs/REAL-RUN.md` item 48: a JVM project's own way of running its tests (the Maven profile runs surefire's tests,
  not Scala suites; the sbt profile assumes a root build file and a bare `sbt`), from the simulation on a large public
  Scala project. The README's summary names the new count.
