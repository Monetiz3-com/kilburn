A project can now have one gate for each of its build tools: the new `gates` setting names, for each, the folders it
guards, its command, its set-up command and its own time limit. A change runs the gates whose folders hold a file it
changes and the gates of the files that import them (the code map's reach, every importer, not the first twenty); where
the map cannot tell, a changed file is in no gate's folders, or the map is off, every gate runs. Main's own full run
runs every gate. A project with one test command is untouched: its settings give one gate over everything and fail in
the words they always had. Set-up finds the gates in the build files (sbt, Maven, Gradle, npm, pytest, each guarding
its own folder) and asks the owner nothing; a project with one JVM build tool gets its test command found too. The new
settings are read from main like `test_cmd`.
