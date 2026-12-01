The helper that builds a test project now puts the kit's folders on the import path before it imports from them, so
every test file that uses it still imports on its own, not only when another file has done it first.
