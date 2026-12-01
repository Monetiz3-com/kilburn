"""freshstart.signkinds: in what order the deploy scan reads (workflows, then build and deploy files, then code, then
documents, logs and data) and how strong a sign is: 2 for a file that runs a deploying command (a workflow step, a build
specification, a script that calls a cloud program's deploying verb), 1 for one that only holds the word, 0 for an
example, a log, a test or a record. What the look and set-up say first is the strongest."""

import re

from readers import langs

from . import deploysigns as lists

SEEN = {}  # the text of each file the last scan found
KINDS = ('workflows', 'build and deploy files', 'code', 'documents, logs and data')
INFRA = re.compile(r'(?:^|/)(?:infra|infrastructure|terraform|deploy|ops|cdk|pulumi|k8s|helm|charts)/', re.I)
BUILD = re.compile(
    r'(?:^|/)(?:cloudbuild|buildspec|appspec|jenkinsfile|\.gitlab-ci|azure-pipelines|bitbucket-pipelines|\.circleci/'
    r'config|\.travis)',
    re.I,
)
IAC = re.compile(
    r'cloudbuild_trigger|codepipeline|aws_codebuild|build_trigger', re.I
)  # infrastructure code that builds
NOISE = re.compile(  # an example, a test, a log, a record or an old tool's folder (whole words, not letters in a name)
    r'(?:^|/)(?:tests?|specs?|__tests__|fixtures?|docs?|examples?|samples?|\.claude|\.codex|\.agents|\.cursor)/'
    r'|(?:^|[/._-])(?:tests?|specs?)(?=[._-]|$)|\.(?:example|sample|log)$|(?:^|/)\.env(?:\.[\w.-]+)?$',
    re.I,
)
DATA = re.compile(r'\.(?:csv|sql|jsonl?|lock|md|txt|rst)$', re.I)
RUNS = re.compile(  # a command that deploys, not the word
    r'(?:terraform|tofu|pulumi)\s+(?:apply|up)\b|kubectl\s+(?:set image|apply|rollout)|helm\s+(?:upgrade|install)'
    r'|docker\s+push|twine\s+upload|npm\s+publish|ansible-playbook|gh\s+release\s+create'
    r'|(?:aws|gcloud|az|wrangler|vercel|netlify|flyctl|fly|firebase|serverless|sls|cdk|heroku|doctl|rsync|scp)\b'
    r'[^\n]*\b(?:deploy|sync|publish|push|apply|update-function-code)\b'
    r'|(?:npm|yarn|pnpm)\s+run\s+[\w:-]*(?:deploy|release|publish)|make\s+[\w-]*(?:deploy|release|publish)'
    r'|\./[\w/.-]*deploy',
    re.I,
)
FILTER = re.compile(r'^(\s*)(paths|includedFiles|included_files)\s*[:=]\s*(.*)$')
GATED = re.compile(r'(?:^|[\s{,])environment\s*:|id-token\s*:\s*write', re.I | re.M)  # a deployment environment
DOCUMENT = re.compile(r'\.(?:md|rst|txt|adoc)$', re.I)  # a document describes, it never runs


def kind(path):
    """0 workflow, 1 build or deploy file, 2 code, 3 document, log or data: the order of reading."""
    if path.startswith(('.github/workflows/', '.github/actions/')):
        return 0
    if lists.NAMED.search(path) or lists.CALLERS.search(path) or INFRA.search(path):
        return 1
    return 2 if langs.classify(path)[1] == 'code' else 3


def strength(path, text=None):
    """2, 1 or 0 (see the top); the text is the one the last scan read."""
    text, k = SEEN.get(path, '') if text is None else text, kind(path)
    if path.startswith('settings:'):
        return 2
    if k == 0 and GATED.search(text):
        return 2  # a deployment environment opens its secrets and approvals, whatever the file is named
    if DOCUMENT.search(path):
        return 0 if k > 1 or NOISE.search(path) else 1
    if (NOISE.search(path) or (k > 1 and DATA.search(path))) and not RUNS.search(text):
        return 0  # a file that runs a deploying command is never the weakest, wherever it sits
    if k == 0 and lists.FLOW.search(text) or RUNS.search(text):
        return 2
    return 2 if k == 1 and text and (BUILD.search(path) and lists.VERB.search(text) or IAC.search(text)) else 1


def ordered(paths):
    """The paths, strongest first, then by kind and name."""
    return sorted(paths, key=lambda p: (-strength(p), kind(p), p))


def kinds(paths):
    """The kinds of the paths left unread, as words with their counts."""
    n = [sum(kind(p) == k for p in paths) for k in range(4)]
    return ', '.join('%d %s' % (c, KINDS[k]) for k, c in enumerate(n) if c)


def said(signs, n=3):
    """The strongest `n` signs by name, and the count of the rest ("and 126 more that only mention one", or how many of
    them run a deploying command)."""
    from .newhome import plain  # at the call: that module loads the kit's plan

    found = [s for s in signs if not s.startswith('not read')]
    rest = found[n:]
    runs = sum(strength(p) > 1 for p in rest)
    more = ' and %d more%s' % (
        len(rest),
        ', of which %d run a deploying command' % runs if runs else ' that only mention one',
    )
    lead = 'a document here describes a deploy done by hand: ' * bool(
        found and all(DOCUMENT.search(p) for p in found[:n])
    )
    return lead + ', '.join(plain(p) for p in found[:n]) + more * bool(rest)


def pushed(signs):
    """The strong signs that describe a build started outside GitHub: build specifications, and infrastructure code
    that defines a build trigger."""
    return [p for p in signs if strength(p) > 1 and (BUILD.search(p) or IAC.search(SEEN.get(p, '')))]


def filters(text, workflow):
    """The path filters of a workflow's push or pull request trigger and of a build trigger (`includedFiles`,
    `included_files`): a `paths` under `cache`, `artifacts` or `reports` is no filter, and a path that is absolute,
    outside the project or built by a variable is never a folder of it."""
    from .timed import indented  # at the call: that module loads the readers

    lines, out = text.splitlines(), []
    for i, line in enumerate(lines):
        m = FILTER.match(line)
        above = [x for x in lines[:i] if x.strip() and len(x) - len(x.lstrip()) < len(m.group(1))] if m else []
        if m and (
            m.group(2) != 'paths'
            or (workflow and above and re.match(r'\s*(?:push|pull_request(?:_target)?)\s*:', above[-1]))
        ):
            block = '\n'.join([m.group(3), *indented(lines, i + 1, len(m.group(1)))])
            out += [re.sub(r'\s+#.*$', '', x).strip(' -\'"') for x in re.split(r'[,\n\[\]]', block)]
    return [x for x in out if x and not x.startswith(('/', '~', '$', '!', '#')) and '..' not in x]


def folders(names, cap=6):
    """The folders that go live on a merge, from the path filters of those files (or workflows); '' when none says."""
    out = [x for p in names for x in filters(SEEN.get(p, ''), kind(p) == 0)]
    out = list(dict.fromkeys(x.split('*')[0].rstrip('/') or x for x in out))
    return ', '.join(out[:cap]) + ' and more' * (len(out) > cap)


def wiring(signs):
    """What the files show of a build that starts on a push outside GitHub, and which folders go live on a merge (from
    their path filters, and a workflow's); '' when no such file is a strong sign."""
    seen = pushed(signs)
    where = folders(seen + [p for p in signs if kind(p) == 0 and strength(p) > 1])
    said = 'The path filters say these folders go live on a merge: ' + where
    return (
        '%s. %s' % (', '.join(seen[:3]), said if where else 'Which folders go live on a merge could not be told')
        if seen
        else ''
    )
