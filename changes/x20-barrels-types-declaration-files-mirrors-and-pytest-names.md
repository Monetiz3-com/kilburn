More of what a TypeScript project says is now read: an importer of a barrel file (`export { A } from './A'`) is followed
one hop to the files the barrel passes on; interfaces, type aliases, enums and namespaces are recorded as names; an import
of a `.d.ts` file resolves; a doubled slash in an import path is one slash. A test pairs by name with a file only when it
is beside it or its folders are all of the file's folders (one folder in common is no mirror). The project's own pytest
`python_files` setting says which file names are tests.
