A rule reader cannot tell a comment from a stray quote or a regular expression that looks like the start of one, so an
import that a block comment covers is now kept as an import (a commented-out import gives an edge too many, never a
real one lost). This closes the cases where an apostrophe in JSX text, a quote in a regular expression or a very long
template string made the reader lose the imports that followed.
