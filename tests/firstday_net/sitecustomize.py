"""Put on the child's PYTHONPATH by the first-day harness: a connection to any host but this computer is refused and
written to the file named by FIRSTDAY_NET_LOG, so the walk can prove that no command reached the network. (The proxy
variables are pointed at a listener of the harness too; this catches a direct socket, which they do not hold.) The one
exception is the kit's own question whether github.com answers on its port: it is answered by the harness's listener."""

import os
import socket

_log = os.environ.get('FIRSTDAY_NET_LOG')
_local = ('127.0.0.1', '::1', 'localhost', '', None)
_connect, _connect_ex, _lookup = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo


def _note(what):
    if _log:
        with open(_log, 'a') as f:
            f.write(what + '\n')


def _outside(address):
    return isinstance(address, tuple) and address and address[0] not in _local


def connect(self, address):
    if _outside(address):
        _note('connect %s:%s' % address[:2])
        raise ConnectionRefusedError(111, 'the first-day walk has no network')
    return _connect(self, address)


def connect_ex(self, address):
    if _outside(address):
        _note('connect %s:%s' % address[:2])
        return 111
    return _connect_ex(self, address)


def getaddrinfo(host, *args, **kwargs):
    if host == 'github.com' and os.environ.get('FIRSTDAY_REACH_PORT') and (args[:1] or (443,))[0] == 443:
        # the kit's own check "does github.com answer on its port" is answered by a listener of the harness that takes
        # the connection and sends nothing: the one question the kit asks that no replacement of GitHub's client covers
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', int(os.environ['FIRSTDAY_REACH_PORT'])))]
    if host not in _local and not str(host).startswith('127.'):
        _note('lookup %s' % host)
        raise socket.gaierror(-2, 'the first-day walk has no network')
    return _lookup(host, *args, **kwargs)


socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, getaddrinfo


def _memory_as_stated(mb):
    """The free memory the kit reads is the walk's stated number (FIRSTDAY_MEMORY_MB), not this machine's: a busy one
    (GitHub's macOS runner) had less than one agent needs, and no agent started. Set when `sfk.budget` is loaded."""
    import importlib.abc
    import importlib.machinery
    import sys

    class Stated(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if name != 'sfk.budget':
                return None
            spec = importlib.machinery.PathFinder.find_spec(name, path)
            if spec is None or spec.loader is None:
                return spec
            run = spec.loader.exec_module

            def exec_module(module):
                run(module)
                module._memory_mb = lambda: mb

            spec.loader.exec_module = exec_module
            return spec

    sys.meta_path.insert(0, Stated())


if os.environ.get('FIRSTDAY_MEMORY_MB', '').isdigit():
    _memory_as_stated(int(os.environ['FIRSTDAY_MEMORY_MB']))
