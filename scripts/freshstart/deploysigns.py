"""freshstart.deploysigns: the files of a project that can put it live. `signs` lists the files that hold a sign, and
every place it could not read, as "not read: ..." (an answer that rests on a place not read is "not sure", never "no");
`digest` stands for those files and their number, so a change to one of them, or a file that no longer holds a sign, is
a new version of the owner's answer. What is built from parts (a verb in a variable, in split quotes or encoded) or
fetched at build time is not found: the scan lists places that may put the project live, and only the owner's typed
"no" stands for what it cannot read."""

import os
import re

from sfk import approvals, common, setupstops

VERB = re.compile(  # `deploy` has no look-ahead: `deploy-action`, `deploy_prod` and `deployment` are signs
    r'(?<![\w-])(?:deploy|publish(?![\w-])|(?:terraform|tofu|pulumi) apply|kubectl (?:set image|apply|rollout)'
    r'|helm (?:upgrade|install)|docker push|docker[ -]compose\s+up\b[^\n]*-d|twine upload'
    r'|ansible-playbook|gh release create|gh-pages|ssh\s+\S+\s+["\'][^"\'\n]*(?:restart|systemctl)'
    r'|curl\s[^\n]*(?:-X\s*|--request\s+)POST[^\n]*hook'
    r'|(?:aws|gcloud|wrangler|vercel|netlify|flyctl|firebase|serverless|cdk|rsync|scp|heroku|doctl|az)(?![\w-])'
    r'|git push\s+(?!origin\b)[a-z][\w.-]*\s+\S)',
    re.I,
)
FLOW = re.compile(  # in a workflow: an environment, a cloud token, a deploying action, another repository's workflow
    r'(?:^|[\s{,])(?:environment\s*:|id-token\s*:\s*write|permissions\s*:\s*write-all)'
    r'|^[ \t-]*uses\s*:\s*(?:\S*(?:deploy|pages|release)|[\w.-]+/[\w.-]+/\.github/workflows/)',
    re.I | re.M,
)
KUBE = re.compile(r'^kind:\s*(?:Deployment|StatefulSet|DaemonSet|CronJob|Ingress)\b', re.M)
NAMED = re.compile(  # a file of this name, or in a folder of this name, is a sign by its name, at any depth
    r'(?:^|/)(?:fly\.toml|vercel\.json|netlify\.toml|serverless\.ya?ml|wrangler\.toml|firebase\.json|cdk\.json'
    r'|app\.yaml|Procfile|Jenkinsfile|\.gitlab-ci\.ya?ml|Dockerfile[\w.-]*|(?:docker-)?compose[\w.-]*\.ya?ml|justfile'
    r'|Taskfile\.ya?ml|\.circleci/config\.ya?ml|azure-pipelines\.ya?ml|bitbucket-pipelines\.ya?ml'
    r'|cloudbuild[\w.-]*\.ya?ml|buildspec[\w.-]*\.ya?ml|appspec[\w.-]*\.ya?ml|\.travis\.ya?ml|render\.ya?ml|[^/]+\.tf'
    r'|Pulumi(?:\.[\w.-]+)?\.ya?ml|(?:sam|template)\.ya?ml|deploy[\w.-]*|\.github/workflows/[^/]*(?:deploy|release|publish|ship)[^/]*\.ya?ml)$'
    r'|(?:^|/)(?:deploy[\w.-]*|releases?)/',
    re.I,
)
CALLERS = re.compile(r'(?:^|/)(?:g?makefile|package\.json|justfile|taskfile\.ya?ml)$', re.I)  # name scripts they run
LOOSE = (  # what git can look for in one pass: a superset of what VERB, FLOW and KUBE then check
    r'deploy|publish|terraform|tofu|pulumi|kubectl|helm|docker|gcloud|wrangler|vercel|netlify|flyctl|firebase|serverless'
    r'|rsync|heroku|doctl|git push|environment|id-token|write-all|uses:|kind:|twine|ansible|gh release|gh-pages|ssh '
    r'|curl|(^|[^A-Za-z0-9_])(aws|az|cdk|scp)([^A-Za-z0-9_]|$)'  # POSIX only: a Mac reads `\b` as a letter
)
DOCS = (':(exclude)*.md', ':(exclude)*.txt', ':(exclude)*.rst')  # notes are not signs
KIT_FILES = (  # what the kit itself keeps in `.factory/`, tracked: not signs (any other file there is the project's)
    'config.json lessons.md notes.md page.json as-is.json scan-state.json dispositions.json planted.json '
    'side_waits.json practice-record.txt local-leak-terms.txt'
).split()
KIT_DIRS = ('state', 'infra', 'runs', 'agents')  # what the kit generates there is data (below): a script there is read
KIT_OWN = ('docs/plan/', 'docs/tasks/', 'docs/program/', 'plan/')  # the kit's own plan: no part of an answer's version
# (a script under `.factory/` and the files of a tool's folder stay in: only data the kit writes is left out, `_kit`)
KIT_DATA = ('.json', '.jsonl', '.md', '.txt', '.log')
RECORD = re.compile(
    r'(?:[0-9a-f]{64}\.json|\.new-.*|\.members-[0-9a-f]+\.json)'
)  # the approvals store's own files, if it sits in the project
# The settings that run code after a landing: the release's staging, production and rollback, and the infrastructure
# apply. Not signs: verify_cmd (checks a release, changes nothing), running_cmd (prints the running version), secret_cmd
# (prints a secret) and summary_cmd (sends a message); and a key the kit does not know, which nothing ever runs.
SETTING_SIGNS = ('production_cmd', 'staging_cmd', 'rollback_cmd', 'infra_apply_cmd')
# Entries about how OLD the read is or how the branch was found, not about what the project holds: they make an answer
# "not sure" but are no part of the version of the owner's typed answer, because the origin's real files were still read
# each time (the last fetch's copy for the first two; for the branch, only when it was found). Hashed, on the other
# hand, are the failed list and search and the files of the origin that were not read (`FAILED_READ`: no file of the
# origin was read, so no answer stands) and the address that was never confirmed (it comes with the files of the origin
# not read, and says why).
ABOUT_THE_READ = tuple(
    'not read: ' + x
    for x in ('the origin was last fetched', 'the origin could not be', 'the default branch of the origin')
)
FAILED_READ = (  # no file of the origin was read: a typed "no" is not believed, and is not recorded
    'not read: the search of the files',
    'not read: the list of files',
    'not read: the files of the origin',
)
UNREACHED = ('not read: the origin could not be',)  # the fetch or the ask failed: nothing is recorded over that view


def read_failed(found):
    """True when the scan carries a failed search or a failed list: a typed "no" is not believed over files not read."""
    return any(str(x).startswith(FAILED_READ) or ' more files were left' in str(x) for x in found)


TYPED = 'no, nothing goes live here'
VOUCH = 'I have checked: nothing here goes live'  # typed over a scan cut by its budget: the owner's own check


def cut_only(found):
    """True when the scan was cut by its budget and nothing else failed: the one read the owner may vouch for."""
    return any(' more files were left' in str(x) for x in found) and not any(
        str(x).startswith(FAILED_READ) for x in found
    )


MAX, LIMIT = 20000, 200000  # candidates read, characters of one file read


def _bytes(default):
    """The bytes one scan reads: `FACTORY_SCAN_BYTES` may only lower it (a cut scan refuses a typed "no")."""
    try:
        return max(0, min(default, int(os.environ.get('FACTORY_SCAN_BYTES') or default)))
    except ValueError:
        return default


BYTES = _bytes(64000000)  # bytes read in one scan


def signs(root, cfg=None, new=False):
    """The files that hold a deploy sign and the places not read (`freshstart/signscan.py`). `new` is the owner's own
    word that this is a new project, never a default or a setting."""
    from freshstart import signscan

    return signscan.signs(root, cfg, new)


def members(root, cfg=None):
    """{path: short hash of its text} of what stands for the owner's typed answer (`freshstart/signscan.py`)."""
    from freshstart import signscan

    return signscan.members(root, cfg)


def head(files, partly=False, tip=''):
    """The version of the owner's answer for these entries (`members`), and for a cut scan the commit it read."""
    from freshstart import signscan

    return signscan.head(files, partly, tip)


def read_tip(root):
    """The commit the last read of this folder was of ('' when it read the checkout)."""
    from freshstart import signscan

    return signscan.TIPS.get(str(root), '')


def digest(root, cfg=None):
    """The version of the owner's answer (`freshstart/signscan.py`)."""
    from freshstart import signscan

    return signscan.digest(root, cfg)


def record_deploy_no(cfg, root, who='', vouched=False):
    """The owner's typed "no, nothing goes live here", written marked, for the files as they are now. Set-up calls it
    after the owner typed the answer at a terminal; an agent's run refuses. `vouched`: the owner typed the vouch words
    in this run, over a scan cut by its budget: that is recorded as its own item, "partly read"."""
    common.refuse_inside_agent('deploy answer')
    vouched or common.owner_asks('say that nothing goes live here', TYPED)  # a terminal, and the owner's own words
    first = approvals.FIRST.get(str(root))  # a first set-up: the key is made here, for the words typed in this run
    store, _ = approvals.open_store(approvals.keyed(cfg, root) if first else cfg, root)
    if store is None:
        raise common.FactoryError('approval_store is not set: there is nowhere to write the record')
    owners = [str(o) for o in cfg.get('owners') or []]
    who = (who or (owners[0] if len(owners) == 1 else '')).strip().lower()
    if why := approvals.who_problem(who, cfg):
        raise common.FactoryError(why)
    via = 'practice' if approvals.strength(cfg) == 'practice' else 'local'
    from freshstart import repo, signscan

    signscan.keep_branch(root)  # doctor and the runner then read the branch that was read for this answer
    with signscan.fetching():  # the owner waits for a careful answer: what is read is as of now
        seen = signs(root, cfg)
        if read_failed(seen) and not (vouched and cut_only(seen)):  # a vouch covers a scan cut by its budget, no more
            raise common.FactoryError(repo.read_failed_words(seen))  # nothing is recorded over files not read
        if any(str(x).startswith(UNREACHED) for x in seen):
            raise common.FactoryError(repo.UNREACHED)  # nor over a view the kit knows is as of the last fetch
        files = members(root, cfg)
        partly = bool(vouched and cut_only(seen))  # the owner's own check over a scan cut by its budget
        version = head(files, partly, read_tip(root))
    item = setupstops.VOUCH_ITEM if partly else setupstops.DEPLOY_ITEM  # "partly read" is its own
    rec = {'item': item, 'version': version, 'value': 'approve', 'who': who}
    done = store.put(approvals.seal(store, dict(rec, at=common.fmt(common.now()), via=via)))
    setupstops.keep_members(store, files)  # what the version stands for, to tell later what changed
    if first is not None:  # in this run the answer stands as typed, held in memory: no record is read back before the
        first['typed'] = [item, version]  # settings are on main
    return done
