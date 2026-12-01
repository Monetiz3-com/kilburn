Changes to what sbt loads by itself that could drop the judged test from its module are refused in every form sbt takes:
a setting in any `*.sbt` file (not only `build.sbt`), in the old `key in Scope` syntax as well as `Scope / key`, so that in
a build with several modules a no-tests line for the judged module beside another module's "All tests passed." is
only ever a pass of a test that is still there. A whole source folder named as a task's paths (`src/main/scala/**`)
now tells the language of its code, and the classes it holds are code the test may not load; a change that only
adds a dependency still lands.
