"""Every socket refused: what a reviewer's sandbox that forbids socket operations does to a test process. Put this
folder on `PYTHONPATH` (`python3 tests/fast.py --no-sockets` does, for each test process and the processes those
start) and Python loads it at start: making or pairing a socket raises the permission error such a sandbox gives, so
a test that needs a socket and does not say so (`needs_sockets` in tests/helpers.py) fails, and one that says so is
skipped."""

import socket


class Refused(socket.socket):
    def __init__(self, *args, **kwargs):
        raise PermissionError(1, 'Operation not permitted')


def socketpair(*args, **kwargs):
    raise PermissionError(1, 'Operation not permitted')


socket.socket = Refused
socket.socketpair = socketpair
