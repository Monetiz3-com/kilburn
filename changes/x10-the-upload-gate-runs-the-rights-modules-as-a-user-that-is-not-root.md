### Changed
- `tests/push.py`, when it is started as root, now makes one more run after the fast set and the run on the oldest
  Python: the test modules that touch file rights or compare paths (found by the words `chmod`, `0o4`, `read-only`,
  `os.link` and `Permission` in their source, and the ones that once failed behind a link) run as a user that is not root, in a
  copy of the checkout that user owns, with every temporary folder reached through a link, as on a Mac. It exists because
  root ignores the read-only bit and a Mac keeps `/var` behind a link, so a fault that only other accounts or a Mac show
  (an approval that could not land from the second pass) had passed every upload. It adds about four minutes on four
  cores, and its first line says it runs on the Python that is running, because that user cannot reach the older Python in
  root's folder. A failure there stops the upload like any other. When it alone fails, the fault is real, not the gate's:
  run `python3 tests/fast.py --non-root --linked-tmp --only MODULE` to see it, then make the code or the test hold
  without root (a test that really needs root says so and is skipped with that reason, never passes silently).
