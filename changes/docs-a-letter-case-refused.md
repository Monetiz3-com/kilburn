### Changed
- `THREAT_MODEL.md` and `docs/REAL-RUN.md` (item 35): after builder 15's fix, a change whose merged tree would hold two names that differ only by letter case or accent form is refused by the merge job before any command runs; a pair main already holds is named by doctor; rules of paths stay matched letter for letter on purpose. Held by `tests/test_letter_case_clash_refused.py`.
