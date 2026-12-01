An sbt sub-project id, a launcher path and a gate's module that a project's files give are held to the narrow shape each
really has, at the one place where it enters a command: an sbt id is letters, digits, dash, underscore and dot, a launcher
a plain path inside the repository, a module never starts with a dash or goes up a folder. Set-up never proposes what does
not fit and says so in plain words; the rule check refuses a hand-written gate that carries such text; and the command is
never built from it. Set-up now also says when an sbt build shows no sub-project in the files it reads, the proof of a gate
that runs past its time limit says it was not finished and names the command it ran, and the Maven profile says that its
verdict reads surefire's reports only.
