### Fixed
- Whether a language is read or only counted has one answer, taken from the readers themselves (`readers.is_read`), used by the
  map's automatic switch, the spec grade and the doctor: Scala, sbt, worksheets and notebooks now count as read, and a query
  file or a Dockerfile as only counted. The spec grade's test of a counted language uses Lua.
