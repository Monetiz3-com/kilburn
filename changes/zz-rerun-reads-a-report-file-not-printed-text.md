# The kit can run the tests in a fresh copy and read a report file, never what a test program printed

- A reader for the report a runner writes to a path the kit chose (junit XML, or the kit's own JSON with a mark that the run reached its end). A missing, empty, linked, oversized, malformed or caseless file, a case named twice, a type declaration in the XML, a JSON key twice and a state of its own all read as no report.
- The isolated command for each runner keeps the working folder on the path, leaves out the project's settings and plug-ins, and carries the safe `pythonpath` of main's pytest settings as paths inside the copy. The kit's own unittest runner writes its report once, at the end, so a run that ended early leaves none.
- `factory doctor` tries the command on a stub of a flat layout and of a src layout with `pythonpath` in its settings, and warns when an honest project would not pass.
- Nothing refuses a change yet: the second run is not started by the grade. No behaviour of a card changes.
