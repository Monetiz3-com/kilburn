"""The words and links of a plan that look like names, put in groups so that an owner is asked about a few things and
not about two thousand: links to the project's own repository (the kit's host and `/owner/repo` exactly), links to
well-known public sites (an exact host from a short list), file names git tracks in the project; everything else, words
that look like people or companies and every other link, is listed whole. It sorts and words; the core refuses a post
until each group has its yes."""

import posixpath
from urllib.parse import unquote, urlparse

from . import filesafe

PUBLIC = frozenset(  # exact hosts of sites everyone reads; no subdomain, no site where anyone may publish under a name
    'docs.python.org www.python.org python.org pypi.org www.npmjs.com npmjs.com nodejs.org developer.mozilla.org '
    'en.wikipedia.org stackoverflow.com www.w3.org w3.org datatracker.ietf.org www.rfc-editor.org '
    'creativecommons.org opensource.org kubernetes.io docs.docker.com'.split()
)
HOME = 'github.com'  # the host the kit's repository is on: the only host a link to the project's own repository has
LIST_FILE = '.factory/work/names-asked.txt'
ORDER = ('repo', 'public', 'files', 'rare', 'people')
LABELS = {
    'repo': "links to this project's own repository",
    'public': 'links to well-known public sites',
    'files': 'file names inside the project',
    'rare': 'other links, said one by one',
    'people': 'words that look like people or companies',
}
WHOLE = ('rare', 'people')  # the groups said name by name
SHOWN = 12  # names said of a group: the rest are counted, and all of them are in the file


def host_of(link):
    """The host of a web link, in lower case, exactly as written (no `www.` taken off)."""
    return (urlparse(link).hostname or '').lower()


def own_repo(link, repo):
    """True when `link` is on the kit's host and its path is the project's repository, `/owner/repo`, then `/` or its
    end: not a longer name, not a host that only begins with the same letters, not a query that repeats the path."""
    u = urlparse(link)
    path = u.path
    for _ in range(3):  # %2e%2e and %2f are what they say; the path is judged after the dots are taken out
        path = unquote(path)
    path = posixpath.normpath('/' + path.replace('\\', '/').lstrip('/')).lower()
    mine = '/' + repo.lower()
    return bool(repo) and host_of(link) == HOME and (path == mine or path.startswith(mine + '/'))


def tracked(root):
    """The paths git tracks in the project and their last names: the only names that count as file names."""
    from sfk.common import git

    r = git(root, 'ls-files', check=False)
    paths = r.stdout.splitlines() if r.returncode == 0 else []
    return set(paths) | {x.rsplit('/', 1)[-1] for x in paths}


def groups(left, repo='', files=()):
    """{kind: [names]} for the kinds that are not empty, in the order the owner reads them. The kind a name gets is
    the strictest it earns: the project's own repository by host and path, a public site by its exact host, a file
    name only if git tracks it; everything else is a word that looks like a person or a company, or a link to some other
    place, and is said whole."""
    web = [x for x in left if x.startswith(('http://', 'https://'))]
    got = {k: [] for k in ORDER}
    for n in left:
        h = host_of(n) if n in web else ''
        if h and own_repo(n, repo):
            got['repo'].append(n)
        elif h:
            got['public' if h in PUBLIC else 'rare'].append(n)
        elif n in files:
            got['files'].append(n)
        else:
            got['people'].append(n)
    return {k: v for k, v in got.items() if v}


def cut(names, where=''):
    """The first `SHOWN` names, then how many more there are (and where they all are)."""
    more = len(names) - SHOWN
    return ', '.join(names[:SHOWN]) + (' and %d more%s' % (more, ': all of them are in ' + where if where else '')) * (
        more > 0
    )


def words(got, listed=LIST_FILE):
    """The lines that show the groups: a count for each, and the first names where they are people or rare links."""
    out = []
    for i, (kind, names) in enumerate(got.items(), 1):
        line = '  %d. %d %s' % (i, len(names), LABELS[kind])
        out.append(line + (': ' + cut(names, listed) if kind in WHOLE else ''))
    return out + ['The whole list is in %s.' % listed]


def keep(root, got):
    """Write the whole list, a group at a time, in the kit's own untracked folder."""
    filesafe.write(root, LIST_FILE, ''.join('%s\n%s\n\n' % (LABELS[k], '\n'.join(v)) for k, v in got.items()))
