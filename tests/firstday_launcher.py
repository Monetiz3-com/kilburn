"""The child of the first-day walk: the kit's real command line with ONE thing replaced, the GitHub client.

Usage: firstday_launcher.py STATE GHSIDE ORIGIN ARGUMENT...

It imports the kit, puts the tests' in-memory GitHub (`repo_helpers.RepoGitHub`, over a local bare origin) where the
kit's
`GitHub` class was, loads the double's state from the last command and saves it again at the end, then calls the kit's
real `main`. It loads nothing of `tests/_paths.py`: that module switches the owner's typed checks, the terminal asks,
the
clean-up of set-up and more off, and a walk must meet them. `repo_helpers` and `fake` import `_paths` by name only to
put
`scripts/` on the path and to read `REAL_CLEAN`; an inert module of that name is put in their way, holding exactly those
two things (the real clean-up included), so nothing is switched off."""

import itertools
import json
import os
import pickle
import socket
import sys
import threading
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
sys.dont_write_bytecode = True
sys.path[:0] = [str(SCRIPTS), str(HERE)]

NAMES = {}  # the account a token variable acts as: the variable's value is `token-LOGIN`; none: the owner's own sign-in
OWNER = 'the-owner'  # the login of `gh`'s own sign-in on this computer (the owner)


def put_inert_paths_module():
    from onboarding import wizard

    shim = types.ModuleType('_paths')
    shim.REAL_CLEAN = wizard.clean_working_copy
    shim.SCRIPTS = SCRIPTS
    sys.modules['_paths'] = shim


def load(state, ghside):
    from firstday_github import DayGitHub

    if os.path.isfile(state):
        with open(state, 'rb') as f:
            saved = pickle.load(f)
        door = DayGitHub.__new__(DayGitHub)
        for key, value in saved.items():
            if isinstance(value, tuple) and value[:1] == ('<count>',):
                value = itertools.count(value[1])
            door.__dict__[key] = value
        return door
    door = DayGitHub(ghside, login=OWNER)
    door.protected = None  # a repository nobody has protected yet
    return door


def save(state, door):
    saved = {}
    for key, value in door.__dict__.items():
        if isinstance(value, itertools.count):  # a count is saved as the number it is at (its repr says it)
            value = ('<count>', int(repr(value)[len('count(') : -1]))
        saved[key] = value
    with open(state + '.new', 'wb') as f:
        pickle.dump(saved, f)
    os.replace(state + '.new', state)


class Acting:
    """The double, seen as one account: each call it makes is made as that login (the real client acts as its token)."""

    def __init__(self, door, login):
        self.__dict__['door'], self.__dict__['login_'] = door, login

    def __getattr__(self, name):
        door, login = self.__dict__['door'], self.__dict__['login_']
        attr = getattr(door, name)
        if not callable(attr):
            return attr

        def acting(*args, **kwargs):
            before, door.me = door.me, login
            try:
                return attr(*args, **kwargs)
            finally:
                door.me = before

        return acting

    def __setattr__(self, name, value):
        setattr(self.__dict__['door'], name, value)


def serve(door, path):
    """While the kit's command runs, the double answers an agent's `gh` over a socket: the agent is a child of the
    command,
    and what it writes (a pull request, a review) must be what the command reads next, in the same double."""
    lock, server = threading.Lock(), socket.socket(socket.AF_UNIX)
    if os.path.exists(path):
        os.unlink(path)
    server.bind(path)
    server.listen(8)

    def answer(conn):
        with conn:
            wanted = json.loads(conn.makefile().readline())
            try:
                with lock:
                    got = {'ok': getattr(door, wanted['op'])(*wanted['args'])}
            except Exception as e:  # what the double refuses is the agent's `gh` failing, as GitHub's refusal would
                got = {'error': '%s: %s' % (type(e).__name__, e)}
            conn.sendall((json.dumps(got, default=str) + '\n').encode())

    def loop():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=answer, args=(conn,), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return server


def who(token_variable):
    value = os.environ.get(token_variable or '', '')
    return value[len('token-') :] if value.startswith('token-') else OWNER


def main():
    state, ghside, origin, *argv = sys.argv[1:]
    put_inert_paths_module()
    from sfk import github

    real = github.GitHub
    import factory  # the kit's real command line (this imports every module that names `GitHub`)

    door = load(state, ghside)
    if argv[:1] and argv[0].startswith('@'):  # the harness's own operations on GitHub's side, not a command of the kit
        try:
            print(
                json.dumps(getattr(door, argv[0][1:])(*[int(a) if a.isdigit() else a for a in argv[1:]]), default=str)
            )
        finally:
            save(state, door)
        return

    def a_client(repo, token_variable='', *rest, **more):
        return Acting(door, who(token_variable))

    for module in list(sys.modules.values()):  # replaced by name wherever the kit imported it: that and nothing else
        if getattr(module, 'GitHub', None) is real:
            module.GitHub = a_client
    sys.argv = [str(SCRIPTS / 'factory.py')] + argv
    code = 1
    sock = os.environ.get('FIRSTDAY_SOCKET')
    server = serve(door, sock) if sock else None
    try:
        code = factory.main(argv)
    except SystemExit as e:
        code = e.code
    finally:
        if server:
            server.close()
            os.unlink(sock)
        save(state, door)
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
