"""From a raw import to the project file it names, by the project's own layout (no code is run, nothing installed is
asked). The result of every import is one of: `file` (resolved), `external` (a library: nothing in the project has that
name) or `unresolved` (the name is the project's but no file could be chosen). The share resolved is
resolved / (resolved + unresolved): libraries are not in the base, so it measures what the map could have followed."""

import json
import os
import re

from readers import tsconfig
from readers.langs import JS_EXT, JS_SOURCE, PROJECT_FILES, SRC_ROOTS, join
from readers.stdlib import STDLIB

from . import resolve_scala as scalamod

SCALA = ('Scala', 'Scala worksheet', 'sbt')


def common(a, b):
    n = 0
    for x, y in zip(a.split('/'), b.split('/')):
        if x != y:
            break
        n += 1
    return n


class Python:
    def __init__(self, paths, project=()):
        self.paths, project = set(paths), set(project)  # the .py files; every file of the project
        self.by_name = {}  # dotted name -> [(file, the folder the name starts from, a root any importer may use)]
        for p in sorted(paths):
            parts = p[:-3].split('/')
            if parts[-1] == '__init__':
                parts.pop()
            for i in range(len(parts)):
                root = '/'.join(parts[:i])
                # a root any importer's path reaches: the project's, a source folder, the folder of a Python project
                trusted = (
                    not root
                    or os.path.basename(root) in SRC_ROOTS
                    or any(root + '/' + b in project for b in PROJECT_FILES)
                )
                self.by_name.setdefault('.'.join(parts[i:]), []).append((p, root, trusted))
        # the first name of an import is the project's own when some folder every importer reaches holds it, unless it
        # is the standard library's and no file at the project root takes its place (a copy.py elsewhere is not `copy`)
        self.tops = {
            k.split('.')[0]
            for k, rows in self.by_name.items()
            if any(not x[1] if k.split('.')[0] in STDLIB else x[2] for x in rows)
        }
        self.memo = {}

    def module(self, name, importer):
        """The project file for a dotted module name, as seen from `importer`; None when there is none to choose."""
        here = importer.rpartition('/')[0]
        std = name.split('.')[0] in STDLIB  # only the project root can shadow the standard library
        ok = [
            p
            for p, root, trusted in self.by_name.get(name, ())
            if (not root if std else trusted or here == root or here.startswith(root + '/'))
        ]
        if len(ok) < 2:
            return ok[0] if ok else None
        return min(ok, key=lambda p: (-common(here, p), len(p), p))

    def sub(self, base, parts):
        """base/part/.../part as a module file or a package's `__init__`, or None."""
        stem = '/'.join(([base] if base else []) + parts)
        for cand in (stem + '.py', stem + '/__init__.py'):
            if cand in self.paths:
                return cand
        return None

    def imports(self, importer, raw):
        """[{'to', 'kind', 'line', 'names'}] for one file's raw imports."""
        out = []
        for r in raw:
            for mod in [r['mod']] + r.get('more', []):
                names = r.get('names', [])
                targets = (
                    self.relative(importer, r['level'], mod, names)
                    if r['level']
                    else self.absolute(importer, mod, names)
                )
                if targets:
                    out += [{'to': t, 'kind': 'file', 'line': r['line'], 'names': names} for t in sorted(set(targets))]
                else:
                    internal = r['level'] or mod.split('.')[0] in self.tops
                    out.append(
                        {
                            'to': ('.' * r['level']) + mod,
                            'kind': 'unresolved' if internal else 'external',
                            'line': r['line'],
                        }
                    )
        return out

    def relative(self, importer, level, mod, names):
        base = os.path.dirname(importer)
        for _ in range(level - 1):
            base = os.path.dirname(base)
        parts = [x for x in mod.split('.') if x]
        main = (
            self.sub(base, parts) if parts else (base + '/__init__.py' if base + '/__init__.py' in self.paths else None)
        )
        if not base and not parts:
            main = '__init__.py' if '__init__.py' in self.paths else None
        subs = [self.sub(base, parts + [n]) for n in names if n != '*']
        found = [s for s in subs if s]
        return found or ([main] if main else [])

    def absolute(self, importer, mod, names):
        parts = mod.split('.')
        while parts:  # `import a.b.c` where c is not a module: the longest module that is
            main = self.module('.'.join(parts), importer)
            if main:
                break
            parts.pop()
        else:
            main = None
        subs = [self.module(mod + '.' + n, importer) for n in names if n != '*']  # also under a namespace package
        found = [s for s in subs if s]
        return found or ([main] if main else [])


def entry(to, kind, line, names=()):
    return (
        {'to': to, 'kind': kind, 'line': line, 'names': list(names)}
        if kind == 'file'
        else {'to': to, 'kind': kind, 'line': line}
    )


class Plain:
    """What the rules languages share: a set of paths, and a way to say what an import named."""

    CAP = 50  # files one import may name; a Go package is every file in it, so it gets more
    internal_only = False  # only a name the project owns is counted (a library is `external`, not unresolved)

    def __init__(self, paths, read, pkgs):
        self.paths, self.read, self.pkgs = set(paths), read, pkgs
        self.setup()

    def setup(self):
        pass

    def imports(self, importer, raw):
        out = []
        for r in raw:
            found, internal = self.find(importer, r)
            if found:
                found = sorted(set(found))
                out += [entry(t, 'file', r['line'], r.get('names', ())) for t in found[: self.CAP]]
                if len(found) > self.CAP:  # the rest is not followed: the share resolved says so, and so does reach
                    out.append(
                        dict(entry(r['mod'], 'unresolved', r['line']), cut=sorted({os.path.dirname(f) for f in found}))
                    )
            else:
                out.append(entry(r['mod'], 'unresolved' if internal else 'external', r['line']))
        return out


class JavaScript(Plain):
    def setup(self):
        self.pkg_dirs, self.aliases, self.unread = {}, [], []  # name -> folder; (tsconfig folder, pattern, [targets])
        self.bases = []  # (tsconfig folder, its baseUrl folder): a bare import may be a file under it
        for p in sorted(self.paths):
            base = os.path.basename(p)
            if base == 'package.json' and 'node_modules' not in p:
                try:
                    name = json.loads(self.read(p)).get('name')
                except ValueError:
                    name = None
                if isinstance(name, str):
                    self.pkg_dirs[name] = os.path.dirname(p)
            elif base in ('tsconfig.json', 'jsconfig.json'):
                ts = self.config(p, ())
                if ts is None:
                    self.unread.append(p)  # a config that cannot be read: any alias it holds is unknown
                    continue
                root = ts['root'] if ts.get('root') is not None else ts.get('pdir')
                if ts.get('root') is not None:
                    self.bases.append((os.path.dirname(p), ts['root']))
                for pat, targets in (ts.get('paths') or {}).items():
                    if isinstance(targets, list):
                        self.aliases.append(
                            (os.path.dirname(p), pat, [join(root, t) for t in targets if isinstance(t, str)])
                        )

    def config(self, p, seen):
        """{'root', 'paths', 'pdir'} of the config at `p`: its own options over what its `extends` gives, as the
        compiler reads them. None when `p` cannot be read. An extends that is no project file (a package, a file the
        project lacks, a cycle) adds `p` to `unread`: what it gave is unknown, what `p` itself says is kept."""
        ts = tsconfig.parse(self.read(p)) if p in self.paths and p not in seen else None
        if ts is None:
            return None
        here, out = os.path.dirname(p), {}
        for e in ts['extends']:
            base = join(here, e)
            got = (
                self.config(base if base in self.paths else base + '.json', seen + (p,)) if e.startswith('.') else None
            )
            if got is None:
                self.unread.append((seen or (p,))[0])  # the config the importers answer to, not the base
            else:
                out.update(got)
        if ts['baseUrl'] is not None:
            out['root'] = join(here, ts['baseUrl'])
        if ts['paths'] is not None:
            out.update(paths=ts['paths'], pdir=here)
        return out

    def alias(self, here, mod):
        """The file an alias import names: the nearest config, then the longest written-out pattern, then the first
        target that is a file. None when no alias fits."""
        best = None
        for base, pat, targets in self.aliases:
            if not base or here == base or here.startswith(base + '/'):
                pre, star, post = pat.partition('*')
                if mod == pat or (star and mod.startswith(pre) and mod.endswith(post) and len(mod) >= len(pat) - 1):
                    mid = mod[len(pre) : len(mod) - len(post)] if star else ''
                    key = (len(base), len(pre) if star else len(mod) + 1)
                    hit = next((h for h in (self.file(t.replace('*', mid, 1)) for t in targets) if h), None)
                    if hit and (best is None or key > best[0]):
                        best = (key, hit)
        return best[1] if best else None

    def file(self, stem):
        for e in JS_EXT:
            for cand in (stem + e, stem + '/index' + e):
                if cand in self.paths:
                    return cand
        base, ext = os.path.splitext(stem)  # TypeScript is written `./x.js` for the file `x.ts`
        for e in JS_SOURCE.get(ext, ()):
            if base + e in self.paths:
                return base + e
        return None

    def find(self, importer, r):
        mod, here = re.sub(r'/{2,}', '/', r['mod']), os.path.dirname(importer)  # `a//b` is `a/b`
        if mod.startswith('.'):
            hit = self.file(join(here, mod))
            return ([hit] if hit else []), True
        hit = self.alias(here, mod)
        near = [b for b in self.bases if not b[0] or here == b[0] or here.startswith(b[0] + '/')]
        hit = hit or (self.file(join(max(near, key=lambda b: len(b[0]))[1], mod)) if near else None)  # the nearest
        if hit:
            return [hit], True
        for name, folder in self.pkg_dirs.items():
            if mod == name or mod.startswith(name + '/'):
                rest = mod[len(name) + 1 :]
                hit = (
                    self.file(join(folder, rest))
                    if rest
                    else (self.file(join(folder, 'src/index')) or self.file(join(folder, 'index')))
                )
                return ([hit] if hit else []), True
        # under a config the map could not read, no bare name can be called "a library": it may be that config's alias
        return [], any(not u or here == u or here.startswith(u + '/') for u in map(os.path.dirname, self.unread))


class Go(Plain):
    CAP = 500

    def setup(self):
        self.modules = []  # (import path prefix, folder)
        for p in sorted(self.paths):
            if os.path.basename(p) == 'go.mod':
                m = re.search(r'^module\s+(\S+)', self.read(p), re.M)
                if m:
                    self.modules.append((m.group(1), os.path.dirname(p)))
        self.by_dir = {}
        for p in sorted(self.paths):
            if p.endswith('.go') and not p.endswith('_test.go'):
                self.by_dir.setdefault(os.path.dirname(p), []).append(p)

    def find(self, importer, r):
        for prefix, folder in self.modules:
            if r['mod'] == prefix or r['mod'].startswith(prefix + '/'):
                return self.by_dir.get(join(folder, r['mod'][len(prefix) + 1 :]), []), True
        return [], False


class Jvm(Plain):
    """Java, Kotlin and C#: an import names a class (or a namespace) that a file declares with its package."""

    narrow = staticmethod(lambda files, importer: files)  # the map sets what the build files say (`Names.narrow`)
    guess = narrow  # and which files a guess may mean (`Names.guess`)

    def setup(self):
        self.by_name, self.by_pkg = {}, {}
        for p, pkg in sorted(self.pkgs.items()):
            stem = os.path.splitext(os.path.basename(p))[0]
            self.by_name.setdefault(pkg + '.' + stem, []).append(p)
            self.by_pkg.setdefault(pkg, []).append(p)

    def add_declared(self, by_pkg):
        """Names the Scala files of the same build declare, so a Java or Kotlin import of them is followed too."""
        for pk, names in sorted(by_pkg.items()):
            for nm, files in sorted(names.items()):
                found = [f for f in files if f.endswith(('.scala', '.sc', '.kt'))]
                self.by_name.setdefault(pk + '.' + nm, []).extend(found)
                self.by_pkg.setdefault(pk, []).extend(f for f in found if f not in self.by_pkg.get(pk, []))

    def find(self, importer, r):
        mod = r['mod']
        if mod.endswith('.*'):
            return self.guess(self.by_pkg.get(mod[:-2], []), importer)[:20], scalamod.owns(
                self.by_pkg, self.by_pkg, mod[:-2]
            )
        name = mod
        while name:  # a class, a member of one, a class nested in one
            if name in self.by_name:
                return self.narrow(self.by_name[name], importer), True
            name = name.rpartition('.')[0]
        return self.by_pkg.get(mod, [])[:20], scalamod.owns(self.by_pkg, self.by_pkg, mod)

    def imports(self, importer, raw):
        out = []
        for r in raw:
            found, internal = self.find(importer, r)
            wild = r['mod'].endswith('.*')  # a wildcard says nothing of which class: every file it may mean is `may`
            may = {'may': True} if found and (wild or len(found) > 1 and r['mod'] not in self.by_pkg) else {}
            out += [dict(entry(t, 'file', r['line'], r.get('names', ())), **may) for t in sorted(set(found))[:50]] or [
                entry(r['mod'], 'unresolved' if internal else 'external', r['line'])
            ]
        return out


class Rust(Plain):
    def find(self, importer, r):
        here, mod = os.path.dirname(importer), r['mod']
        if r.get('decl'):  # `mod x;` is a file beside this one, or under its own folder
            stem = os.path.splitext(os.path.basename(importer))[0]
            for base in [here] if stem in ('mod', 'lib', 'main') else [join(here, stem), here]:
                for cand in (join(base, mod + '.rs'), join(base, mod, 'mod.rs')):
                    if cand in self.paths:
                        return [cand], True
            return [], True
        parts = mod.split('::')
        if parts[0] != 'crate':
            return [], False
        root = here
        while root and root + '/Cargo.toml' not in self.paths:
            root = os.path.dirname(root)
        base = join(root, 'src')
        while len(parts) > 1:
            for cand in (join(base, *parts[1:]) + '.rs', join(base, *parts[1:], 'mod.rs')):
                if cand in self.paths:
                    return [cand], True
            parts.pop()
        return [], True


class CFamily(Plain):
    def setup(self):
        self.by_base = {}
        for p in sorted(self.paths):
            self.by_base.setdefault(os.path.basename(p), []).append(p)

    def find(self, importer, r):
        mod = r['mod']
        if r.get('system'):
            return [], False
        hit = join(os.path.dirname(importer), mod)
        if hit in self.paths:
            return [hit], True
        same = [
            p for p in self.by_base.get(os.path.basename(mod), []) if p.endswith('/' + mod.lstrip('./')) or p == mod
        ]
        return sorted(same, key=lambda p: (-common(importer, p), p))[:1], True  # the includer's own module first


class Ruby(Plain):
    def find(self, importer, r):
        mod = r['mod'] if r['mod'].endswith('.rb') else r['mod'] + '.rb'
        if r.get('relative'):
            hit = join(os.path.dirname(importer), mod)
            return ([hit] if hit in self.paths else []), True
        tails = sorted(p for p in self.paths if p.endswith('/' + mod) or p == mod)
        return tails[:1], bool(tails)


class Php(Plain):
    def find(self, importer, r):
        if r.get('path'):
            hit = join(os.path.dirname(importer), r['mod'])
            return ([hit] if hit in self.paths else []), True
        tail = r['mod'].replace('\\', '/') + '.php'
        tails = sorted(p for p in self.paths if p.endswith('/' + tail) or p == tail)
        return tails[:1], bool(tails)


def make(paths, read, pkgs, scala=None, module_of=None, deps=None, test_of=None):
    """{language: resolver}: Python by its own rules, the rest by the small tables above. `scala` is {path: record}
    for the Scala files (their packages and declared names), `module_of` the build module a path is in."""
    paths = list(paths)
    groups = (
        (JavaScript, ('JavaScript', 'TypeScript', 'Vue', 'Svelte')),
        (Go, ('Go',)),
        (Jvm, ('Java', 'Kotlin', 'C#')),
        (Rust, ('Rust',)),
        (CFamily, ('C', 'C++')),
        (Ruby, ('Ruby',)),
        (Php, ('PHP',)),
    )
    out = {'Python': Python([p for p in paths if p.endswith('.py')], paths)}
    for cls, langs in groups:
        one = cls(paths, read, pkgs)
        out.update({lang: one for lang in langs})
    jvm = {p: k for p, k in pkgs.items() if p.endswith(('.java', '.kt'))}
    one = scalamod.Resolver(scala or {}, jvm, module_of or (lambda p: ''), deps, test_of)
    out.update({lang: one for lang in SCALA})
    out['Java'].narrow, out['Java'].guess = one.names.narrow, one.names.guess
    out['Java'].add_declared(one.names.by_pkg)  # a Java file may import a class a Scala file of the same build declares
    return out
