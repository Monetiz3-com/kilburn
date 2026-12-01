A change to a Maven folder at the root of the project (`.mvn/`), to anything in a `gradle/` folder, or to a version
catalog (`*.versions.toml`) now runs every gate, like the other build files, even when a gate's folders claim the file.
