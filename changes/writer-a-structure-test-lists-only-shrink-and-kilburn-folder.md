### Changed
- `tests/test_doc_structure.py`: the two waiting lists (pages, and records by name) are held against the sets they
  started with, so a name may leave them and never join; every record's opening line is checked, after the header
  line; change notes and fragment rows are kept as given; addresses, quotes across one line break and words such as
  "the user-level" are not taken for refused words.
- The folder the README tells you to clone into is `kilburn`; the example's paths and the tests that read a clone line
  follow, and the test of shown commands accepts both folder names until every page has moved. The Python package and
  the `factory` command keep their names.
