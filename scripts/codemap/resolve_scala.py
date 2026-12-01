"""Scala imports followed by (package, declared name) across the Scala and Java files of one build. The reader half,
one file into names and imports, is `readers.scala`; this half knows every file of the project. A name in more than one
package is chosen by Scala's own order (an explicit import, then a wildcard, then the file's own and enclosing
packages); when two files still declare it, the one in the importer's own build module if it is the only one there, else
`unresolved`: never a guess shown as exact."""

import os

PLATFORM = {'scala', 'java', 'javax', 'jdk', 'sun'}  # never the project's own, whatever a shim file declares
MAX_EDGES = 300  # the files one file may be said to use by name alone (same package, wildcard)


def owns(by_pkg, known, full):
    """Is a miss the project's own (`unresolved`), no library's? The name starts with a package the project declares
    names in (two parts at least), or all but its last part is a package it knows."""
    parts = full.split('.')
    heads = ['.'.join(parts[:k]) for k in range(1, len(parts) + 1)]  # each leading part of the name
    return parts[0] not in PLATFORM and (any(h in by_pkg for h in heads[1:-1]) or any(h in known for h in heads[-2:]))


class Names:
    """What the project declares: {package: {name: [files]}}, and every package it knows (with its prefixes)."""

    def __init__(self, info, jvm, module_of, deps=None, test_of=None):
        self.by_pkg, self.known, self.module_of, self.deps = {}, set(), module_of, deps or {}
        self.test_of = test_of or (lambda p: False)
        for p, rec in sorted(info.items()):
            for pk, nm in rec['decl']:
                self.by_pkg.setdefault(pk, {}).setdefault(nm, []).append(p)
            for pk in rec['vis'] + [rec['pkg']]:
                self.add_known(pk)
        for p, pk in sorted(jvm.items()):  # Java and Kotlin files of the same build: the public class is the file's
            self.by_pkg.setdefault(pk, {}).setdefault(os.path.splitext(os.path.basename(p))[0], []).append(p)
            self.add_known(pk)

    def add_known(self, pk):
        parts = pk.split('.') if pk else []
        for k in range(1, len(parts) + 1):
            self.known.add('.'.join(parts[:k]))

    def near(self, module):
        """The modules a module depends on, directly or through others (the build files say which)."""
        seen, todo = set(), list(self.deps.get(module, ()))
        while todo:
            m = todo.pop()
            if m not in seen:
                seen.add(m)
                todo += self.deps.get(m, ())
        return seen

    def narrow(self, files, importer):
        """The files an import may mean among those declaring a name: the importer's own module's, else those of
        the modules it depends on, else all. More than one left means the importer cannot tell, and is listed `may`."""
        files, mod = sorted(set(files)), self.module_of(importer)
        pools = (
            [f for f in files if self.module_of(f) == mod],
            [f for f in files if self.module_of(f) in self.near(mod)],
        )
        return next((p for p in pools if p and len(files) > 1), files)

    def guess(self, files, importer):
        """Files a name may mean by a guess (a wildcard, the same package): a file of the main folders is never
        taken to use a file of the test folders that way; an explicit import of one is followed by `lookup`."""
        return [f for f in files if not self.test_of(f) or self.test_of(importer)]

    def lookup(self, full, importer):
        """([files], found) for `a.b.C` or `a.b.C.member`; found says some project file declares the name."""
        parts = full.split('.')
        for k in range(len(parts), 0, -1):
            if '.'.join(parts[:k]) in self.known:  # a package or package object: its names are found by package
                break
            files = self.by_pkg.get('.'.join(parts[: k - 1]), {}).get(parts[k - 1])
            if files:
                return self.narrow(files, importer), True
        return [], False


class Resolver:
    """`imports(importer, raw, rec)` like the other resolvers, with the file's own record for what it uses."""

    wants_rec = True
    internal_only = False

    def __init__(self, info, jvm, module_of, deps=None, test_of=None):
        self.names = Names(info, jvm, module_of, deps, test_of)

    @staticmethod
    def candidates(r):
        """The full names an import may mean, the nearest enclosing package first (a relative import)."""
        mod, sc = r['mod'], r.get('sc', '')
        if mod.startswith('_root_.'):
            return [mod[7:]]
        parts = sc.split('.') if sc else []
        return ['.'.join(parts[:k]) + '.' + mod for k in range(len(parts), 0, -1)] + [mod]

    def miss(self, cands):
        """What an import nothing declares is: the project's own (unresolved) or a library (external)."""
        return 'unresolved' if owns(self.names.by_pkg, self.names.known, cands[-1]) else 'external'

    def imports(self, importer, raw, rec=None):
        rec = rec or {}
        out, own, uses = [], {n for _, n in rec.get('decl', ())}, rec.get('uses', ())
        explicit, claimed = set(), set()
        for r in raw:
            if r.get('wild') or r['mod'].startswith('$'):
                continue
            mod = r['mod']
            explicit.add(mod.rpartition('.')[2])
            cands = self.candidates(r)
            hits = [(self.names.lookup(c, importer), c) for c in cands]
            hit = next((f for (f, found), c in hits if found), None)
            if hit:
                out += files_of(hit, r['line'], [mod.rpartition('.')[2]])
            elif any(c in self.names.known for c in cands):
                continue  # a package named by itself: nothing to follow
            else:
                out.append(entry(mod, self.miss(cands), r['line']))
        for r in raw:
            if r['mod'].startswith('$'):  # Ammonite `import $ivy...`, `$file...`: a library or a script
                out.append(entry(r['mod'], 'external', r['line']))
        for r in raw:  # wildcards: the names the file uses that the package (or object) declares
            if not r.get('wild') or r['mod'].startswith('$'):
                continue
            cands, done = self.candidates(r), False
            for c in [x for x in cands if x not in self.names.known]:  # a package is read by its names, below
                f, found = self.names.lookup(c, importer)
                if found:  # an object or a class: its own file
                    out += files_of(f, r['line'], ['*'])
                    done = True
                    break
            for c in [] if done else cands:
                members = self.names.by_pkg.get(c)
                if members is None:
                    continue
                done = True
                for u in uses:
                    if u in own or u in explicit or u not in members:
                        continue
                    claimed.add(u)
                    out += files_of(self.names.narrow(self.names.guess(members[u], importer), importer), r['line'], [u])
                break
            if not done and not any(c in self.names.known for c in cands):
                out.append(entry(r['mod'], self.miss(cands), r['line']))
        for pk in rec.get('vis', ()):  # the file's own and enclosing packages: used without any import
            members = self.names.by_pkg.get(pk, {})
            for u in uses:
                if u in own or u in explicit or u in claimed or u not in members:
                    continue
                fs = self.names.narrow(self.names.guess(members[u], importer), importer)
                if not fs or fs == [importer]:
                    continue
                claimed.add(u)
                out += files_of(fs, 1, [u])
        files = [o for o in out if o['kind'] == 'file']
        if len(files) > MAX_EDGES:  # a file that names the world: keep the first, say nothing false about the rest
            keep = {id(o) for o in files[:MAX_EDGES]}
            out = [o for o in out if o['kind'] != 'file' or id(o) in keep]
        return out


def files_of(files, line, names):
    """One entry for each file an import may mean; with more than one it is marked `may`."""
    return [dict(entry(f, 'file', line, names), **({'may': True} if len(files) > 1 else {})) for f in files]


def entry(to, kind, line, names=()):
    return (
        {'to': to, 'kind': kind, 'line': line, 'names': list(names)}
        if kind == 'file'
        else {'to': to, 'kind': kind, 'line': line}
    )
