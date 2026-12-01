The secret scan at the size of a very large project: `scan --history` reads each commit's patch as a stream and holds a
few megabytes of it at a time, never the whole commit; the whole-tree scan prints a progress line inside a large file
too, reads text that starts with a UTF-16 mark, says how many binary files it did not read and which, and lists what it
found as kinds first, then the files with secrets, at most two hundred files, with the number left out.
