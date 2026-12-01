"""Symbolic links read from what git keeps of them (the text of a link is the path it points to): which project path
each link, and each path under a linked folder, stands for. Nothing on disk is followed; a link that leaves the
project, loops, or takes more than HOPS steps stands for nothing; an import landing on it is counted unresolved."""

import bisect
import os

from .langs import join

HOPS = 8  # links followed in a row, through files and folders alike


def stand_for(texts, paths):
    """{virtual path: real path} for `texts` ({link path: its text}) and `paths` (the project's real, non-link paths).
    A linked file stands for its target; a linked folder gives every path under its target a second name."""
    to = {link: join(os.path.dirname(link), text.strip()) for link, text in texts.items()}

    def real(path):
        for _ in range(HOPS):
            hit = path if path in to else next((k for k in to if path.startswith(k + '/')), None)
            if hit is None:
                return path
            path = to[hit] + path[len(hit) :]
        return None

    ordered, out = sorted(paths), {}
    for link, target in to.items():
        r = real(target)
        if r is None:
            continue
        if r in paths:
            out[link] = r
        lo = bisect.bisect_left(ordered, r + '/')
        for p in ordered[lo:]:
            if not p.startswith(r + '/'):
                break
            out[link + p[len(r) :]] = p
    return out
