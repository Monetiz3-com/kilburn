Every module of every counted folder of the code now imports alone in a fresh process, in the fast set, so a circular
import that the command line's own import order hides fails by name. The first one it found was the pack check reaching
into the merge job for the line that says a test did not run; that line now lives in `common`. The JVM import rule also
reads names as a compiler does: comments, `\uXXXX` escapes, backticks, `_root_.`, blanks round a dot, chained `package`
clauses and a package that is the code's own or its parent (a name there needs no import) are all refused.
