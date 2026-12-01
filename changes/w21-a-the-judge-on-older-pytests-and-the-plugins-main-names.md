# The isolated judge on older pytests, and the plug-ins main names

The pytest judge was shown on pytest 7.0.1, 8.2.0 and 9.1.1 (the profile says so). On pytest 8 a plug-in named in
`addopts` is imported before the settings' `pythonpath` applies, so the tests' plants now put their plug-in at the
tree's root, where it works on every version, and the in-tree `accept` is the one that refuses an honest build with a
plant that crashes it. `judge_plugins` (from main) lists installed plug-ins the judge loads by name, because it does
not load plug-ins found by themselves: an async acceptance test lands when main names `anyio.pytest_plugin`, and a plug-in
only a change names is never loaded. A failure that opens with a traceback is said by the line that names the
exception, not by `Traceback (most recent call last):`.
