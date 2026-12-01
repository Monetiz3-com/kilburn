The sbt profile moves "No tests to run" and "Total number of tests run: 0" from the lines that mean a run did not happen to
the new `acceptance_empty_patterns`: in a root build with several modules, a module that holds no matching test beside a
named failure in another no longer turns a failing run into "did not run". The shell profile is also recorded under
bash (a Mac's `sh`), and REAL-RUN names exactly which lines of each profile rest on documentation only.
