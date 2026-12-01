A path a task lists under `creates` passes wherever it is: a task may make a folder. The plan check's note now names the
deepest folder that really exists and each new folder the path makes ("it will be created inside src/billing; makes new
folder pdf/render"), and a new folder whose name looks like one beside it (`src/biling` beside `src/billing`) is refused
with both names, unless the folder itself is listed under `creates`. Before, a mistyped folder passed and the note named
the folder the writer meant, hiding the mistake.
