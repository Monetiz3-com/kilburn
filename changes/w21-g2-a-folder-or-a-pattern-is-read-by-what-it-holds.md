The rule that a task's code is judged by a test in its own language now reads a folder or a pattern in the task's paths by
the files it holds on main, as well as a path that names a source folder; a folder with two languages needs a test in
each. Where a project with a JVM gate has paths that name no file and hold none, the kit says it cannot tell what language
the code is and asks for the files the build will write, instead of letting the spec through in silence.
