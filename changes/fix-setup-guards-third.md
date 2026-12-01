### Changed
- A stale lock is taken over one starter at a time (a gate file), and only if it is still the lock that was judged
  stale: five starters on a stale lock get exactly one in. Where the system gives no start time, the sentence says a
  lock is held until it is a day old.
- The clean-up takes back only files set-up and install write, by their own tables: a forged row for any other file,
  or under `.git/` beyond set-up's two, is left alone and named. A kill after the formatter's write no longer leaves
  the run's text in an owner's file: the hash of the unformatted text is kept too. A pull request whose head
  repository is unknown is not this repository's.
- Answering no to sending, typed at the terminal, takes back what set-up wrote and says so (a run driven by answers keeps its files, as before). Settings deleted by hand while main holds them are
  refused at the start, with the command that restores them. The proof's scratch copies are made in a folder the
  marker lists and are removed after a failed or killed run. A failed proof takes back the digest and the exclude line
  set-up wrote outside its journal, so "Nothing was kept" is true.
