# A change is superseded only by a plan made on a tree that held it

### Fixed
- A waiting infrastructure change was dropped as superseded whenever a later one changed the same files, even when the
  later one had been planned without the older one's lines: the older one's second yes disappeared and its lines were
  never applied or mentioned. It is now dropped only when it was already in the tree the later plan was made on; two
  changes planned apart both keep their rows.
