"""The report of a test run, read from a file the kit chose: junit XML (what pytest, Gradle and Maven write) or the
kit's own JSON (what its unittest runner writes at the end of a run). The answer is `{case id: 'passed' | 'failed' |
'error' | 'skipped'}`, or an empty answer when the file is not a report the kit can trust: missing, empty, too big,
not well formed, with no case, with a case named twice, or (JSON) without the mark that the run reached its end. A
missing file is how a run that ended early shows. Nothing here reads the text a test program printed."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

LIMIT = 20_000_000  # bytes: a report bigger than this is not one the kit reads
STATES = ('passed', 'failed', 'error', 'skipped')
TAGS = (('error', 'error'), ('failure', 'failed'), ('skipped', 'skipped'))  # in the order that outranks


def read(path, kind):
    """`{case id: state}` for the report at `path` of kind 'junit' or 'json'; {} when it is not trustworthy."""
    try:
        p = Path(path)
        if p.is_symlink() or not p.is_file() or not 0 < p.stat().st_size <= LIMIT:
            return {}
        raw = p.read_bytes()
    except OSError:
        return {}
    return {'junit': junit, 'json': kits}.get(kind, lambda _: {})(raw)


def junit(raw):
    """The cases of a junit file. A document type declaration is refused before the parser sees it (a file a test
    program wrote can name entities that grow); a case that names no class and no name is refused."""
    if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:
        return {}
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return {}
    out = {}
    for case in root.iter('testcase'):
        name = '%s::%s' % (case.get('classname', ''), case.get('name', ''))
        if name == '::' or name in out:
            return {}
        tags = {child.tag for child in case}
        out[name] = (
            'error'
            if 'error' in tags
            else 'failed'
            if 'failure' in tags
            else 'skipped'
            if 'skipped' in tags
            else 'passed'
        )
    return out


def whole(pairs):
    """A JSON object that names a key twice is not read: the second would hide the first."""
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError('a key twice')
    return dict(pairs)


def kits(raw):
    """The cases of the kit's own JSON: `{"ended": true, "cases": {id: state}}`. Without `ended` the runner did not
    reach its end; a state outside the four is refused."""
    try:
        got = json.loads(raw, object_pairs_hook=whole)
    except ValueError:
        return {}
    if not isinstance(got, dict) or got.get('ended') is not True or not isinstance(got.get('cases'), dict):
        return {}
    cases = got['cases']
    if not cases or any(not isinstance(k, str) or v not in STATES for k, v in cases.items()):
        return {}
    return dict(cases)


def failed(cases):
    """The ids of the cases that did not pass (a skipped case is not a pass either, for a test the spec added)."""
    return sorted(k for k, v in cases.items() if v != 'passed')
