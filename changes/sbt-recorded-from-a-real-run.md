### Changed
- `profiles/fixtures/sbt/`: the four cases the recorder makes (a test that passes, one that fails, one that does
  not compile, a name that matches no test) are now recorded from a real run of sbt 1.10.7 with ScalaTest, in place
  of the files written from the tools' documentation. The profile's patterns read all four as before. The other
  seven files of that folder still say on their first line that they are written from documentation.
