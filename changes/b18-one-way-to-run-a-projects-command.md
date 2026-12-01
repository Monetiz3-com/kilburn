A project's own command (its tests, its release steps) now runs one way everywhere: through a shell, as set-up and the
merge job already ran it. Adoption used to run the words of the command directly, so a command with `&&`, `||` or a
pipe passed set-up and then failed adoption.
