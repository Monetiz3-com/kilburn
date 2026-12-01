A project's own command is run by one function (`common.shell_argv`) at every entry: the gate, the machine's grade, a
release step, a test server, set-up's proof and adoption. It runs through a shell, so `&&`, `||` and a pipe work, and
a command written as a list works as well as one written as text. Adoption used to run the words directly, so a
command that set-up and the machine accepted failed there; a list written as a release step crashed.

The formatter (`format_cmd`) is run the same way: a formatter written as a list works, with the files appended as
words, or in the place of a word that is `{files}`.
