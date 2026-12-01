### Added
- `factory map` makes areas of sbt builds (a `build.sbt`, its sub-projects, and sbt's own `project` folder), each sub-project
  with its tests inside it, and finds Scala tests by place (`src/test/scala`, `src/it/scala`), by name (`*Spec`, `*Specs`,
  `*Suite`, `*Test`, `*Tests`, `*IT`) and by import (scalatest, specs2, munit, utest, ScalaCheck, JUnit).
- Notebooks (`.ipynb`) count their code cells as code in the kernel's language and their markdown cells as documents;
  worksheets (`.sc`), sbt files, `.sql` and `.hql` files are each classed as what they are.
### Changed
- The reader version is now 3, so maps and kept records made before are built again.
