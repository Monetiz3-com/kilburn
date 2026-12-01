### Added
- The code reader reads the other languages by a small table of rules (JavaScript and TypeScript, Go, Java, Kotlin,
  Rust, C and C++, Ruby, PHP, C#, Swift): public names and imports, with the imports resolved by the project's own
  files (relative paths, `tsconfig` aliases, workspace package names, a Go module path, a Java or C# package or
  namespace, a Rust crate, an include, a `require`). A language with no rules is only counted, and says so. The map
  shows, per language, what share of the project's own imports it could follow (libraries are not in that base), and
  `map reach` says it cannot tell below half. When Universal Ctags is on the machine it is also used for names, in a
  folder of copies, without its configuration, under a time ceiling, with its version named in the map; nothing needs it.
