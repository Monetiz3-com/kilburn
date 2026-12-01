"""What a JVM build file names, read by rules with the standard library only: the libraries (`group:artifact`) and the
plugins (`plugin:<id>`) of `build.sbt` and the sbt files under `project/`, `pom.xml`, `build.gradle(.kts)`,
`settings.gradle(.kts)` and a Gradle version catalog. A reader's fact about one file; whether a name is a NEW package
is the gate's (`limits`)."""

import re
from xml.etree import ElementTree

# An outside package is a library (`group:artifact`) or a plugin (`plugin:id`): a plugin is code that
# runs at build time, so it counts. Each form below is read across lines; a name that cannot be read is not guessed.
SBT_DEP = re.compile(
    r'(?:"([^"\n]+)"|([A-Za-z_][\w.]*))\s*%{1,3}\s*"([^"\n]+)"\s*%'
)  # group (a string or a val) % "artifact" %
GRADLE_KEYS = r'(?:\w*[Ii]mplementation|api|compile\w*|runtime\w*|classpath|kapt|annotationProcessor)'
GRADLE_COORD = re.compile(
    GRADLE_KEYS + r"""\b(?:\s*\()?\s*(?:\w+\s*\(\s*)?["']([\w.\-]+):([\w.\-]+)"""
)  # "group:artifact:v"
GRADLE_MAP = re.compile(r"""group\s*[:=]\s*["']([^"']+)["']\s*,\s*name\s*[:=]\s*["']([^"']+)["']""")
GRADLE_PLUGIN = re.compile(
    r"""\bid(?:\s*\()?\s*["']([\w.\-]+)["'](?:\s*\))?\s+version|\bkotlin\s*\(\s*["'](\w+)["']\s*\)\s+version"""
)
GRADLE_CATALOG = re.compile(  # settings.gradle: library("alias", "g:a:v"), library("alias", "g", "a"), from("g:a:v")
    r"""\blibrary\s*\(\s*["'][^"']+["']\s*,\s*["']([\w.\-]+):([\w.\-]+)"""
    r"""|\blibrary\s*\(\s*["'][^"']+["']\s*,\s*["']([\w.\-]+)["']\s*,\s*["']([\w.\-]+)["']"""
    r"""|\bfrom\s*\(\s*["']([\w.\-]+):([\w.\-]+)"""
)
CATALOG = re.compile(  # in [libraries]: module = "g:a", "g:a:v", or group = "g", name = "a"
    r"""(?:module\s*=\s*|=\s*)["']([\w.\-]+:[\w.\-]+)(?::[^"']*)?["']|group\s*=\s*["']([^"']+)["']\s*,\s*name\s*=\s*["']([^"']+)["']"""
)
CATALOG_PLUGIN = re.compile(
    r"""\bid\s*=\s*["']([\w.\-]+)|=\s*["']([\w.\-]+):"""
)  # in [plugins]: id = "x", or "x:version"


def jvm_names(path, text):
    """The `group:artifact` and `plugin:id` names a JVM build file names, read with the standard library only. A
    dependency named only through a variable shows where the variable is set (a catalog, `project/*.scala`, an sbt
    `val`); a pom that is not XML is refused."""
    text = text or ''
    if path.endswith('pom.xml'):
        try:
            root = ElementTree.fromstring(text or '<project/>')
        except ElementTree.ParseError:
            raise ValueError('%s is not valid XML' % path) from None
        tag = lambda e: e.tag.rsplit('}', 1)[-1]  # noqa: E731  (the namespace of a pom does not matter)
        for dep in (e for e in root.iter() if tag(e) in ('dependency', 'plugin', 'parent', 'extension')):
            part = {tag(c): (c.text or '').strip() for c in dep}
            if tag(dep) != 'plugin' or part.get('artifactId'):  # a plugin without a group is Maven's own
                yield '%s:%s' % (part.get('groupId') or 'org.apache.maven.plugins', part.get('artifactId'))
    elif path.endswith(('.sbt', '.scala')):
        yield from ('%s:%s' % (g or v, a) for g, v, a in SBT_DEP.findall(text))
    elif path.endswith('libs.versions.toml'):
        section = ''
        for line in text.splitlines():
            head = re.match(r'\s*\[([^\]]+)\]', line)
            if head:
                section = head.group(1).strip()
            elif section == 'libraries':
                for m in CATALOG.finditer(line):
                    yield m.group(1) or '%s:%s' % (m.group(2), m.group(3))
            elif section == 'plugins':
                for m in CATALOG_PLUGIN.finditer(line):
                    yield 'plugin:' + (m.group(1) or m.group(2))
    else:  # build.gradle(.kts), settings.gradle(.kts)
        yield from ('%s:%s' % m for m in GRADLE_COORD.findall(text) + GRADLE_MAP.findall(text))
        yield from ('plugin:' + (i or 'org.jetbrains.kotlin.' + k) for i, k in GRADLE_PLUGIN.findall(text))
        for m in GRADLE_CATALOG.findall(text):
            yield ':'.join(x for x in m if x)
