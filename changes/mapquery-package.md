### Changed
- `map find` and the paged lists live in a package of their own, `scripts/mapquery/`, with a size ceiling of its own: it asks a built
  map and never writes it. The Scala, notebook and sbt readers live in `scripts/readers/`, and the Scala import resolver stays in
  the map.
