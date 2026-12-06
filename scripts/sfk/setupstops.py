"""What set-up, install and `init` stop on before they ask or write. Each function returns what is wrong, as data; the
words, and the refusal that carries them, are `freshstart/repo.py`."""

import hashlib
import json
import os
import re
import unicodedata
from itertools import combinations
from pathlib import Path

from freshstart import reposbelow
from freshstart.words import FRESH as say
from freshstart.words import NOT_ONE
from hostos import textio

from . import approvals, common
from .common import FactoryError, git

ORIGIN_KEYS = r'^(remote\.origin\.(url|pushurl)|url\.)'  # for `git config --get-regexp`: a POSIX expression
VOUCH_ITEM = 'settings/deploy-checked-partly-read'  # the owner's own check, over a scan cut by its budget
DEPLOY_ITEM = 'settings/deploy-answer'  # the owner's typed "no, nothing goes live here", kept under the owner's mark


def repo_stop(named, said, here):
    """The first two of the repository the settings name, the owner's typed answer and the folder's remote that
    differ, as (what, name, what, name); None when those that are given agree (case does not count)."""
    given = [(k, v) for k, v in (('settings', named), ('answer', said), ('folder', here)) if v]
    return next(((a, x, b, y) for (a, x), (b, y) in combinations(given, 2) if x.lower() != y.lower()), None)


def shallow(root):
    """True for a clone that holds only part of the history: its count of commits says nothing about the project's."""
    return common.run(['git', '-C', str(root), 'rev-parse', '--is-shallow-repository']).stdout.strip() == 'true'


def codeowners_login(typed, verified):
    """(the names CODEOWNERS may carry, the typed names it may not): only a login GitHub verified is written."""
    ok = {(v or '').lower() for v in verified}
    return [o for o in typed if o.lstrip('@').lower() in ok], [o for o in typed if o.lstrip('@').lower() not in ok]


KIT_FOLDERS = ('.factory', '.claude', '.codex', '.agents')  # what the kit and its tools write: not the project's


def folder_stop(root, home=None):
    """Why `root` is not the project's folder, else '': 'home' (the owner's home folder), 'kit' (the kit's own folder
    or an unpacked copy of it, marked by two files), 'bare' (a repository with no files to work in), 'below' (inside
    a repository, under its top), 'parent' (not a repository, and repositories stand in it), 'deep' (more than the
    look below it goes through), or, in a folder that is no repository, 'empty' (a new project), 'notes' (only notes
    or pages: not yet a project) or 'files' (an existing project with no git). A second clone is the project's own:
    it is known by its remote, which `repo_stop` compares."""
    root = Path(root).resolve()
    top = git(root, 'rev-parse', '--show-toplevel', check=False).stdout.strip()
    if root == Path(home or os.path.expanduser('~')).resolve():
        return 'home'
    if all((root / p).is_file() for p in ('scripts/factory.py', 'scripts/sfk/common.py')):
        return 'kit'
    if git(root, 'rev-parse', '--is-bare-repository', check=False).stdout.strip() == 'true':
        return 'bare'
    if top:
        return 'below' if Path(top).resolve() != root else ''
    kids = [d for d in root.glob('*') if d.name not in KIT_FOLDERS]  # the kit's own folders are not the project's files
    own = [  # in a tool's folder the kit writes only its skills: hooks, settings and the rest are the owner's files
        f
        for k in KIT_FOLDERS[1:]
        for f in (root / k).rglob('*')
        if f.is_file() and f.relative_to(root / k).parts[0] != 'skills'
    ]
    kids += own
    if any((d / '.git').exists() for d in kids if d.is_dir()):
        return 'parent'
    if (below := reposbelow.holds(root, KIT_FOLDERS)) is not False:  # found (True), or not looked through (None)
        return 'parent' if below else 'deep'
    return (
        'files'
        if any(d.suffix.lower() not in ('.md', '.txt', '.html', '.htm') for d in kids)
        else 'notes'
        if kids
        else 'empty'
    )


def not_a_project(root):
    """The sentence for a command run where no project is ('This is not a project: it is ...'), else ''."""
    why = NOT_ONE.get(folder_stop(root))
    return why and 'This is not a project: it is %s. Open the folder of the project you mean and run it there' % why


def deploy_no_recorded(cfg, root):
    """True when the owner's typed answer stands on record under the owner's mark for the files as they are now: its
    version is the digest of what the scan read, so a changed workflow or script voids it."""

    return stands(cfg, root, DEPLOY_ITEM)[0]


def recorded(cfg, root, item, version):
    """True when the owner's marked approval of `item` at exactly `version` stands (no other record is believed)."""
    if approvals.FIRST.get(str(root), {}).get('typed') == [item, version]:  # typed in this run, held in memory
        return True
    store, ledger = approvals.open_store(cfg, root)
    want = {item: {'version': version, 'values': ['approve']}}
    return store is not None and bool(approvals.read(store, ledger, cfg, want)[0])


def _beside(store, head):
    return Path(store.dir) / ('.members-%s.json' % head.split(':')[0][:32])


def keep_members(store, files):
    """Keep, beside the owner's records, the entries a typed answer was for (a hidden file the readers of records skip).
    The version of the answer is a hash of them, so a file that was edited is told by it and never believed."""
    from freshstart import deploysigns

    path = _beside(store, deploysigns.head(files))
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, json.dumps(files, sort_keys=True))


def kept_members(store, version):
    """The entries a typed answer at `version` was for, or None (kept by an earlier kit, lost, or edited)."""
    from freshstart import deploysigns

    try:
        files = json.loads(_beside(store, version).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    ok = isinstance(files, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in files.items())
    from freshstart import signscan

    partly, tip = signscan.parts(version)
    return files if ok and deploysigns.head(files, partly, tip) == version else None


def moved_since(root, then, now):
    """The paths that differ between two commits, or None when git cannot say (then nothing is taken as unchanged)."""
    if not then or not now:
        return None
    r = git(root, 'diff', '--name-only', '-z', then, now, check=False)
    return {p for p in r.stdout.split('\0') if p} if r.returncode == 0 else None


def stands(cfg, root, item):
    """(whether the owner's typed approval of `item` stands for the files as they are, the entries that were added or
    changed since): files that were removed since never void it, one that was added or changed does, and a read that
    failed never stands. Over a scan that was cut by its budget only an answer given over a cut scan stands (the
    owner's own check of the part not read, marked partly), and then what was added or changed is told by what git says
    moved since the commit that scan read: a file the budget now reaches, or no longer reaches, is not a change. An
    answer of an earlier kit (no entries kept) stands only for exactly the same files."""
    from freshstart import deploysigns, signscan

    seen = deploysigns.signs(root, cfg)
    cut = deploysigns.cut_only(seen)
    if deploysigns.read_failed(seen) and not cut:
        return False, []
    now, tip = deploysigns.members(root, cfg), deploysigns.read_tip(root)
    for partly in (True,) if cut else (False, True):
        if recorded(cfg, root, item, deploysigns.head(now, partly, tip if partly else '')):  # exactly these entries
            return True, []
    store, _ = approvals.open_store(cfg, root)
    changed = None
    for rec in sorted(approvals.records_of(store, cfg, item) if store else [], key=lambda r: r['at'], reverse=True):
        if rec['value'] != 'approve' or not recorded(cfg, root, item, rec['version']):
            continue
        partly, then = signscan.parts(rec['version'])
        if cut and not partly:
            continue  # a scan that did not read all of it is no ground for an answer given over a whole read
        files = kept_members(store, rec['version'])
        if files is None:
            continue
        moved = moved_since(root, then, tip) if cut else None
        here = signscan.LISTED.get(str(root), set())
        gone = {p for p, h in now.items() if files.get(p) != h and (moved is None or p in moved)}
        if (
            cut and moved
        ):  # a path that moved is read whatever the budget: one the scan did not reach may show a sign now
            gone |= set(signscan.shows_sign(root, sorted(moved - set(now)))) | {
                p for p in files if p in moved and p in here
            }
        if not cut:  # a file still there that no longer shows a sign (its verb hidden) is a change; over a cut read the
            gone |= {p for p in files if p not in now and p in here}  # budget may simply not reach it any more
        if not gone:
            return True, []
        changed = changed if changed is not None else sorted(gone)  # the newest answer's changes are the ones said
    return False, changed or []


CHANGED = 'what deploys here has changed since you answered: answer again'


def deploy_answered(cfg, root):
    """True when the owner's latest typed answer was given while some file held a sign (its version counts them)."""
    store, _ = approvals.open_store(cfg, root)
    last = sorted(approvals.records_of(store, cfg, DEPLOY_ITEM), key=lambda r: r['at']) if store else []
    return bool(last) and last[-1]['version'].split(':')[1:2] != ['0']


def deploy_unproven(cfg, root):
    """The files that hold a deploy sign when the settings say "no" and the scan, run again now, does not agree and
    no marked answer stands; [] when the answer is believed. The field that says who answered is not read."""
    from freshstart import deploysigns

    if cfg.get('deploy_goes_live') != 'no':
        return []
    if found := deploysigns.signs(root, cfg):
        held = deploy_no_recorded(cfg, root) and not deploysigns.read_failed(found)
        vouched = deploysigns.cut_only(found) and stands(cfg, root, VOUCH_ITEM)[0]
        store = approvals.open_store(cfg, root)[0] if deploysigns.cut_only(found) and not vouched else None
        if store and approvals.records_of(store, cfg, VOUCH_ITEM):
            return [CHANGED]  # a vouch was given and a file that deploys changed since: it is typed again
        return [] if held or vouched else found
    gone = deploy_answered(cfg, root) and not deploy_no_recorded(cfg, root)  # files only removed void nothing
    return [CHANGED] if gone else []


def may_go_live(cfg, root):
    """True when a merge may put the project live: the answer is yes or not sure, or none is given and the scan finds
    signs (a "no" that is believed is not asked here: `deploy_unproven` holds it)."""
    from freshstart import deploysigns

    said = cfg.get('deploy_goes_live')
    return said in ('yes', 'unsure') or (not said and bool(deploysigns.signs(root, cfg)))


def tool_of(name):
    """The tool a family name stands for ('claude' or 'codex'), by the name's start once it is plain: width forms
    folded, case folded, zero-width and other format characters left out. '' when it is not known."""
    from chatstart import family

    plain = ''.join(
        c for c in unicodedata.normalize('NFKC', str(name or '')).casefold() if unicodedata.category(c) != 'Cf'
    )
    return next((tool for start, tool in family.TOOL_PREFIXES if re.match(start + '(?![a-z])', plain.strip())), '')


def family_check(plan_family, judge_family, allowed=False):
    """None, or the refusal: the plan's critique and check go to the other family, unless the owner allowed one family
    on both sides (`allowed`). Where it is not allowed, a family that is not known on either side is a refusal too."""
    from chatstart import family

    a, b = tool_of(plan_family), tool_of(judge_family)
    if allowed or (a and b and a != b):
        return None
    if not (a and b):
        return (
            'the tool that wrote the plan (%r) or the one that would judge it (%r) is not known, and two families are '
            'required: %s' % (plan_family, judge_family, family.REMEDY)
        )
    return (
        'the plan was written by %s and its critique and check would be run by %s too: use the other family, or '
        'allow one family on both sides' % (a, a)
    )


def plan_check_stop(cfg, judge_family):
    """The refusal of a plan check by the family that wrote the plan, or None: the one place that says what
    `require_two_families` allows (the runner, the guard of a job and the page all ask it)."""
    return family_check(cfg.get('chat_family'), judge_family, not cfg.get('require_two_families'))


FRESH_YES = 'settings/fresh-yes-'  # the owner's one yes for one plan of a fresh start: this and the plan's name


def plan_key(plan):
    """(the item, the version the record carries, the name the owner types) of one exact plan: the source and its
    commit, the new folder and repository's name, and what is left out and which hosted workflows are kept (sorted).
    Any of them changed is another plan. The item names it; the typed name carries a digest of the last two."""
    more = [sorted(plan.get(k) or []) for k in ('leave_out', 'keep_workflows')]
    dig = hashlib.sha256(json.dumps(more).encode()).hexdigest()[:8]
    name = '%s %s %s %s' % (str(plan['commit'])[:12], Path(plan['folder']).name, plan['repo'], dig)
    text = json.dumps([plan['source'], plan['commit'], str(Path(plan['folder']).resolve()), plan['repo']] + more)
    return FRESH_YES + re.sub(r'[^A-Za-z0-9.-]+', '_', name), hashlib.sha256(text.encode()).hexdigest(), name


def record_fresh_yes(cfg, root, plan, who=''):
    """The fresh start's yes: the owner's command (a terminal, the typed name of the plan, the keyed mark)."""
    from . import answers

    item, version, name = plan_key(plan)
    common.owner_asks('go on with this plan', name)
    return answers.record(cfg, root, item, version, who)


def fresh_yes(cfg, root, plan):
    """True only when the owner's marked yes stands for exactly this plan (no other route: not a record by hand)."""
    return recorded(cfg, root, *plan_key(plan)[:2])


REPO_NAME = re.compile(r'[a-z0-9][a-z0-9-]*/(?!\.+$)(?!.*\.\.)[a-z0-9_.][a-z0-9_.-]*(?<!\.)(?<!\.git)', re.I)


def made_by(home, plan):
    """True when `home` is the folder this plan's take-over made: its state record names this source, commit and folder,
    and the made-by token in its git folder is the one the record holds."""
    from freshstart import newhome

    rec, why = newhome.record(home)
    try:
        token = (Path(home) / '.git' / newhome.MADE).read_text(encoding='utf-8')
    except OSError:
        return False
    same = (rec.get('source'), rec.get('commit'), rec.get('home')) == (
        str(Path(plan['source']).resolve()),  # the record holds resolved paths: a link name is the same folder
        plan['commit'],
        str(Path(home).resolve()),
    )
    return not why and same and bool(token) and token == rec.get('token')


def genuine(home, rec):
    """'' when a state record is the kit's own: the made-by token is the record's and the folder holds the one commit
    the making made (its message names the source commit); else why not. A record is a file anyone can write."""
    from freshstart import newhome

    try:
        token = (Path(home) / '.git' / newhome.MADE).read_text(encoding='utf-8')
        one = newhome.git(home, 'rev-list', '--count', 'HEAD').strip() == '1'
        said = newhome.git(home, 'log', '-1', '--format=%s').strip()
    except (OSError, FactoryError):
        return 'it holds no made-by token or no commit'
    commit = rec.get('commit')
    full = isinstance(commit, str) and bool(re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', commit))  # a whole commit id
    named = full and said == newhome.MESSAGE % commit  # the very message the making writes
    ok = token and token == rec.get('token') and one and named and rec.get('source')
    return '' if ok else 'it is not the folder the making made'


def matches(home, plan):
    """(True, '') when the HEAD of `home` is exactly the copy `plan` describes, else (False, why): recomputed from the
    source repository and the plan each time, never from the state record or the made-by token, which one process can
    write. It holds one commit whose tree is the source commit's with the plan's paths, links, secret-shaped files and
    hosted workflows left out as the plan says."""
    from freshstart import newhome

    # Read fresh at each call, never held through the push: a process that rewrites the home in the moment between this
    # check and the push is not caught here. The one-commit check counts HEAD's commits only, and the push sends HEAD.
    try:
        source = Path(plan['source']).resolve()
        sha = newhome.git(source, 'rev-parse', '--verify', '--quiet', '%s^{commit}' % plan['commit']).strip()
        kept = newhome.staged(source, sha, plan.get('leave_out') or (), plan.get('keep_workflows') or ())[0]
        if Path(newhome.git(home, 'rev-parse', '--show-toplevel').strip()).resolve() != Path(home).resolve():
            return False, 'the folder is not a git repository of its own'
        gitdir = Path(newhome.git(home, 'rev-parse', '--absolute-git-dir').strip())
        if (
            (gitdir / 'info' / 'grafts').exists()
            or (gitdir / 'shallow').exists()
            or newhome.git(home, 'for-each-ref', 'refs/replace')
        ):
            return (
                False,
                "the new folder's git folder holds a grafts, shallow or replace record that hides what its history is",
            )
        if newhome.git(home, 'rev-list', '--count', 'HEAD').strip() != '1':
            return False, 'the new folder holds more than the one commit'
        got = newhome.tree(home, 'HEAD')
        off = sorted(p for p in set(got) | set(kept) if got.get(p, ('',))[:2] != kept.get(p, ('',))[:2])
        if off:
            return False, 'not the copy of the plan: %d file(s) differ, first %s' % (len(off), newhome.plain(off[0]))
    except (FactoryError, OSError, KeyError, TypeError, ValueError, AttributeError) as e:
        return False, 'the new folder could not be checked against the plan: %s' % newhome.plain(e)
    return True, ''


def fresh_targets(plan, root, gh, public=False, made=False):
    """None when the targets are fit; else a FactoryError: a real name, PRIVATE only, a new folder outside the old
    project that is empty (`made`: a folder this plan's steps made, its own git top level) and a name nobody has."""
    from freshstart import homeconfig

    name, folder, old = plan['repo'], Path(plan['folder']).resolve(), Path(root).resolve()
    if not REPO_NAME.fullmatch(name):
        raise FactoryError(say['name'] % name)
    if public:
        raise FactoryError(say['public'])
    if folder == old or old in folder.parents:
        raise FactoryError(say['inside'])
    m = made and ((made_by(folder, plan) and matches(folder, plan)) or (False, 'its token or record'))
    if made and m != (True, ''):  # the copy is recomputed, never believed from a record or a token
        raise FactoryError(say['not_mine'] % (folder, m[1]))
    if made and (bad := homeconfig.odd(folder)):  # the project's own commands ran there: nothing may steer git
        raise FactoryError(say['config'] % bad)
    if not made and (why := folder_stop(folder) if folder.exists() else 'empty') != 'empty':
        raise FactoryError(say['folder'] % ('empty', why))
    if not made and gh.repo_named(name):
        raise FactoryError(say['taken'] % name)


def remote_url(repo):
    return 'https://github.com/%s.git' % repo


def fresh_gate(cfg, root, plan, gh, public=False):
    """What both outward functions check for themselves: the owner's yes for this exact plan, and the targets (the new
    home this plan's own, outside the old project, a real private name)."""
    if not fresh_yes(cfg, root, plan):
        raise FactoryError(say['no_yes'])
    fresh_targets(plan, root, gh, public, made=True)


def fresh_repo(cfg, root, plan, gh, public=False):
    """The one place the new private repository is made."""
    fresh_gate(cfg, root, plan, gh, public)
    got = gh.repo_named(plan['repo'])  # made before a kill wrote the record: private and empty, go on to the push
    if got and not (got.get('private') is True and gh.repo_empty(plan['repo'])):
        raise FactoryError(say['taken'] % plan['repo'])
    return got or gh.create_private_repo(plan['repo'])


def pushed_note(cfg, root, key):
    """The note a push leaves: a hidden file in the owner's records place, never in the old project's folder."""
    return approvals.open_store(cfg, root)[0].dir / ('.pushed-' + key)


def fresh_push(cfg, root, plan, gh):
    """The one push of the new home, to the repository made for this plan (there and private), to its address itself:
    neither origin's fetch address nor its push address nor a rewrite rule may send it elsewhere."""
    home, want = plan['folder'], remote_url(plan['repo'])
    fresh_gate(cfg, root, plan, gh)
    if (gh.repo_named(plan['repo']) or {}).get('private') is not True:
        raise FactoryError(say['private'] % plan['repo'])
    got = git(home, 'config', '--get-regexp', ORIGIN_KEYS, check=False).stdout.splitlines()
    if bad := [x for x in got if not (x.startswith('remote.') and x.split()[1:] == [want])]:
        raise FactoryError(say['origin'] % (bad[0].split()[0], want))
    got or git(home, 'remote', 'add', 'origin', want)
    r = git(home, 'push', want, 'HEAD:refs/heads/%s' % cfg.get('main', 'main'), check=False)
    if r.returncode:
        raise FactoryError(say['push'] % ((r.stderr or r.stdout).strip()[:200], plan['repo']))
    done = pushed_note(cfg, root, plan_key(plan)[1])  # the page stops listing this plan's yes
    done.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(done, want)
