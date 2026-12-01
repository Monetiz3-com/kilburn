### Measured
- What the Scala and Java readers did on a large public Scala and Java project (a shallow copy of one commit; 27,754 files, of
  which 6,647 are Scala files): the map was built in 14.7 seconds with no cache and in 9 seconds with the kept records of the
  files reused.
- For one central Scala file of that project, `map reach` listed 1,007 importing files. A plain search of the project's explicit
  imports of that file (also inside selectors on one line) found 960 files; all 960 were in the map's list. The other 47 were
  checked one by one: 39 import the file through a selector over several lines, through a wildcard of its package together with a
  use of it, or from the same package; 8 import other classes the same file declares. So no importer found by the search was
  missed, and none of the 47 was a wrong file.
- The share of the project's own imports the map could follow rose with the last round of fixes from 92.5% to 94.6% for Scala and
  from 77.7% to 88.9% for Java (what remains unresolved is mostly a name two files of different modules both declare, which the map
  says it cannot choose between, and library names that share a package with the project's own).
- A generated Scala project of 8,000 files and 608,000 lines was built in 8.4 seconds with no cache, and every import of it was
  followed.
- `factory map find` took 0.6 to 0.8 seconds on a generated project of 20,000 files and 2.0 million lines.
