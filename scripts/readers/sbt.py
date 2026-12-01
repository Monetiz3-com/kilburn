"""An sbt build file (`build.sbt`, `project/Build.scala`) read for the folders of its sub-projects: one file in, folders
out. What sbt does with them (an area for each) is the map's."""

import re

IN = re.compile(r'\bin(?:\s*\()?\s*file\(\s*"([^"]+)"|\bProject\([^()]*?file\(\s*"([^"]+)"')


def modules(text):
    """The folders an sbt build file makes sub-projects of: `project in file("x")`, `Project("n", file("x"))`, and a
    `lazy val x = project`, which sbt puts in the folder `x`."""
    return [f for _, f in projects(text)]


NAMED = re.compile(
    r'^[ \t]*(?:lazy\s+)?val\s+(\w+)\s*=\s*(?:\(\s*)?'
    r'(?:project\b(?:\s*(?:\.\s*)?in(?:\s*\()?\s*file\(\s*"([^"]+)"\s*\))?'
    r'|Project\(\s*"[^"]*"\s*,\s*file\(\s*"([^"]+)"\s*\))',
    re.M,
)
LITERAL = re.compile(r'\bProject\(\s*"([^"]+)"\s*,\s*file\(\s*"([^"]+)"')


def projects(text):
    """[(id, folder)] of the sub-projects an sbt build file declares: `lazy val api = (project in file("modules/api"))`
    is ('api', 'modules/api'), `lazy val core = project` ('core', 'core'). The id is what sbt names the project
    (`api/test`): the `lazy val` name, else the quoted id of a bare `Project("web", file("ui"))`, else the folder's name
    for a `project in file("x")` that no val names. The folder is where its sources are; the build's own folder is no
    sub-project."""
    found = [(i, a or b or i) for i, a, b in NAMED.findall(text)]
    known = {f for _, f in found}
    found += [(i, f) for i, f in LITERAL.findall(text) if f not in known]
    known |= {f for _, f in found}
    found += [(a.rstrip('/').rsplit('/', 1)[-1], a) for a, b in IN.findall(text) if a and a not in known]
    return [(i, f.removeprefix('./').rstrip('/')) for i, f in found if f not in ('.', './', '')]
