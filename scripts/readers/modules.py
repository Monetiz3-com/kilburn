"""Which build module depends on which, read from the build files by rules (one text in, names out): sbt `dependsOn`,
a Gradle `project(":a:b")` and a Maven `<dependency>` on another module's artifact. `graph` turns the build files of a
project into {module folder: [folders of the modules it depends on]}; a dependency it cannot place is left out."""

import os
import re

SBT_VAL = re.compile(r'^[ \t]*(?:lazy\s+)?val\s+(\w+)\s*=(.*?)(?=^[ \t]*(?:lazy\s+)?val\s|\Z)', re.M | re.S)
SBT_FOLDER = re.compile(r'\bin(?:\s*\()?\s*file\(\s*"([^"]+)"|\bProject\([^()]*?file\(\s*"([^"]+)"')
GRADLE_PROJECT = re.compile(r"""project\(\s*["']?(:[\w:.\-]+)["']?\s*\)""")
MAVEN_ARTIFACT = re.compile(r'<artifactId>\s*([^<\s]+)\s*</artifactId>')
PROPERTY = re.compile(r'<([\w.\-]+)>([^<]*)</\1>')
UNKNOWN = re.compile(r'\$\{[^{}$]*\}')
MAX_UNKNOWN = 16  # unknown parts an id may have and still be placed


def split(text, start, end):
    """(the text outside the `start`..`end` blocks, [the text inside each]) by plain `find`: linear in the size of
    the text, whatever is left unclosed."""
    parts = text.split(start)
    done = [p.partition(end) for p in parts[1:]]
    out = ''.join(t if c else start + p for p, (_, c, t) in zip(parts[1:], done))
    return parts[0] + out, [h for h, c, _ in done if c]


def inherited(mine, pom):
    """The `<properties>` that apply to one pom (`mine` is {pom path: its own}): those of the poms in the folders above
    it (the project's own parents, not what `<parent><relativePath>` says), then its own, the nearer one winning, as
    Maven resolves a `${name}`. A `<profiles>` block is left out when `mine` is made: it holds only when it is on."""
    out, folders = {}, os.path.dirname(pom).split('/')
    for k in range(len(folders) + 1):  # the folders above first, the nearest last
        out.update(mine.get(os.path.join('/'.join(folders[:k]), 'pom.xml'), {}))
    return out


def artifact(name, props):
    """A Maven artifact id with each `${name}` the project's poms set filled in; one they do not set stays as it is."""
    for _ in range(5):
        name = UNKNOWN.sub(lambda m: props.get(m.group(0)[2:-1], m.group(0)), name)
    return name


def fits(pieces, text):
    """Does `text` read as the `pieces` of an id with an unknown part (at least one character) between each? Plain
    `startswith`, `endswith` and `find` from left to right, which is exact for the leftmost fit and takes time that
    grows with the length of the text; an id with more than MAX_UNKNOWN unknown parts fits nothing."""
    first, *middle, last = pieces
    pos, end = len(first), len(text) - len(last)
    if len(pieces) > MAX_UNKNOWN + 1 or not (text.startswith(first) and text.endswith(last)):
        return False
    for piece in middle:
        pos = text.find(piece, pos + 1, end)
        if pos < 0:
            return False
        pos += len(piece)
    return pos < end


def place(name, own):
    """The folder of the module an artifact id means: the one with that id, or, for an id with a `${name}` nothing sets,
    the only module whose id fits it with the unknown part as any text; else none."""
    if name in own or not UNKNOWN.search(name):
        return own.get(name)
    pieces = UNKNOWN.split(name)
    found = {f for a, f in own.items() if fits(pieces, a)}
    return found.pop() if len(found) == 1 else None


def sbt(text):
    """{folder: [folders]} for the `lazy val` sub-projects of one build.sbt that say `dependsOn(...)`."""
    vals, deps = {}, {}
    for name, body in SBT_VAL.findall(text):
        vals[name] = next((a or b for a, b in SBT_FOLDER.findall(body)), name)
        d = re.search(r'dependsOn\(([^()]*(?:\([^()]*\)[^()]*)*)\)', body)
        deps[name] = re.findall(r'(?:^|,)\s*(\w+)', d.group(1)) if d else []
    return {vals[n]: [vals[x] for x in ds if x in vals] for n, ds in deps.items() if ds}


def graph(files):
    """`files` is {path: text} of the build files; the result is {module folder: sorted folders it depends on}."""
    out, own = {}, {}
    poms = {p: split(t, '<!--', '-->')[0] for p, t in files.items() if os.path.basename(p) == 'pom.xml'}  # read once
    mine = {
        p: split(split(t, '<profiles>', '</profiles>')[0], '<properties>', '</properties>')[1] for p, t in poms.items()
    }
    mine = {p: {n: v.strip() for b in bs for n, v in PROPERTY.findall(b)} for p, bs in mine.items()}
    props = {p: inherited(mine, p) for p in poms}
    for path, text in files.items():
        here, name = os.path.split(path)
        if name == 'build.sbt':

            def at(x, here=here):
                return os.path.normpath(os.path.join(here, x)).replace(os.sep, '/')

            for folder, ds in sbt(text).items():
                out.setdefault(at(folder), set()).update(map(at, ds))
        elif name.startswith('build.gradle'):
            out.setdefault(here, set()).update(
                x.strip(':').replace(':', '/') for x in GRADLE_PROJECT.findall(text) if x.strip(':')
            )
        elif name == 'pom.xml':
            head = split(poms[path], '<parent>', '</parent>')[0].partition('<dependencies>')[0]
            own.update({artifact(i, props[path]): here for i in MAVEN_ARTIFACT.findall(head)[:1]})
    for path, text in poms.items():
        for a in MAVEN_ARTIFACT.findall(text.partition('<dependencies>')[2]):
            out.setdefault(os.path.dirname(path), set()).update({place(artifact(a, props[path]), own)} - {None})
    return {k: sorted(v - {k}) for k, v in out.items() if v - {k}}
