### Fixed
- The Scala and Java import readers no longer count a library as the project's own: a name is the project's only when it starts with a
  package the project declares names in (not `scala`, `java`, `javax`, `jdk` or `sun`), and an import of a local value (`import
  testImplicits._`) is external. A test builds a project with a package object in most packages and holds the importers `map reach`
  reports for a central file to those a plain search of the imports finds, in both directions.
