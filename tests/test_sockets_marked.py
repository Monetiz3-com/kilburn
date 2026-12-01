"""A test that opens a server or binds a socket carries `needs_sockets` (tests/helpers.py), so a reviewer whose sandbox
forbids sockets sees it skipped with the stated cause and not failed. This reads every test file and names a test class
that starts a server, makes or binds a socket, or opens a relay session and neither the class nor each of its tests is
marked. This finds the usual ways a test makes a socket (the calls in SIGNS); the pass with every socket refused
(`fast.py --no-sockets`) finds the rest."""

import ast
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SIGNS = (
    'socket.socket',
    'socket.create_connection',
    'socket.socketpair',
    'bind_unix',
    'HTTPServer',
    'ThreadingHTTPServer',
    'TCPServer',
    'ThreadingTCPServer',
    'UnixStreamServer',
    'relay_client.listen',
    'start_server',
    'start_unix_server',
    'open_connection',
    'create_server',
    'create_connection',
    'Listener',
)


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return '.'.join(reversed(parts))


def opens_a_session(call):
    """`<relay>.open(...)`, `relay.Relay(...).open(...)`: a relay session binds its socket when it is opened."""
    f = call.func
    if not (isinstance(f, ast.Attribute) and f.attr == 'open'):
        return False
    inner = f.value
    if isinstance(inner, ast.Call):
        return dotted(inner.func).split('.')[-1] == 'Relay'
    return dotted(inner).split('.')[-1] in ('relay', 'rl')


def opens_a_url(call):
    """`urlopen(<a local address, or an address the test computes>)`: a request that must be answered needs a socket.
    One
    to a made-up outside host (`example.invalid`), which a test makes to see it refused, needs none."""
    if dotted(call.func).split('.')[-1] != 'urlopen' or not call.args:
        return False
    first = call.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return any(local in first.value for local in ('localhost', '127.', '[::1]'))
    return True


def marked(node):
    return any(dotted(d).split('.')[-1] == 'needs_sockets' for d in node.decorator_list)


IMPLICIT = ('setUp', 'setUpClass', 'asyncSetUp')  # run for every test of the class


def direct(func):
    """Whether this function itself makes or binds a socket, starts a server or opens a relay session (and does not
    first ask `sockets_allowed()`, which is the test's own way of doing without)."""
    made = [c for c in ast.walk(func) if isinstance(c, ast.Call)]
    names = {dotted(c.func) for c in made}
    if any(n.split('.')[-1] == 'sockets_allowed' for n in names):
        return False
    return (
        any(n == s or n.endswith('.' + s) for n in names for s in SIGNS)
        or any(map(opens_a_session, made))
        or any(opens_a_url(c) for c in made)
    )


def needing(funcs):
    """{name} of the functions of one scope that need a socket: directly, or by calling one that does (`self.go()`,
    `go()`), or (a set-up) for every test of the scope."""
    need = {f.name for f in funcs if direct(f)}
    calls = {f.name: {dotted(c.func).split('.')[-1] for c in ast.walk(f) if isinstance(c, ast.Call)} for f in funcs}
    while True:
        more = {n for n, called in calls.items() if called & need} - need
        if not more:
            return need
        need |= more


def unmarked(source):
    """[test] of the tests in `source` that need a socket (see `needing`) and are not marked: a class or a test marked
    is out, and so is a test of a marked class. The module's own functions are one more scope, with no class."""
    tree = ast.parse(source)
    scopes = [(None, [n for n in tree.body if isinstance(n, ast.FunctionDef)], False)]
    for cls in (n for n in tree.body if isinstance(n, ast.ClassDef)):
        scopes.append((cls.name, [n for n in cls.body if isinstance(n, ast.FunctionDef)], marked(cls)))
    found = []
    for owner, funcs, class_marked in scopes:
        need = needing(funcs)
        everywhere = any(f.name in need for f in funcs if f.name in IMPLICIT)
        for f in funcs:
            if f.name.startswith('test') and not class_marked and not marked(f) and (everywhere or f.name in need):
                found.append('%s.%s' % (owner, f.name) if owner else f.name)
    return sorted(set(found))


class EveryTestThatNeedsASocketSaysSo(unittest.TestCase):
    def test_no_test_that_starts_a_server_or_binds_a_socket_lacks_the_mark(self):
        bad = {}
        for path in sorted(TESTS.glob('test_*.py')):
            if path.name not in (Path(__file__).name, 'test_sockets_helper.py') and (
                found := unmarked(path.read_text())
            ):
                bad[path.name] = found
        self.assertEqual(bad, {}, 'mark these with `@needs_sockets` (from helpers)')

    def test_no_test_runs_the_chat_start_check_with_the_real_network(self):
        """`factory precheck` asks whether github.com answers: a test runs it through `precheck_online` (helpers)."""
        bad = [
            p.name
            for p in sorted(TESTS.glob('test_*.py'))
            if p.name != Path(__file__).name and "'factory.py'), 'precheck'" in p.read_text()
        ]
        self.assertEqual(bad, [], 'these start `factory precheck` with the network as it is: use precheck_online')

    def test_the_check_sees_the_shapes_it_is_about(self):
        plain = 'class T:\n    def test_a(self):\n        s = socket.socket()\n'
        self.assertEqual(unmarked(plain), ['T.test_a'])
        self.assertEqual(unmarked('@needs_sockets\n' + plain), [])
        self.assertEqual(unmarked(plain.replace('    def test_a', '    @needs_sockets\n    def test_a')), [])
        helper = (
            'class T:\n    def go(self):\n        http.server.ThreadingHTTPServer(("", 0), H)\n'
            '    def test_a(self):\n        self.go()\n'
        )
        self.assertEqual(unmarked(helper), ['T.test_a'])
        self.assertEqual(unmarked('@helpers.needs_sockets\n' + helper), [])
        self.assertEqual(unmarked('class T:\n    def test_a(self):\n        x = 1\n'), [])
        asks = 'class T:\n    def test_a(self):\n        if sockets_allowed():\n            socket.socket()\n'
        self.assertEqual(unmarked(asks), [])
        opens = 'class T:\n    def test_a(self):\n        relay.Relay(c, r).open(1, "b", r)\n'
        self.assertEqual(unmarked(opens), ['T.test_a'])
        for shape in (
            'asyncio.start_server(h, "", 0)',
            'socket.create_server(("", 0))',
            'asyncio.open_connection("h", 1)',
        ):
            self.assertEqual(unmarked('class T:\n    def test_a(self):\n        %s\n' % shape), ['T.test_a'], shape)
        setup = 'class T:\n    def setUp(self):\n        socket.socket()\n    def test_a(self):\n        pass\n'
        self.assertEqual(unmarked(setup), ['T.test_a'])
        self.assertEqual(unmarked(setup.replace('class T', '@needs_sockets\nclass T')), [])
        self.assertEqual(unmarked(setup.replace('setUp(', 'setUpClass(')), ['T.test_a'])
        self.assertEqual(unmarked('def test_a():\n    socket.socket()\n'), ['test_a'])
        module_helper = 'def make():\n    return socket.socket()\ndef test_a():\n    make()\ndef test_b():\n    pass\n'
        self.assertEqual(unmarked(module_helper), ['test_a'])
        local = 'class T:\n    def test_a(self):\n        urlopen("http://127.0.0.1:%d/" % port)\n'
        self.assertEqual(unmarked(local), ['T.test_a'])
        refused = 'class T:\n    def test_a(self):\n        urlopen("http://example.invalid/")\n'
        self.assertEqual(unmarked(refused), [])
        indirect = (
            'class T:\n    def a(self):\n        socket.socket()\n    def b(self):\n        self.a()\n'
            '    def test_x(self):\n        self.b()\n'
        )
        self.assertEqual(unmarked(indirect), ['T.test_x'])
        self.assertEqual(unmarked('class T:\n    def test_a(self):\n        rl = relay.Relay(c, r)\n'), [])


if __name__ == '__main__':
    unittest.main()
