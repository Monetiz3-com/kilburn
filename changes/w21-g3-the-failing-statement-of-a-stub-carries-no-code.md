The failing statement of a stub holds nothing that runs before it fails: its argument is empty or one string literal
(`throw new RuntimeException("stub")`, `TODO("stub")`, `???`), so an expression, a lambda or a file read in the argument is
refused. A Kotlin or Scala signature with an expression body is read as a signature only (its parameters hold no call).
