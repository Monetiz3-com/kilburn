# A Maven dependency written with a ${property} is read as Maven reads it

- A Maven dependency such as `spark-core_${scala.binary.version}` is first filled in from the `<properties>` of its pom
  and of the poms above it in the project (the nearer one wins). That works for every such property, with no list of
  suffixes.
- A property nothing in the project sets fits only the one module whose artifact id it could mean, written as any text;
  if it fits several modules or none, the link is left "may" (or unread), never guessed.
- On a large public project, the importers of its two central classes marked "may" went from 572 to 421 and from 288
  to 221. The rest are modules that reach, directly or through others, two files of the same full name (the real class
  and a small stand-in declared by a shim module); nothing in the build files says which one wins, so they stay "may".
- The reader version moves on (every kept map is built again).
- Two tests hold that a property that is not about Scala (a flavour set in a parent pom) is read the same way, and that
  two modules whose ids differ only by a number stay two modules.
- A property set only inside a `<profiles>` block is not read: it holds only when the profile is on.
- A pom is read in time that grows with its size even when its tags are never closed (a long run of `<profiles>` took
  seconds to read before), and a comment that holds a tag or a property is not read.
- Each pom is read once for a build, and no XML reader is used, so a file that declares entities cannot be made to
  expand: an `&name;` stays plain text.
- Matching an id that has unknown parts to module ids no longer uses a pattern (one with many unknown parts could take
  minutes); it checks the pieces in order with plain searches, and an id with more than sixteen unknown parts is left
  unplaced.
- Every other pattern that reads a build file (sbt, Gradle, Maven, npm and pnpm workspaces) was checked with hostile
  files; the ones that took time growing with the square of the file (a name after a long run of blank lines, `in` and
  a long run of spaces, open parentheses, a workspaces list opened again and again, `${` repeated) now read in linear
  time.
- npm and yarn workspaces are read from the top level of package.json as data (a list, or `{"packages": [...]}`), so a
  `workspaces` key anywhere else is not taken for it, and a file that does not parse gives none.
- The same check was made of every other file in the readers folder and of the import forms in the build profiles, with
  hostile files of every shape that could make a pattern go back over its text. Fixed to read in time that grows with
  the size of the file: a quote that never closes in the comment pass of C-like languages (a long line of them took
  minutes), a keyword and a long run of blanks in JavaScript, Ruby, PHP and Scala imports, a comment or quote that
  never ends in the Java and Scala test reader, a selector list opened and never closed (the import forms of the sbt,
  Gradle and Maven profiles), blank lines before a key in pytest and workflow files. A quote that never closes now keeps
  the rest of its line as it is; a comment that never ends runs to the end of the file.
- A template (backtick string) that never closes in the comment pass runs to the end of the file like a comment that
  never ends, so each later backtick no longer reads twenty thousand characters again.
