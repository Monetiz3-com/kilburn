# A socket is refused on a Mac, and three leaks of the tests

On a Mac, opening a socket the way the kit reads and writes a work folder's files fails with "operation not supported"
instead of the error Linux gives, so a socket in a work folder gave a bare error; it is now the same refusal as a pipe or
a link. Three findings of the leak pass are fixed in the tests: the pass's own scratch folder can be walked by the user
that is not root, a test's stand-in for the owner's home is never inside a temporary folder, and two map tests put back
the main-branch name the command line sets.
