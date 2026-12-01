### Changed
- The README's project status and the FAQ say the owner's rule for a clean go-ahead round in one sentence, with the
  date of the owner's decision, the same sentence the publishing guide uses, and the README adds the extra round on
  the fourth landing from the ledger; `tests/test_doc_finish_rule.py` holds the sentence on all three pages and the
  rule in the ledger.
- `tests/test_doc_numbers.py` reads a date wrapped at its day (the day at the end of one line, the month at the start
  of the next) as a date, and still reads a number beside it.
