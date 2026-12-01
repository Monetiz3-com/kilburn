Reading by rules got more exact. A string such as a glob no longer opens a block comment, so the imports after it are kept
(and a comment with no end costs one pass, not one per opener). Files under ten lines are never copies of each other, and
a copy beside other neighbours keeps its own relative imports. A comment says a file is generated only when the words
stand near its start. A tsconfig with comments, trailing commas, a byte-order mark or a relative `extends` is read; one
that cannot be read makes names unresolved instead of calling them libraries; the first target that exists wins and the
longest pattern.
