"""hostos.account: the account's numbers. Windows has none: `uid` and `gid` are 0 there, which matches every file (its
folders keep no owner number) and which `sandbox.user_spec` never takes a container's user from."""

import os


def uid():
    return os.getuid() if hasattr(os, 'getuid') else 0


def gid():
    return os.getgid() if hasattr(os, 'getgid') else 0


def owns(st):
    """Is the file of this `stat` result the account's own? Where there is no owner number, every file of the
    account's folders is."""
    return st.st_uid == uid()


def home():
    """The home folder as the password database has it, by its real path; '' when it has no entry (a run as another
    user, a container) or there is no such database (Windows)."""
    try:
        import pwd

        return os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
    except (ImportError, KeyError, OSError):
        return ''
