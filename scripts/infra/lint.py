"""The lint of the project's infrastructure files before any plan: what a plan or an apply must never run or fetch.
Refused: `local-exec` and `remote-exec`, the `external` and `http` data sources, a provider or module that is not pinned
to one exact version (a range, a branch, `latest`), a module from a path outside the repository, and a state place the
owner did not set (`cfg['infra_backend']`, written `s3://bucket/key`, `gcs://bucket/key`, `azurerm://container/key`, or
the backend's type for any other). A pure function over the `.tf` files of `infra_dir`; a file in a form it does not
read (JSON, `.tofu`) or a link is refused, not read."""

import os
import re

from sfk.common import tree_read

STRING = r'"(?:\\.|[^"\\])*"'
HEAD = re.compile(r'([A-Za-z_][\w-]*)((?:\s+(?:%s|[\w-]+))*)\s*\{' % STRING)
EXACT = re.compile(r'=?\s*v?\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?')
NOT_READ = {True: 'a configuration written in JSON', False: 'a .tofu file'}
MIRRORS = (
    'terraform.d',
    '.terraform',
    '.terraform.d',
    '.local/share/terraform/plugins',
    '.local/share/opentofu/plugins',
)
CLI_CONFIG = ('.terraformrc', '.tofurc', 'terraform.rc')  # the tool's own settings: dev_overrides run a binary
BUILT_IN = ['hashicorp/aws', 'cloudflare/cloudflare']
REF = re.compile(r'[0-9a-f]{40}')  # the one pin of a git module: a full commit id


def clean(text):
    """The text with its comments blanked out (same length, same lines); strings stay as they are."""
    keep = lambda m: m.group(0) if m.group(0).startswith('"') else re.sub(r'[^\n]', ' ', m.group(0))  # noqa: E731
    return re.sub(STRING + r'|#[^\n]*|//[^\n]*|/\*.*?\*/', keep, text, flags=re.S)


def close(text, at):
    """The index of the brace that closes the one before `at` (strings skipped)."""
    depth = 1
    for m in re.finditer(STRING + r'|[{}]', text[at:]):
        depth += {'{': 1, '}': -1}.get(m.group(0), 0)
        if not depth:
            return at + m.start()
    return len(text)


def blocks(text, base=0):
    """(kind, labels, body, offset) of each block in `text`, and of the blocks inside it."""
    at = 0
    while m := HEAD.search(text, at):
        end = close(text, m.end())
        labels = [x.strip('"') for x in re.findall(STRING + r'|[\w-]+', m.group(2))]
        yield m.group(1), labels, text[m.end() : end], base + m.start()
        yield from blocks(text[m.end() : end], base + m.end())
        at = end + 1


def attr(body, name):
    m = re.search(r'(?m)(?:^|[{,;])\s*%s\s*=\s*"([^"]*)"' % name, body)
    return m.group(1) if m else None


def place(kind, labels, body):
    """The state place a `backend` or `cloud` block names, in the form `infra_backend` is written."""
    if kind == 'cloud':
        return 'cloud://%s' % attr(body, 'organization')
    key = {'s3': 'bucket', 'gcs': 'bucket', 'azurerm': 'container_name'}.get(labels[0] if labels else '')
    return '%s://%s/%s' % (labels[0], attr(body, key), attr(body, 'key')) if key else (labels[0] if labels else '')


def remote(src):
    return re.sub(r'^(git::)?((https?|ssh)://)?(git@)?', '', src)


def source_problem(src, version, here, top, allowed=()):
    """Why a module `src` is not pinned to one exact version, or '' (`here`: its folder, for a local path, which must
    lie inside `top`, the infrastructure folder: the files this lint reads). A module from anywhere
    else is code the tool downloads and this lint never reads: its publisher or host must be one the owner listed."""
    if src.startswith(('./', '../')) or src.startswith('/'):
        path = os.path.normpath(os.path.join(here, src))
        if src.startswith('/') or path.startswith('..'):
            return 'a module path outside the repository: %s' % src
        return (
            ''
            if path == top or path.startswith(top + '/')
            else 'a module outside %s, where nothing is read: %s' % (top, src)
        )
    if re.search(r'git::|github\.com|bitbucket\.org|\.git\b|git@', src):
        found = re.search(r'ref=([^&]*)', src)
        why = (
            ''
            if found and REF.fullmatch(found.group(1)) and src.count('ref=') == 1
            else 'a git module is pinned to a full commit id, not a tag or a branch: %s' % src
        )
    elif '://' in src:
        why = 'a source that cannot be pinned to a version: %s' % src
    else:
        why = '' if version and EXACT.fullmatch(version) else 'a source without one exact version: %s' % src
    bare = remote(src)
    if not why and not any(re.match(re.escape(a) + r'([/?:]|$)', bare) for a in map(remote, allowed)):
        why = 'a module from %s is not allowed: the owner can list it in infra_allowed_sources, from main: %s' % (
            bare.split('/')[0],
            src,
        )
    return why


def file_problems(rel, text, cfg):
    text, here, out = clean(text), os.path.dirname(rel), []
    top = os.path.normpath(cfg.get('infra_dir', 'infra'))
    line = lambda at: text.count('\n', 0, at) + 1  # noqa: E731
    for kind, labels, body, at in blocks(text):
        why = []
        if kind == 'provisioner' and labels[:1] and labels[0] in ('local-exec', 'remote-exec'):
            why = ['the provisioner %s runs a command on a machine the plan reaches' % labels[0]]
        elif kind == 'data' and labels[:1] and labels[0] in ('external', 'http'):
            why = ['the data source %s fetches or runs what the plan cannot see' % labels[0]]
        elif kind == 'module':
            why = [
                source_problem(
                    attr(body, 'source') or '', attr(body, 'version'), here, top, cfg.get('infra_allowed_sources', [])
                )
            ]
        elif kind == 'required_providers':
            for name, spec in re.findall(r'([\w-]+)\s*=\s*(\{[^{}]*\}|%s)' % STRING, body):
                ver, src = attr(spec, 'version') or spec.strip('"'), attr(spec, 'source') or 'hashicorp/' + name
                if not EXACT.fullmatch(ver):
                    why.append('the provider %s has no one exact version: %s' % (name, ver))
                if re.sub(r'^registry\.(terraform\.io|opentofu\.org)/', '', src) not in BUILT_IN + cfg.get(
                    'infra_allowed_sources', []
                ):
                    why.append(
                        'the provider %s (%s) is not one the owner allowed (infra_allowed_sources)' % (name, src)
                    )
        elif kind in ('backend', 'cloud') and place(kind, labels, body) != cfg.get('infra_backend', ''):
            why = [
                'the state place %s is not the one the owner set (%s)'
                % (place(kind, labels, body), cfg.get('infra_backend') or 'none')
            ]
        out += ['%s:%d: %s' % (rel, line(at), w) for w in why if w]
    return out


def problems(tree_root, cfg):
    """['<file>:<line>: <reason>'] for every banned form in the `.tf` files of `infra_dir`, sorted. A link, of a file or
    of a folder, is refused and never followed: the tool would read through it what this lint did not."""
    top, out = cfg.get('infra_dir', 'infra'), []
    for here, dirs, files in os.walk(tree_root):  # anywhere in the tree, not only under `top`: a PR may ship one
        dirs[:] = [d for d in dirs if d != '.git']
        for d in list(dirs):  # a folder of plugins or mirrors: what the tool runs there is never read here
            rel = os.path.relpath(os.path.join(here, d), tree_root)
            if any(rel == m or rel.endswith('/' + m) for m in MIRRORS):
                out.append('%s:1: %s holds plugins and modules the tool runs unseen: remove it' % (rel, d))
                dirs.remove(d)
        out += [
            '%s:1: %s sets how the tool runs its providers: remove it'
            % (os.path.relpath(os.path.join(here, n), tree_root), n)
            for n in files
            if n in CLI_CONFIG
        ]
    for here, dirs, files in os.walk(os.path.join(tree_root, top)):
        dirs[:] = [d for d in dirs if d not in MIRRORS]  # said above, and not read
        for name in sorted(dirs + files):
            rel = os.path.relpath(os.path.join(here, name), tree_root)
            if os.path.islink(os.path.join(tree_root, rel)):
                out.append('%s:1: a link is not read: put the file itself here' % rel)
            elif name in files:
                text = tree_read(tree_root, rel, errors='replace')
                if '\0' in text:
                    out.append('%s:1: a binary file is not allowed here: nothing in it can be read' % rel)
                elif name.endswith(('.tf.json', '.tofu', '.tofu.json')):  # forms the tool reads and this lint does not
                    out.append('%s:1: %s is not read: write it in a .tf file' % (rel, NOT_READ[name.endswith('json')]))
                elif name.endswith('.tf'):
                    out += file_problems(rel, text, cfg)
    return sorted(out)
