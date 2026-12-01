### Added
- The factory reports its own failures. When main is red on its second run, or a release is rolled back, the machine opens
  one urgent card that says in words what failed and names the files involved, and never opens a second for the same failure
  (open or closed). A card is the machine's own when its account wrote it and its text carries `Opened by the machine: <key>`.
- Only that card takes the urgent short path. A card a person or an agent opens and asks to be urgent (a label, or the
  sorter's verdict) is sorted like any other (the sorter's "urgent" becomes a defect), and the merge job gives its manifest no
  short path. The walk's urgent card is now the machine's own, and its removal test names that.
