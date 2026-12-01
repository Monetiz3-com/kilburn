# The owner's set of choices is one definition (S-F13)

The choices on a parked card were written in five places: the record values (`approvals.VALUES`), the machine's reader
(`decisions.CHOICES`), the handler (`runner.CHOICES`), the page's buttons and sentences, and the comment. They are now
`common.CHOICES` (with `common.CHOICE_LABELS` for the buttons and `common.RECORD_VALUES` for the records) and the
others read it. Two disagreements came out of it and are fixed: a `restore` record was refused as an unknown value and
had no button, and the comment listed the choices of a wait or a plan in another order than the page offers them.
Test: `tests/test_attacks_sf13.py`.
