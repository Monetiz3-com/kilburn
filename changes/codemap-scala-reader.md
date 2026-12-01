### Added
- `factory map` reads Scala (2 and 3, with braces or without), worksheets (`.sc`) and sbt files (`.sbt`) by rules: packages,
  classes, traits, objects, case classes, enums, type aliases and the definitions in them, and imports with selectors,
  wildcards, renames, `given`, relative imports and imports inside blocks. Imports are followed by package and declared
  name across the Scala and Java files of one build; a name two files declare is taken from the importer's own build module
  only when that is the only one there, otherwise it counts as unresolved. Macros, implicits by type, inherited members
  and names in strings or comments are not read, and the map says so.
