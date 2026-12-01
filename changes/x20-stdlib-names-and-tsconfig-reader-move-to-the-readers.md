The standard library's names, and the reading of a tsconfig, now live in the readers package (a leaf), so the map's
resolver no longer imports the merge job and `import codemap` has no cycle. No behaviour changed: the merge job asks the
same list, and the map reads a tsconfig as before.
