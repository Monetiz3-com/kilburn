### Measured
- The map was measured on two large public projects, each a shallow copy of one commit fetched into a scratch folder outside the
  kit. One is mostly Python with a TypeScript and React front (11,802 files: 2,894 Python files, 4,344 TypeScript files). The other
  is mostly Java with some Kotlin, built with Gradle (12,004 files: 8,342 Java files, 492 Kotlin files).
- Build time, with no kept records and with them reused: 7.0 and 3.1 seconds for the first, 4.9 and 3.6 seconds for the second. The
  most memory the whole build used at once (the program and its helper processes together): 289 MB and 230 MB.
- How the first project's files were read: Python by the parser (2,893 of 2,894 files) and TypeScript and JavaScript by rules; 1,099
  files of other kinds (mostly documentation pages, pictures and map data) only counted. Left out, with the reason: 934 binary, 198
  minified, 11 too large, 10 links, 6 generated, 5 vendored, 3 submodules; 603 files were copies of other files and counted once.
  The second project's, after the fixes below: Java and Kotlin all by rules; left out 94 binary, 7 generated, 1 minified, 1 vendored;
  270 copies.
- Share of the project's own imports the map followed: Python 100% (20,619 followed, none unresolved); TypeScript 81.3% and
  JavaScript 25.9% as first measured, because three configuration files of the project that name a file that is not in it made every
  library name unresolved (reported to the owner of that reader); Java 99.0% at first and 99.8% after the fixes, Kotlin 93.8% at
  first and 100% after the fixes.
- For three central files of each project (the most imported by the map), the importers the map lists were compared with a plain
  search of the project's imports of that file, in both directions: 606, 462 and 591 files for the Python and TypeScript project,
  301, 388 and 423 for the Java project; in every case the two lists were the same, nothing missed and nothing extra.
- `factory map find` with five business words each took 0.5 to 0.9 seconds on both projects; `map reach` of one file 0.35 seconds
  and the slice an agent gets for a task-sized change 0.14 seconds.
### Fixed
- Found by that measure on the Java project: a package named `build` (or `dist`, `target`, `vendor`) under a `src` folder was left out
  as an output folder, so 372 source files and every import of them were lost; a class nested two deep (`Outer.Node.Protocol`) was
  not followed to its file; a Kotlin top-level function or value (`fun runApplication`) was not followed to its file; a Java
  `non-sealed` type or an annotation type (`@interface`) had no name; and `factory map find` ranked sample and test code above the
  source. All are fixed, each with a test on a generated project of the same shape.
