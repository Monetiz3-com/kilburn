### Fixed
- A Scala import under a package the project declares names in (`com.acme.nope.Missing` when the project has `com.acme`) that nothing
  declares is counted as unresolved, not as a library, so the share of imports followed shows it. The test of a language the plan
  check only counts uses Lua.
