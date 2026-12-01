Every case of the sbt profile is now recorded from the real tool (sbt 1.10.7): ScalaTest and specs2, the build of two
modules passing and failing, and the five canary runs, beside the four basic cases recorded earlier. The profile's
patterns read all thirteen as they say. A first recording wrote a failed package download as the specs2 pass; it was
thrown away and recorded again, and the recorder is being changed to refuse such a run. docs/REAL-RUN.md item 40 and
docs/HOW-IT-WORKS.md no longer say that some of these files were written from the documentation.
