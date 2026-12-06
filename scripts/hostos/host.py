"""hostos.host: the one place that asks which computer the kit runs on. A test forces the answer by patching
`is_windows` here. Not every test of the platform is here yet: `chatstart/precheck.py` and `agentguard/codeok.py` (a
Mac's case folding) still ask `sys.platform` themselves, and the later pieces of the native Windows work move them."""

import sys


def is_windows():
    """True on native Windows (not Cygwin or WSL, which are POSIX to the kit)."""
    return sys.platform == 'win32'
