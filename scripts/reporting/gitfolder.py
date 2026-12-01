"""What `doctor` says of the shared git folder and the grade wrapper: what can run code or redirect what git reads that
the kit did not put there. A change's commands run in a work tree whose git folder is shared with the root."""

import json
import os
import re
import shlex

RUNS = re.compile(
    r'(core\.(fsmonitor|hookspath|sshcommand|pager|editor)|diff\.external|(filter|merge|diff)\..*\.\w+)$', re.I
)


TOOLS = ('docker', 'podman', 'nerdctl')  # a wrapper whose first word is one of these runs a container
KIT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the kit's own scripts folder
SYSTEM = ('/var/run', '/run', '/proc', '/sys', '/dev', '/etc', '/root', '/home')  # (and any folder one level below /)


def wrapper_lines(text, root):
    """[line] for the wrapper command a project names: never "ok" (the kit reads the wrapper's TEXT and has not checked
    what it mounts), a PROBLEM when the text shows something wide, a note when it runs a container with no user."""
    if not text:
        return []
    try:
        parts = [str(x) for x in json.loads(text)]
    except (ValueError, TypeError):
        parts = shlex.split(text) if text.count("'") % 2 == 0 and text.count('"') % 2 == 0 else text.split()
    opts = []  # (flag, value): `-vX`, `-uX`, `--flag=value` and `--flag value` all read as one pair
    for i, p in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else ''
        flag, eq, inline = p.partition('=')
        if p[:1] == '-' and p[1:2] in ('v', 'u') and len(p) > 2 and p[2] != '-':
            flag, inline = p[:2], p[2:].lstrip('=')
        if flag[:1] == '-':
            opts.append((flag, inline if eq or inline else nxt))
    mounts = [v.split(':')[0] for f, v in opts if f in ('-v', '--volume')]
    mounts += [
        kv.partition('=')[2] for f, v in opts if f == '--mount' for kv in v.split(',') if kv[:3] in ('sou', 'src')
    ]
    flags = {f for f, _ in opts}
    home, here = os.path.expanduser('~'), os.path.realpath(root)
    named = os.path.abspath(root)  # the project as the owner names it: on a Mac, /var is a link to /private/var
    wide = next((m for m in mounts if wide_mount(m, (home, here, named, KIT), (here, named, KIT))), '')
    host = any(v == 'host' for f, v in opts if f in ('--pid', '--userns', '--network', '--net', '--ipc', '--uts'))
    reasons = (
        (wide, 'a mount of %s, wider than the work folder' % wide),
        ('--privileged' in flags, 'privileged mode'),
        ('--cap-add' in flags, 'added capabilities'),
        (host, "the host's own namespace"),
        ('--device' in flags, 'a host device'),
        (any('.sock' in p for p in parts), 'a container socket'),
        ('--volumes-from' in flags, 'the volumes of another container'),
        (any(v.split(':')[0] in ('0', 'root') for f, v in opts if f in ('-u', '--user')), 'the user root'),
    )
    if why := next((r for hit, r in reasons if hit), ''):
        return ['PROBLEM FACTORY_GRADE_WRAPPER gives the graded command %s: it must mount {work} only' % why]
    note = 'note    FACTORY_GRADE_WRAPPER: the kit reads its text here, which a wrapper written another way can pass, '
    out = [
        note + 'and checks what it mounts before grading (not yet run through a real container tool); mount {work} only'
    ]
    if parts and os.path.basename(parts[0]) in TOOLS and not ({'-u', '--user'} & flags):
        out.append(
            'note    FACTORY_GRADE_WRAPPER does not say which user the container runs as: run it as your own user (for '
            'docker: --user with your own ids, --cap-drop ALL, --security-opt no-new-privileges), or a change can '
            'leave files owned by root in the work folder'
        )
    return out


def wide_mount(source, known, inside):
    """True for a mount source that holds more than the work folder: the root, the home folder, a system folder, a
    parent of the project or of the kit, the project, the kit, anything in them, or a path climbing out of {work}."""
    path = os.path.normpath(source or '.').replace('//', '/', 1)
    return (
        '..' in source.split('/')
        or path in ('/', '~', '$HOME', '${HOME}', '$PWD', '${PWD}')
        or path.startswith(SYSTEM)
        or (path.startswith('/') and path.count('/') == 1)
        or '.git' in path
        or any(path == k or k.startswith(path + '/') for k in known)
        or any(path.startswith(k + '/') for k in inside)
    )


def notes(root, env=None, cfg=None):
    """[line]: one note for each thing found, in plain words, with the command that clears it."""
    from sfk.common import git, shared_git_folder

    say = 'note    git: %s: `%s`'
    refs = git(root, 'for-each-ref', '--format=%(refname)', 'refs/replace', check=False).stdout.split()
    found = [say % ('the replace ref %s makes git read other objects' % r, 'git replace -d ' + r[13:]) for r in refs]
    hooks = os.path.join(shared_git_folder(root), 'hooks')
    for name in sorted(os.listdir(hooks) if os.path.isdir(hooks) else []):
        if not name.endswith('.sample') and os.access(os.path.join(hooks, name), os.X_OK):
            found.append(  # yours, and harmless to the kit: its agents commit with a hook folder of their own
                'note    git: the hook %s was not put there by the kit: it runs when you commit on this computer, the '
                "kit's agents do not run it, and it stays" % name
            )
    keys = [x.split('=', 1)[0] for x in git(root, 'config', '--local', '--list', check=False).stdout.splitlines()]
    found += [
        say % ('%s can run a program or change what git reads' % k, 'git config --unset ' + k)
        for k in keys
        if RUNS.fullmatch(k)
    ]
    found += wrapper_lines((env if env is not None else os.environ).get('FACTORY_GRADE_WRAPPER') or '', root)
    origin = git(root, 'remote', 'get-url', 'origin', check=False).stdout.strip()
    if (cfg or {}).get('repo') and cfg.get('local_origin') and origin.startswith(('http', 'ssh://', 'git@')):
        found.append('note    git: local_origin is on, but this origin is on GitHub: a settings change turns it off')
    return found
