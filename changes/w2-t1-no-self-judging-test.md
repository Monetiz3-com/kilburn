### Added
- A new acceptance test in a spec pull request is refused when it imports or reads code under its task's own
  `paths` (`import`, `from ... import`, `importlib`, `runpy`, `exec` or `open` of such a file). The refusal names the
  line. A test that drives the product through a command line or HTTP, or imports the standard library or a helper
  outside the paths, is accepted. Python only for now.
