### Fixed
- A Scala import is no longer linked to a package object just because a package of that name is in the path: relative imports go to
  the enclosing package that has the name, a library stays external, and a package object is linked for the names it declares and by
  the wildcard of its package. An `import` after other code on the same line is read.
