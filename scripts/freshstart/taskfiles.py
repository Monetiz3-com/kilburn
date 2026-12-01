"""freshstart.taskfiles: the task files of a project beside its package files, read for the look at its scripts: the
task graph of `turbo.json` (`tasks` or `pipeline`), `nx.json` (`targetDefaults`) and each `project.json` (its
targets and what they depend on), the tasks of `mise.toml` and of `deno.json`. A graph entry is
`after:<folder>\\t<task>\\t<spec>`: running the task in that package (`*` for every package) also runs `spec`
(`^task` in the packages it depends on, `task` in the same package, `package#task` in another). A file that cannot be
read is said so (`graph:unread`), never skipped."""

import json
import os
import posixpath
import re

HEAD = re.compile(r'^\[tasks\.(?:"([^"]+)"|\'([^\']+)\'|([\w:.-]+))\]\s*$', re.M)
INLINE = re.compile(r'^([\w:.-]+|"[^"]+")\s*=\s*(?:"((?:[^"\\]|\\.)*)"|\'([^\']*)\')\s*$', re.M)
MAX_ENTRIES = 5000


def loose_json(text):
    """The object of a JSON file that may hold comments and trailing commas (turbo's and deno's do), or None."""
    cleaned = re.sub(r'("(?:[^"\\]|\\.)*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or '', text, flags=re.S)
    cleaned = re.sub(r',(\s*[}\]])', r'\1', cleaned)
    try:
        data = json.loads(cleaned)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _shape(value, kind):
    """The value when it is of the kind (or None); a ValueError otherwise (the file is then not read in full)."""
    if value is not None and not isinstance(value, kind):
        raise ValueError('a task file of an unexpected shape')
    return value


def _need(item):
    """One `dependsOn` entry as `^task`, `task` or `package#task` (turbo's own forms; nx's string and object forms)."""
    if isinstance(item, str):
        if ':' in item and not item.startswith('^'):
            proj, _, task = item.partition(':')
            return ['%s#%s' % (proj, task.partition(':')[0])]
        return [item]
    if isinstance(item, dict) and isinstance(item.get('target'), str):
        task, projects = item['target'], item.get('projects')
        if item.get('dependencies') or projects == 'dependencies':
            return ['^' + task]
        if isinstance(projects, list):
            return ['%s#%s' % (p, task) for p in projects if isinstance(p, str)]
        if isinstance(projects, str) and projects not in ('self',):
            return ['%s#%s' % (projects, task)]
        return [task]
    raise ValueError('a dependsOn entry of an unexpected shape')


def _after(tool, where, table):
    """The graph lines of a table of tasks ({task: {dependsOn: [...]}})."""
    out = []
    for task, entry in (_shape(table, dict) or {}).items():
        needs = _shape(_shape(entry, dict).get('dependsOn'), list) or []
        specs = [x for item in needs for x in _need(item)]
        out += ['after:%s\t%s\t%s\t%s' % (tool, where, task, spec) for spec in specs]
        if '#' in task:  # turbo: `package#task` is that package's own entry
            pkg, _, name = task.partition('#')
            out += ['after:%s\t#%s\t%s\t%s' % (tool, pkg.lower(), name, spec) for spec in specs]
    return out


def commands(target):
    """What an nx target runs when it runs commands: the `command` of the target itself (the short form) and the
    `command`, `cmd` and `commands` of its options."""
    opts = _shape(_shape(target, dict).get('options'), dict) or {}
    raw = [target.get('command'), opts.get('command'), opts.get('cmd')] + (_shape(opts.get('commands'), list) or [])
    out = [c.get('command') if isinstance(c, dict) else c for c in raw if c is not None]
    return [_shape(c, str) for c in out if c is not None]


def _targets(tool, where, name, targets):
    """(the graph lines, the units `(key, name, text)`) of the targets of an nx project."""
    units = []
    for t, entry in (_shape(targets, dict) or {}).items():
        text = '\n'.join(commands(entry))
        units += [(prefix + t, t, text) for prefix in ('run:', 'runin:%s:' % where)] * bool(text)
    return _after(tool, where, targets) + ['pkg:%s\t%s' % (name.lower(), where)] * bool(units), units


PATHS = ('file:', 'link:', 'portal:')


def _is(spec, prefix):
    return isinstance(spec, str) and spec.startswith(prefix)


def deps(data, where=''):
    """The names a package file depends on (its four lists of them); a dependency written under another name
    (`"alias": "npm:real@1"`, `"alias": "workspace:real@*"`) is read by its real name too, and one written as a path
    (`"alias": "file:../dep"`) as `path:<folder>` (the folder of the package it points at, from the project's root)."""
    out = set()
    for key in ('dependencies', 'devDependencies', 'peerDependencies', 'optionalDependencies'):
        for name, spec in (data[key] if isinstance(data.get(key), dict) else {}).items():
            out.add(name)
            for prefix in ('npm:', 'workspace:'):
                if isinstance(spec, str) and spec.startswith(prefix):
                    out.add(spec[len(prefix) :].rpartition('@')[0])
            for prefix in PATHS:
                target = (
                    posixpath.normpath(posixpath.join(where or '.', spec[len(prefix) :])) if _is(spec, prefix) else '..'
                )
                if not target.startswith('..'):
                    out.add('path:' + target * (target != '.'))
    return sorted(out - {''})


def look(low, where, text):
    """(the units `(key, name, text)` a task file holds, the lines for the graph and the packages, the tool whose graph
    was not read in full or ''). A file that is not of the shape it should be, or too deep to be read, is not read in
    full; nothing in it stops the look."""
    try:
        return _look(low, where, text)
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError, MemoryError):
        return [], [], TOOL.get(low, '')


TOOL = {'turbo.json': 'turbo', 'turbo.jsonc': 'turbo', 'nx.json': 'nx', 'project.json': 'nx', 'package.json': 'nx'}


def _look(low, where, text):
    if low.endswith('.toml'):
        return [('mise:' + k, k, t) for k, t in mise_tasks(text).items()], [], ''
    data = loose_json(text)
    if data is None:
        return [], [], TOOL.get(low, '')
    if low.startswith('deno.'):
        return [('deno:' + k, k, t) for k, t in deno_tasks(data).items()], [], ''
    if low == 'package.json':
        name = data.get('name') if isinstance(data.get('name'), str) else ''
        nx = _shape(data.get('nx'), dict) or {}
        lines, units = _targets('nx', where, name or os.path.basename(where or '.'), nx.get('targets'))
        uses = ['uses:%s\t%s\t%s' % (name.lower(), where, ' '.join(deps(data, where)))] * bool(name)
        return units, lines + uses, ''
    if low in ('turbo.json', 'turbo.jsonc'):
        return [], _after('turbo', where or '*', data.get('tasks') if 'tasks' in data else data.get('pipeline')), ''
    if low == 'nx.json':
        table = _shape(data.get('targetDefaults'), dict) or {}
        return [], _after('nx', '*', table), 'nx' * any(':' in k for k in table)  # (by executor: matched to no task)
    name = data.get('name') if isinstance(data.get('name'), str) else os.path.basename(where or '.')
    lines, units = _targets('nx', where, name, data.get('targets'))
    return units, lines, ''


def tidy(lines):
    """The lines with each `uses` line cut to the names of the packages that were read (the others are no concern)."""
    known = {x[5:].partition('\t')[0] for x in lines if x.startswith('uses:')}
    out = []
    for x in lines:
        if x.startswith('uses:'):
            name, folder, used = (x[5:].split('\t') + ['', ''])[:3]
            x = 'uses:%s\t%s\t%s' % (
                name,
                folder,
                ' '.join(d for d in used.split() if d.lower() in known or d.startswith('path:')),
            )
        out.append(x)
    return out


def deno_tasks(data):
    """{task: its command and what it runs first} of a `deno.json`."""
    out = {}
    for name, entry in (data.get('tasks') if isinstance(data.get('tasks'), dict) else {}).items():
        if isinstance(entry, dict):
            needs = entry.get('dependencies') if isinstance(entry.get('dependencies'), list) else []
            first = '\n'.join('deno task ' + d for d in needs if isinstance(d, str))
            out[name] = first + '\n' + str(entry.get('command') or '')
        else:
            out[name] = str(entry)
    return out


def mise_tasks(text):
    """{task: its text} of a `mise.toml` (`[tasks.name]` tables, and `name = "command"` under `[tasks]`); what a task
    `depends` on is added as `mise run <task>` so that the look follows it."""
    out, heads = {}, list(HEAD.finditer(text))
    for i, m in enumerate(heads):
        body = text[m.end() : heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        body = body.split('\n[', 1)[0]  # the next table of any other name ends it
        deps = re.search(r'^depends\s*=\s*\[(.*?)\]', body, re.M | re.S)
        names = re.findall(r'["\']([^"\']+)["\']', deps.group(1)) if deps else []
        out[m.group(1) or m.group(2) or m.group(3)] = body + '\n'.join('\nmise run ' + d for d in names)
    inline = re.search(r'^\[tasks\]\s*$(.*?)(?=^\[|\Z)', text, re.M | re.S)
    for m in INLINE.finditer(inline.group(1) if inline else ''):
        out[m.group(1).strip('"')] = m.group(2) or m.group(3) or ''
    return out


KINDS = frozenset(
    ('turbo.json', 'turbo.jsonc', 'nx.json', 'project.json', 'deno.json', 'deno.jsonc', 'mise.toml', '.mise.toml')
)
MISE = re.compile(r'\bmise[ \t]+(?:(?:tasks|t)[ \t]+)?(?:run[ \t]+|r[ \t]+)?([\w:./-]+)')
DENO = re.compile(r'\bdeno[ \t]+task[ \t]+([\w:./-]+)')


def calls(text):
    """The keys of the mise and deno tasks a text runs."""
    return {'mise:' + m for m in MISE.findall(text)} | {'deno:' + m for m in DENO.findall(text)}


VALUED = {  # the options that take the next word as their value (it is no task name)
    'mise': ('-j', '--jobs', '-C', '--cd', '-E', '--env', '-o', '--output', '--cwd'),
    'deno': ('--cwd', '--config', '-c', '--lock', '--env-file', '--env'),
}
MAYBE = ('--tunnel',)  # an option that may or may not take a value: both readings are judged


def keys(name, argv):
    """The keys of `mise run NAME` (also `mise tasks run NAME` and `mise NAME`) and `deno task NAME`: the words before
    `--` that are no option and no option's value. Where an option may or may not take a value, both readings count."""
    out = _keys(name, argv, ())
    for opt in MAYBE:
        out += [k for k in _keys(name, argv, (opt,)) if k not in out] * (opt in argv)
    return out


def _keys(name, argv, also):
    pos, i = [], 1
    while i < len(argv) and argv[i] != '--' and argv[i] != ':::':
        w = argv[i]
        i += 1
        if w.startswith('-'):
            i += w != '-' and '=' not in w and (w in VALUED[name] or w in also)
        else:
            pos.append(w)
    if name == 'deno':
        return ['deno:' + a for a in pos[1:2]] * (pos[:1] == ['task'])
    if pos[:1] in (['tasks'], ['t']) and pos[1:2] in (['run'], ['r']):
        pos = pos[2:]
    elif pos[:1] in (['run'], ['r']):
        pos = pos[1:]
    else:
        pos = pos[:1]
    return ['mise:' + a for a in pos]
