"""Prompts and launching: each role runs its model's command headless, with the prompt on stdin and the GitHub token
of the account it acts as. The runner never trusts what an agent prints; it reads GitHub afterwards."""

import json
import os
import shutil
import sys
import time
from pathlib import Path

import agentguard.codeok
import freshstart.gitlink
import freshstart.hiding
import freshstart.hookless
import freshstart.runsigns
import freshstart.sparse
from freshstart import codexhook, deploysigns, timing
from hostos import shell, textio
from management import hookcanary

from . import adapters, answers, common, flow, leaks, records, sandbox, servers, setupstops
from .common import (
    CHECK_ROLES,
    JOB_OF_ROLE,
    LEVELS,
    ROLES,
    FactoryError,
    clean_env,
    config_problems,
    fmt,
    git,
    halt_file,
    now,
    run,
    side_of,
)
from .services import secret_names

REVIEW_ROLES = ('reviewer', 'reviewer2', 'spec_reviewer', 'spec_reviewer2') + CHECK_ROLES
LESSONS_FILE = '.factory/lessons.md'
LESSONS_SECTION = {'spec_writer': 'Spec', 'builder': 'Build', **{r: 'Review' for r in REVIEW_ROLES}}
# role -> the flow skills (skills/flow/<name>.md) its prompt carries; every role has at least one. A re-cut writes a
# narrower spec, so it reads the spec skill. Every dispatched role also reads EVERY_JOB: the skills that say "every
# job" (they are short). `owner` is not among them: it is for the side that talks to the owner, the planning chat.
EVERY_JOB = ('evidence', 'small', 'memory', 'inbox')
ROLE_SKILLS = {
    role: (own,) + EVERY_JOB
    for role, own in {
        'spec_writer': 'spec',
        'recut': 'spec',
        'builder': 'build',
        'readback': 'readback',
        'spec_checker': 'spec-check',
        'build_checker': 'build-check',
        'plan_checker': 'plan-check',
        'sorter': 'sort',
        'spec_reviewer': 'spec-approve',
        'spec_reviewer2': 'spec-approve',
        'reviewer': 'review',
        'reviewer2': 'review',
    }.items()
}
SKILLS_DIR = 'skills/flow'


def lessons(root, cfg, role):
    """The project's lessons for `role`: its one section of .factory/lessons.md as it is on main (never the working
    tree, so a change cannot edit its own judge), at most `lessons_max_lines` lines. A missing file or section is ''."""
    heading = '## ' + LESSONS_SECTION.get(role, '?')
    r = git(root, 'show', 'refs/remotes/origin/%s:%s' % (cfg['main'], LESSONS_FILE), check=False)
    if r.returncode != 0:
        return ''
    out, inside, fence = [], False, False
    for line in r.stdout.splitlines():
        if line.lstrip().startswith(('```', '~~~')):
            fence = not fence
        if not fence and line.startswith('## '):
            inside = line.strip().lower() == heading.lower()
        elif inside:
            out.append(line)
    lines = '\n'.join(out).strip().splitlines()
    most = cfg['lessons_max_lines']
    text = '\n'.join(lines[:most])
    if len(lines) > most:
        text += '\n(cut at %d lines: the rest was not read)' % most
    return text


def skills(root, cfg, role):
    """The flow skills for `role`, as they are on main (never the working tree or a branch, so a change cannot edit
    what its own agent reads). A project whose main has no copy, or no readable main, gets the kit's own, which is
    trusted."""
    out = []
    for stem in ROLE_SKILLS.get(role, ()):
        rel = '%s/%s.md' % (SKILLS_DIR, stem)
        r = git(root, 'show', 'refs/remotes/origin/%s:%s' % (cfg['main'], rel), check=False)
        text = r.stdout if r.returncode == 0 else (KIT / rel).read_text(encoding='utf-8')
        out.append(text.replace('$KIT', '$FACTORY_KIT').strip())  # the variable the launch sets, never a file
    return '\n\n'.join(out)


def map_section(root, cfg, role, issue):
    """The code map's slice for this task (`prompting.mapslice.section`), for the roles that write or check a spec
    and write code; else ''."""
    if role not in ('spec_writer', 'recut', 'builder', 'spec_checker'):
        return ''
    from prompting import mapslice

    if ROLES[role][1] != 'builder':  # a role of a reviewer account judges: the code alone, never a model's orientation
        cfg = dict(cfg, analysis='off')
    return mapslice.section(root, cfg, flow.task_id(issue['number']), issue.get('body'), cfg['map_prompt_lines'])


def stale_section(root, cfg, role, issue):
    """What changed on main since the task's spec was written (`staleness.note`), for its builder; else ''."""
    from planning import staleness

    return staleness.note_for(root, cfg, flow.task_id(issue['number'])) if role == 'builder' else ''


def prompt(
    role,
    cfg,
    issue,
    f,
    feedback='',
    evidence=None,
    untrusted=None,
    lessons='',
    skills='',
    mapsec='',
    codenotes='',
    stale='',
    family=None,
):
    """The role's prompt: `prompting.build.text` builds it (see there for the parts), and the one refusal stays here:
    whatever put the hidden checks folder in it (a skill, a lesson, a card, a retry), an agent never sees it."""
    from prompting import build

    text = build.text(
        role, cfg, issue, f, feedback, evidence, untrusted, lessons, skills, mapsec, codenotes, stale, family
    )
    hidden = str(cfg.get('hidden_checks_dir') or '')
    if hidden and hidden in text:
        raise FactoryError('the prompt of the %s names the hidden checks folder: it is never shown to an agent' % role)
    return text


UNTRUSTED_FENCE = '````'


def fenced(obj, **dump):
    """`obj` as JSON inside the fence of untrusted data. Every string is escaped onto one line, and a backtick, which
    only occurs inside a JSON string, is written \\u0060 (the JSON stays exact), so no string can close the fence, start
    a heading or pose as the runner's words."""
    body = json.dumps(obj, indent=1, ensure_ascii=True, **dump).replace('`', '\\u0060')
    return '%sjson\n%s\n%s' % (UNTRUSTED_FENCE, body, UNTRUSTED_FENCE)


WORK = '.factory/work'  # where the agents' working copies are made


def worktree(root, cfg, br, paths=None, full=False):
    """A clean worktree on branch `br` (task/<id> or task/<id>.s), created from main the first time. On a very large
    project it holds the task's `paths` and what a build needs beside them, not all the project (`sparse.area`; the
    setting "agent_area" and the task's `full_area` give the whole)."""
    path = Path(root) / WORK / br.replace('/', '-')
    git(root, 'fetch', '-q', 'origin')
    has_remote = git(root, 'rev-parse', '-q', '--verify', 'refs/remotes/origin/' + br, check=False).returncode == 0
    start = 'refs/remotes/origin/' + (br if has_remote else cfg['main'])
    only = freshstart.sparse.area(root, cfg, start, git, 'builder', paths, path.parent, full)
    if not path.exists():
        git(root, 'worktree', 'prune')
        freshstart.hiding.make(root, cfg, path, start, git, br, only, "the builder's area")  # hidden files left out
    else:
        if has_remote:
            git(path, 'checkout', '-q', br)
            git(path, 'reset', '-q', '--hard', start)
        freshstart.hiding.retarget(root, cfg, path, start, git, only, "the builder's area")  # the mode may have changed
    freshstart.sparse.note(path, only)
    return path


def review_worktree(root, cfg, pr, head, role='reviewer', paths=None, full=False):
    """A clean, detached worktree at the PR's head for a reviewer: it reads and runs the code under review, never
    the live checkout the runner works from, and nothing it leaves behind reaches the next review. The plan checker's
    holds the plan's files alone, a sparse review area the task's paths and the files the change touches; both are made
    again for each head, and the plan checker's is removed when its run ends (`drop`)."""
    path = Path(root) / WORK / ('review-%d' % pr)
    git(root, 'fetch', '-q', 'origin')
    if git(root, 'cat-file', '-e', head + '^{commit}', check=False).returncode != 0:
        git(root, 'fetch', '-q', 'origin', 'refs/pull/%d/head' % pr)  # a head on a fork, or on a deleted branch
    changed = git(root, 'diff', '--name-only', '-z', 'refs/remotes/origin/' + cfg['main'] + '...' + head, check=False)
    only = freshstart.sparse.area(root, cfg, head, git, role, paths, path.parent, full, changed.stdout.split('\0')[:-1])
    what = "the plan checker's area" if role == 'plan_checker' else "the reviewer's area"
    if not path.exists():
        git(root, 'worktree', 'prune')
        freshstart.hiding.make(root, cfg, path, head, git, None, only, what)
    else:  # the disk is asked first: a refused switch leaves the area, and its note, as they were
        freshstart.hiding.retarget(root, cfg, path, head, git, only, what)  # a part for this head's files, or the whole
        git(path, 'checkout', '-q', '-f', '--detach', head)
        git(path, 'clean', '-q', '-fdx')
    freshstart.sparse.note(path, only)
    return path


def drop(root, path):
    """Removes a work area made for one run (git's record of it, and the folder)."""
    git(root, 'worktree', 'remove', '--force', str(path), check=False)
    shutil.rmtree(str(path), ignore_errors=True)
    git(root, 'worktree', 'prune', check=False)


def part_note(path):
    """The line a work area that is only a part of the project carries, for the end of an agent's prompt ('' for the
    whole project)."""
    note = Path(path) / freshstart.sparse.NOTE
    return '\n\n' + note.read_text(encoding='utf-8').strip() if note.is_file() else ''


HOOKS = Path(__file__).resolve().parent.parent / 'hooks'
KIT = HOOKS.parent.parent
PRETOOL = HOOKS / 'pretool'


def level_for(cfg, role, risky=False):
    """The level a run of this role is given (what its job names, one up once an attempt failed, only if the probe found
    it working for the tool), or '' for the tool's own model; the other family's run has none."""
    job = 'risky_builder' if role == 'builder' and risky else JOB_OF_ROLE.get(role)
    entry = (cfg.get('jobs') or {}).get(job) or {}
    m = cfg['models'][side_of(cfg, role, risky)]
    found = (cfg.get('_levels') or {}).get(os.path.basename(str((m.get('command') or [''])[0])), {})
    tier = entry.get('tier')
    if cfg.get('_other_family') or entry.get('model') or tier not in found:
        return ''
    above = [t for t in LEVELS if t in found and LEVELS.index(t) > LEVELS.index(tier)]
    return above[0] if above and cfg.get('_tried') else tier  # one level up, in this tool, once an attempt failed


def model_for(cfg, role, risky=False):
    """The `models` entry a role runs on, with the model its job names (or its level's name): a risky task is built by
    the risky builder. The other family, at the end of the ladder, runs its own tool's default model."""
    job = 'risky_builder' if role == 'builder' and risky else JOB_OF_ROLE.get(role)
    entry = (cfg.get('jobs') or {}).get(job) or {}
    m = dict(cfg['models'][side_of(cfg, role, risky)])
    if entry.get('model') and not cfg.get('_other_family'):
        m['model'] = entry['model']
    elif level := level_for(cfg, role, risky):
        m['model'] = cfg['_levels'][os.path.basename(str(m['command'][0]))][level]
    return m


def other_family_cfg(cfg, role, handed=False):
    """`cfg` with the role's model side swapped for the other family's (cfg['other_family']): the same job, the same
    account and prompt, run by the other model. Used once per card, at the end of the ladder; and when the owner
    hands a card over (`handed`), a swap the settings would refuse is refused in words."""
    side = side_of(cfg, role)
    other = (cfg.get('other_family') or {}).get(side)
    if other not in cfg['models'] or other == side:
        raise FactoryError('other_family must name the other entry of models for %s (got %r)' % (side, other))
    swapped = dict(cfg, models=dict(cfg['models'], **{side: cfg['models'][other]}), _other_family=True)
    if handed and (new := [p for p in config_problems(swapped) if p not in config_problems(cfg)]):
        raise FactoryError('the other family cannot take this card: %s' % new[0])
    return swapped


GITHUB_SIGN_IN_PLACES = (
    '.config/gh/hosts.yml',
    '.git-credentials',
    '.netrc',
    '.ssh/id_rsa',
    '.ssh/id_ed25519',
    '.ssh/id_ecdsa',
)
GITHUB_SIGN_IN = ('hosts.yml', '.git-credentials', '.netrc', 'credentials', 'id_rsa', 'id_ed25519', 'id_ecdsa')


def agent_home(run_dir):
    """A home folder of this run's own, under its run folder and with nothing of the owner's home in it: no GitHub
    sign-in, git credential or key, and none of a model tool's folder (its settings, hooks and remembered rules). The
    run's tool folder, holding its one tool's sign-in, is made by `sandbox.own_signin`; the GitHub config folder is
    empty and the role's token comes in the environment."""
    home = Path(run_dir) / 'home'
    (home / '.config' / 'gh').mkdir(parents=True, exist_ok=True)
    return home


def role_env(cfg, role, home=None):
    side, account = ROLES[role]
    # from an allowlist, never the runner's whole environment: no other role's token can reach this agent
    secrets = secret_names(cfg)  # a service's secret name never reaches an agent, even if listed in agent_env
    env = clean_env(
        [
            k
            for k in cfg.get('agent_env', [])
            if not str(k).startswith('FACTORY_') and not common.secret_like(k) and k not in secrets
        ]
    )  # no tool's folder variable of the owner's: the run's own is set by `launch`
    var = cfg['tokens'].get(account)
    tok = os.environ.get(var or '')
    if not tok:
        raise FactoryError('%s is not set: the %s cannot act as %s' % (var, role, cfg['accounts'][account]))
    env['GH_TOKEN'] = tok
    # git pushes through gh with the same token, so commits land as the role's account
    # and the kit's pre-push hook refuses any push to main or outside task/<id>
    env.update(
        GIT_CONFIG_COUNT='2',
        GIT_CONFIG_KEY_0='credential.helper',
        GIT_CONFIG_VALUE_0='!gh auth git-credential',
        GIT_CONFIG_KEY_1='core.hooksPath',
        GIT_CONFIG_VALUE_1=str(HOOKS),
        FACTORY_MAIN=cfg['main'],
        FACTORY_AGENT_RUN=role,  # the owner's commands refuse while this is set; the hook refuses any command naming it
    )
    common.git_settings(env, *common.AGENT_GIT)  # no repacking or maintenance started in the background by its git
    # commits carry the role's account, never the identity in the machine's git config (a person's name or email)
    login = cfg['accounts'][account]
    email = (cfg.get('commit_emails') or {}).get(account) or '%s@users.noreply.github.com' % login
    env.update(GIT_AUTHOR_NAME=login, GIT_COMMITTER_NAME=login, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)
    if home is not None:  # set last, so nothing listed in agent_env can point an agent back at the owner's folders
        env.update(
            HOME=str(home),
            XDG_CONFIG_HOME=str(Path(home) / '.config'),
            GH_CONFIG_DIR=str(Path(home) / '.config' / 'gh'),
            GIT_CONFIG_NOSYSTEM='1',
        )
    return env


def sign_in_leaks(cfg, role):
    """What an agent of this role could read that signs in as someone else: a GitHub sign-in file or a secret in its
    home, a sign-in of a tool it does not run in its tool folder, or another role's token in its environment."""
    import tempfile

    out = []
    with tempfile.TemporaryDirectory() as tmp:
        try:
            home = agent_home(tmp)
            env = role_env(cfg, role, home)
        except FactoryError:
            return out  # a missing token is reported on its own
        env.update(sandbox.own_signin(cfg, role, Path(tmp)))
        foreign = {t.signin_file for t in adapters.RUNTIMES.values()} - {sandbox.tool_of(cfg, role).signin_file}
        for base, _dirs, files in os.walk(tmp):
            for f in files:
                p = os.path.join(base, f)
                if (
                    f in GITHUB_SIGN_IN
                    or f in foreign
                    or (
                        Path(p).is_relative_to(home)
                        and os.path.getsize(p) < 65536
                        and leaks.scan_text(Path(p).read_text(errors='replace', encoding='utf-8'), (), 'builtin')
                    )
                ):
                    out.append('~/' + os.path.relpath(p, tmp))
    others = {
        os.environ.get(var or '')
        for acc, var in cfg['tokens'].items()
        if acc != ROLES[role][1] and os.environ.get(var or '')
    }
    out += ['the environment variable %s' % k for k, v in env.items() if v in others]
    return out


GUARDED = HOOKS / 'guarded.py'  # the hook runs behind it: only the guard's own answer is passed on (see its top)


def hook_args(rt):
    """The flag that wires the guard's hook into a tool whose hook is set by a flag of its command (the one place it is
    built: a launch with the relay and one without it both use it)."""
    return ['--settings', json.dumps(hook_settings())] if rt.hook_via == 'settings' else []


def hook_settings():
    """Claude Code settings that send every tool call through the kit's pre-tool hook. They are passed on
    the command line with --settings, so nothing in the agent's worktree can remove them. The hook starts isolated
    (`-I`: no site code, user site, PYTHONPATH or startup file of the agent's, no working folder on its path), behind
    `guarded.py`, itself behind a shell line that makes every launch failure a refusal (exit 2)."""
    cmd = shell.guarded([sys.executable or 'python3', '-I', GUARDED, PRETOOL])
    hook = {'type': 'command', 'command': cmd, 'timeout': timing.TOOL_TIMEOUT}  # the guard answers before it
    return {'hooks': {'PreToolUse': [{'matcher': '*', 'hooks': [hook]}]}}


def project_of(cwd):
    """The runner's root for an agent working in `cwd`: every agent worktree is `<root>/.factory/work/<name>`, so
    the root is the folder above that; any other cwd is its own git checkout's top level, else cwd itself.

    Not git's common dir: the runner's root may itself be a linked worktree of the project, and then the common dir
    names the main checkout. Agents would read the halt marker, write records and guard `.factory/` there, while the
    runner and `factory halt` use its own root, so a halt would stop no agent."""
    # the path as given first: when `<root>/.factory/work` is a link to another disk, only the unresolved path still
    # names the root; then the resolved one, for a cwd given through a link to the worktree
    for p in (Path(os.path.abspath(cwd)), Path(cwd).resolve()):
        for a in (p, *p.parents):
            if a.name == 'work' and a.parent.name == '.factory':
                return a.parent.parent
    if (Path(cwd) / '.factory' / 'runs').is_dir():  # a role the runner starts in its own root, which may sit below
        return Path(os.path.abspath(cwd))  # its checkout's top level
    r = run(['git', '-C', str(cwd), 'rev-parse', '--path-format=absolute', '--show-toplevel'])
    if r.returncode == 0 and r.stdout.strip():
        return Path(r.stdout.strip())
    return Path(cwd)


def run_dir_for(log_dir, role):
    base = Path(log_dir) / ('%s-%s' % (fmt(now()).replace(':', ''), role))
    path, k = base, 1
    while path.exists():
        k += 1
        path = Path('%s-%d' % (base, k))
    path.mkdir(parents=True)
    return path


def task_scope(cfg, role, cwd, root):
    """The scope the hook enforces for a committing role, read from the worktree's branch and the task's manifest
    on main (never the worktree copy, which the agent can edit): its paths, kind and the one branch it may push."""
    if role not in ('builder', 'spec_writer', 'recut'):
        return {}
    r = run(['git', '-C', str(cwd), 'rev-parse', '--abbrev-ref', 'HEAD'])
    br = r.stdout.strip() if r.returncode == 0 else ''
    if not br.startswith('task/'):
        return {}
    out = {'branch': br}
    if role in ('spec_writer', 'recut'):  # a spec or re-cut task writes its manifest, contract and acceptance tests
        return dict(out, kind='spec', paths=['docs/tasks/%s/**' % br[5:-2]] + list(cfg.get('acceptance_paths') or []))
    raw = run(
        ['git', '-C', str(root), 'show', '%s:docs/tasks/%s/task.json' % ('refs/remotes/origin/' + cfg['main'], br[5:])]
    )
    try:
        m = json.loads(raw.stdout) if raw.returncode == 0 else {}
    except ValueError:
        m = {}
    paths = m.get('paths') if isinstance(m, dict) else None
    paths = [p for p in paths if isinstance(p, str) and p] if isinstance(paths, list) else []
    if not paths and not os.environ.get('FACTORY_TASK_PATHS'):
        # an unreadable manifest must not mean "anywhere": the launch fails and the runner counts it
        raise FactoryError('no paths for task %s in docs/tasks/%s/task.json on %s' % (br[5:], br[5:], cfg['main']))
    if paths:
        out['paths'] = paths
    out['scripts'] = freshstart.runsigns.plan_scripts(m)  # the package scripts the task's plan names
    if isinstance(m, dict) and m.get('kind') in ('behaviour', 'fix', 'spec', 'interface'):
        out['kind'] = m['kind']
    if isinstance(m, dict) and m.get('risk'):
        out['risky'] = True  # the risky builder builds it
    return out


def safety_env(cfg, role, cwd, root, run_dir, task=None):
    """What the pre-tool hook needs to judge this agent's calls: who it is, where it may write, where its block
    counter and the team halt marker live. None of it is secret; the hook reads it from the runtime's environment."""
    env = {
        'FACTORY_ROLE': role,
        'FACTORY_FAMILY': flow.family(cfg, role),  # the family launched: the hook holds a review's first line to it
        'FACTORY_WORKTREE': str(cwd),
        'FACTORY_GITLINK': freshstart.gitlink.record(cwd),  # the work area's link to the repository, as made
        'FACTORY_ROOT': str(root),
        'FACTORY_RUN_DIR': str(run_dir),
        'FACTORY_HALT_FILE': str(halt_file(root)),
        'FACTORY_KIT': str(KIT),
        'FACTORY_APPROVAL_DIR': str(Path(root) / cfg['approval_store']) if cfg.get('approval_store') else '',
        'FACTORY_RECORDS_DIR': str(records.records_dir(cfg, root)),  # refused to every agent, wherever it is
        'FACTORY_AGENT_DENY': '\n'.join(cfg.get('agent_deny') or []),  # the project's own commands an agent may not run
        # what holds a deploy verb: in a file of the run's folder, as the hidden list is (it grows with the project)
        'FACTORY_DEPLOY_NAMES_FILE': freshstart.hiding.write(
            run_dir, freshstart.runsigns.named_why(root, cfg), 'verb-names.txt'
        ),
    }
    if task is None:
        task = task_scope(cfg, role, cwd, root)
    env.update(freshstart.gitlink.pin(cwd))  # every git it starts reads its own work area, not the `.git` file
    by_name, by_path = freshstart.runsigns.refused_by_name(root, cfg, (task or {}).get('scripts') or ())
    env['FACTORY_SCRIPTS_NO'] = '\n'.join(by_name)
    env['FACTORY_FILES_NO'] = '\n'.join(by_path)
    env['FACTORY_OWNER_HOME'] = agentguard.codeok.owner_home()
    env['FACTORY_CODE_GUARD'] = '\n'.join(cfg.get('agent_code_guard') or [])
    env['FACTORY_DECLARED'] = '\n'.join(agentguard.codeok.declared_commands(cfg))
    if started := servers.starts(root, cfg):  # an agent never starts a server: the hook refuses these commands
        env['FACTORY_SERVER_STARTS'] = '\n'.join(started)
    vals = {
        'FACTORY_TASK_PATHS': task.get('paths'),
        'FACTORY_ACCEPT_PATHS': task.get('accept_paths', cfg.get('acceptance_paths')),
        'FACTORY_TASK_KIND': task.get('kind'),
        'FACTORY_BRANCH': task.get('branch'),
    }
    for var, v in vals.items():
        v = v or os.environ.get(var, '')
        if v:
            env[var] = '\n'.join(v) if isinstance(v, (list, tuple)) else str(v)
    if cfg.get('classifier_cmd'):
        env['FACTORY_CLASSIFIER_CMD'] = json.dumps(cfg['classifier_cmd'])
        env['FACTORY_CLASSIFIER_TIMEOUT'] = str(cfg.get('classifier_timeout_seconds', 10))
    if cfg.get('hook_mode', 'enforce') != 'enforce':
        env['FACTORY_HOOK_MODE'] = str(cfg['hook_mode'])
    if cfg.get('hook_rules'):
        env['FACTORY_HOOK_RULES'] = json.dumps(cfg['hook_rules'], sort_keys=True)
    hidden, bad = hidden_holds(cfg, cwd)  # the old instruction files: one in the work area stops the start
    if bad:
        raise FactoryError(freshstart.hiding.PRESENT % ', '.join(bad[:3]))
    if hidden:  # the guard refuses the commands that bring them back, in a box as on the host
        env['FACTORY_HIDDEN'] = freshstart.hiding.write(run_dir, hidden)
    env['FACTORY_DEPS'] = freshstart.runsigns.record(cwd, run_dir)  # the dependency files, by hash, as they are
    env['FACTORY_LAUNCH_COMMIT'] = git(cwd, 'rev-parse', '-q', '--verify', 'HEAD', check=False).stdout.strip()
    return env


def tokens_of(stdout):
    """The tokens a model tool says it used, read from its JSON answer: every `*_tokens` count it reports (input,
    output, and the cache reads and writes that make up most of a run); None when it says none."""
    try:
        usage = json.loads((stdout or '').strip().splitlines()[-1]).get('usage')
        counts = [v for k, v in usage.items() if k.endswith('_tokens') and isinstance(v, int)]
        return sum(counts) if counts else None
    except (ValueError, TypeError, IndexError, AttributeError):
        return None


def reaches(cfg, root):
    """True when this project may be able to reach a cloud or a server: the answer is yes or not sure, or there is none
    and the deploy scan finds signs or a cloud tool is on the path, or the answer is no and no marked answer of the
    owner's stands for the files as they are (a `no` in a settings file or an answers file is read as not sure)."""
    said = cfg.get('destructive_reach')
    if said == 'no':
        return not setupstops.stands(cfg, root, answers.REACH_ITEM)[0]
    return said != '' or bool(deploysigns.signs(root, cfg)) or any(shutil.which(t) for t in freshstart.hookless.TOOLS)


def hookless_start(cfg, rt, root='.'):
    """The sentence that stops a start, or '': a tool with no wired pre-tool hook, outside a container, on a project
    that may reach a cloud."""
    if not rt.pretool_hook and sandbox.runtime(cfg) == 'none' and reaches(cfg, root):
        return freshstart.hookless.SAY % (rt.name, freshstart.hookless.STATE[rt.hook_state()])
    return ''


def no_tool(cfg, root, role):
    """Why no tool may run this job here, or '': the guard (`hookless_start`), and for the plan's check the families."""
    m = cfg['models'][side_of(cfg, role)]
    fam = role == 'plan_checker' and setupstops.plan_check_stop(cfg, m.get('family'))
    return hookless_start(cfg, adapters.for_model(m), root) or fam or ''


def hidden_holds(cfg, cwd):
    """(the files the owner agreed to hide, those of them that are in the work area `cwd`): the guard's list, and the
    check `doctor` prints ("N files hidden: verified", or the files that are not)."""
    hidden = freshstart.hiding.files(project_of(cwd), cfg, 'refs/remotes/origin/' + cfg['main'], git)
    return hidden, freshstart.hiding.present(cwd, hidden)


def launch(cfg, role, text, cwd, log_dir, task=None, root=None):
    """Run the role's model command; returns (ok, log path). ok is only 'the process exited 0'. Each launch is one
    turn with its own run folder (outside the worktree) holding the log, the hook's block counter and any park
    reason. `root` is the project when the agent works in a folder that is not part of it (a reader)."""
    root = root or project_of(cwd)
    if task is None:
        task = task_scope(cfg, role, cwd, root)
    chosen = model_for(cfg, role, bool(task.get('risky')))
    rt = adapters.for_model(chosen)  # Every runtime through one adapter interface
    if why := hookless_start(cfg, rt, root):
        raise freshstart.hookless.Refused(why)
    run_dir = run_dir_for(log_dir, role)
    env = role_env(cfg, role, agent_home(run_dir))  # a home of its own: no GitHub sign-in but its role's
    if sandbox.runtime(cfg) == 'none':  # in every mode: a tool folder of its own, with its one tool's sign-in
        env.update(sandbox.own_signin(cfg, role, run_dir))
    safety = safety_env(cfg, role, cwd, root, run_dir, task)
    env.update(safety)
    folder_hook = rt.hook_via == 'folder' and env.get(rt.signin_dir_env)  # in a container the launcher's side does it
    if rt.hook_via == 'settings':
        rt.cmd += hook_args(rt)
    elif folder_hook:  # the tool's own folder of this run, not the owner's
        codexhook.write(env[rt.signin_dir_env], sys.executable or 'python3', codexhook.__file__)
    cmd = rt.cmd
    meta = {
        'role': role,
        'runtime': {'command': 'other'}.get(adapters.runtime_name(chosen), adapters.runtime_name(chosen)),
        'hook': 'pretool' if rt.pretool_hook else 'standin' if rt.hook_via == 'folder' else 'none',
        'context': safety,
    }
    textio.write_text((run_dir / 'meta.json'), json.dumps(meta, sort_keys=True))
    started = time.monotonic()
    r = rt.run(text, str(cwd), env, cfg, timeout=cfg['agent_timeout_minutes'] * 60)
    if folder_hook and hookcanary.canary(run_dir, r.stdout):  # tool calls with no decision of the hook
        meta['hook'] = 'silent'
    meta['seconds'] = round(time.monotonic() - started, 1)  # the cost record: minutes by role
    if tokens_of(r.stdout) is not None:  # and the tokens, where the tool reports them
        meta['tokens'] = tokens_of(r.stdout)
    textio.write_text((run_dir / 'meta.json'), json.dumps(meta, sort_keys=True))
    log = run_dir / 'agent.log'
    textio.write_text(
        log,
        '$ %s\nexit %d\n--- prompt\n%s\n--- stdout\n%s\n--- stderr\n%s\n'
        % (' '.join(cmd[:4]), r.returncode, text, r.stdout, r.stderr),
    )
    return r.returncode == 0, log
