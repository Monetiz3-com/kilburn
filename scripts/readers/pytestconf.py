"""The file-name patterns a project's own pytest configuration says are tests (`python_files`), read from the text of
pytest.ini, tox.ini, setup.cfg or pyproject.toml. One file in, facts out: which folders they apply to is the map's."""

import fnmatch
import os
import re

CONFIGS = ('pytest.ini', 'tox.ini', 'setup.cfg', 'pyproject.toml')
_KEY = re.compile(r'^[ \t]*python_files\s*[=:]\s*(.*(?:\n[ \t]+\S.*)*)', re.M)  # the value and what continues it


def patterns(text):
    """The `python_files` patterns of one configuration file's text ([] when it sets none): words of a value that is a
    line, several lines or a TOML list of strings."""
    m = _KEY.search(text)
    if not m:
        return []
    value = m.group(1)
    quoted = re.findall(r'"([^"]+)"|\'([^\']+)\'', value)
    return [a or b for a, b in quoted] if quoted else value.split()


def configured(path, confs):
    """True when `path` is under a folder of `confs` ({folder: patterns}) and its name fits a pattern of that folder."""
    return any(
        not folder or path.startswith(folder + '/')
        for folder, pats in confs.items()
        if any(fnmatch.fnmatch(os.path.basename(path), p) for p in pats)
    )
