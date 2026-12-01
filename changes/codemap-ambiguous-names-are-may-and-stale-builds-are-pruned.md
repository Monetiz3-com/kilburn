# Ambiguous names are kept as "may"; stale build folders are removed

- A name declared in two files (Scala, Java, Kotlin) used to be dropped as unresolved. Now the build files decide when
  they can (the module the importer depends on wins); otherwise the importer counts as an importer of each candidate,
  marked "may". `map reach` says how many importers are "may" and why.
- A build killed part way left a `.tmp-*` folder for ever. The next build removes folders no live build holds
  (a live build holds a lock beside its folder that the system drops when it ends, however it ends).
- The slice overflow line names the tests' own folder.
- A new file in the readers folder reads which build module depends on which.
