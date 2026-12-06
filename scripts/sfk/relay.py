"""Credential relay: tokens stay with the runner. An agent gets no GitHub token and no model key; it gets a
unix socket of its own. The runner opens one socket per agent run and knows, from outside, which card and role it
serves, so every call through it is stamped with that identity: an agent id or role in a request is ignored.

Over the socket an agent may (one JSON line in, one JSON line out):
- `whoami`: the stamped identity;
- `push`: the relay copies HEAD of the agent's own work directory into a repository the agent cannot reach and
  pushes it to the agent's own branch (`task/<id>` or `task/<id>.s`), never anywhere else;
- `pr`: open the pull request from that branch to main (or return the one already open);
- `review`: submit one review of a pull request whose branch belongs to the agent's card, bound to a head;
- `api`: GET a path under `repos/<repo>/` (reading diffs, checks and comments);
- `model`: one HTTP request to a model provider its run's tool uses, forwarded with the key the runner holds
  (`relay_client.py run` listens on a loopback port inside the agent's process and sends each connection here); a
  request for another provider, another role's, is refused.

Without the sandbox the agent still runs as the runner's user, so the relay keeps tokens out of the agent's
environment and files but is not yet a boundary; `doctor` says which."""

import http.client
import json
import os
import re
import shutil
import socket
import socketserver
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from hostos import textio

from . import adapters, flow, leaks, services
from .common import (
    AGENT_GIT,
    ROLES,
    FactoryError,
    clean_env,
    fmt,
    git,
    git_settings,
    halt_file,
    now,
    review_first_line,
    run,
    secret_like,
)
from .records import Records, records_dir

CLIENT = Path(__file__).resolve().parent / 'relay_client.py'
FACTORY = Path(__file__).resolve().parent.parent / 'factory.py'
MAX = 10 * 1024 * 1024  # largest request or API response passed through
LINE = 8192  # longest HTTP request or header line
HEADERS = 100  # most header lines in one model request
IDLE = 300  # seconds a connection may sit without sending or reading a byte
CONNECTIONS = 16  # most connections one session serves at once
TOKEN_RE = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")  # an HTTP method or field name (RFC 9110)
BAD_VALUE_RE = re.compile(r'[\x00-\x08\x0a-\x1f\x7f]')  # control characters other than tab

# model providers the relay may forward to; the agent sees `base_env` pointing at its own loopback listener and a
# placeholder in `key_env`, never the key
PROVIDERS = {
    'anthropic': {
        'key_env': 'ANTHROPIC_API_KEY',
        'base_env': 'ANTHROPIC_BASE_URL',
        'base_path': '',
        'upstream': 'https://api.anthropic.com',
        'header': 'x-api-key',
        'prefix': '',
        'headers': (  # request headers forwarded (a name ending `-` is a prefix); derived from reading
            'content-type',  # the body's type
            'accept',  # what the tool asks to get back (the event stream)
            'accept-encoding',  # the encodings the tool says it can read
            'user-agent',  # the tool's own name
            'x-stainless-',  # the client library's own headers (version, runtime, retry count)
            'anthropic-version',  # the API version the tool speaks
            'anthropic-beta',  # the beta features the tool asks for
            'anthropic-dangerous-direct-browser-access',  # sent by the tool's client library
            'x-app',  # the tool's own client name
        ),
        'allow': (  # (method, path): a path ending in `/` takes one more part, any other is exact; derived from reading
            ('POST', '/v1/messages'),  # create a message: every call the tool makes
            ('POST', '/v1/messages/count_tokens'),  # count tokens: a tool may do so before it sends
            ('GET', '/v1/models'),  # the model list: a tool may probe which models it may name
            ('GET', '/v1/models/'),  # one model by id: the same probe
        ),
    },
    'openai': {
        'key_env': 'OPENAI_API_KEY',
        'base_env': 'OPENAI_BASE_URL',
        'base_path': '/v1',
        'upstream': 'https://api.openai.com',
        'header': 'Authorization',
        'prefix': 'Bearer ',
        'headers': (  # request headers forwarded (a name ending `-` is a prefix); derived from reading
            'content-type',  # the body's type
            'accept',  # what the tool asks to get back (the event stream)
            'accept-encoding',  # the encodings the tool says it can read
            'user-agent',  # the tool's own name
            'x-stainless-',  # the client library's own headers (version, runtime, retry count)
            'openai-beta',  # the beta features the tool asks for
            'originator',  # the tool's own client name
        ),
        'allow': (
            ('POST', '/v1/responses'),  # the responses call: what the codex tool makes
            ('POST', '/v1/chat/completions'),  # the chat call: tools that speak the older form
            ('GET', '/v1/models'),  # the model list: a tool may probe it
            ('GET', '/v1/models/'),  # one model by id: the same probe
        ),
    },
}
PLACEHOLDER = 'held-by-the-factory-relay'

REVIEW_EVENTS = ('APPROVE', 'REQUEST_CHANGES', 'COMMENT')


def enabled(cfg):
    """The relay is on when the config asks for it or a sandbox runtime is set: the runner then always launches
    agents through the sandbox adapter, which has no token to give them."""
    return cfg.get('relay') is True or sandboxed(cfg)


def sandboxed(cfg):
    sb = cfg.get('sandbox') if isinstance(cfg.get('sandbox'), dict) else {}
    return sb.get('runtime', 'none') not in ('', 'none', None)


def secret_names(cfg):
    """Every environment variable that holds a credential the runner uses: the role tokens, whatever they are
    called, the model keys and every outside service's secret (the one list services.secret_names keeps)."""
    names = services.secret_names(cfg)
    names |= {v for v in (cfg.get('tokens') or {}).values() if isinstance(v, str) and v}
    names |= {p['key_env'] for p in providers(cfg).values() if p.get('key_env')}
    names |= {c.signin_token_env for c in adapters.RUNTIMES.values() if c.signin_token_env}  # never an agent's
    return names | {'GH_TOKEN', 'GITHUB_TOKEN', 'FACTORY_DATABASE_URL'}


def providers(cfg):
    out = {k: dict(v) for k, v in PROVIDERS.items()}
    for k, v in (cfg.get('relay_providers') or {}).items():
        if isinstance(v, dict):
            out[k] = dict(out.get(k, {}), **v)
    return out


def run_providers(cfg, model):
    """The model providers one run may ask the relay to sign for: those its tool uses (`models.<side>.providers` when
    the settings name them, else the tool's own), and for a tool that names none every provider that no other
    configured tool uses, so a run never gets another role's key. None when there is no model to go by."""

    def of(m):
        given = m.get('providers') if isinstance(m, dict) else None
        if isinstance(given, list) and all(isinstance(x, str) for x in given):
            return set(given)
        return set(getattr(adapters.RUNTIMES.get(adapters.runtime_name(m)), 'providers', ()))

    if not isinstance(model, dict):
        return None
    mine = of(model)
    others = set().union(*[of(m) for m in (cfg.get('models') or {}).values() if isinstance(m, dict)])
    return mine or set(providers(cfg)) - others


def allowed(p, method, path):
    """Whether the provider's `allow` list names this method and path (the query is kept and is not part of the match).
    A provider with no list allows nothing; `..`, `%` and `//` never match, so no spelling reaches another path."""
    bare = path.split('?', 1)[0]
    if '..' in bare or '%' in bare or '//' in bare:
        return False

    def names(a):  # exact, or (a path ending in `/`) one more part, never empty and never two
        rest = bare[len(a) :] if a.endswith('/') and bare.startswith(a) else None
        return (bare == a and not a.endswith('/')) or bool(rest) and '/' not in rest

    return any(method == m and names(a) for m, a in p.get('allow', ()))


class Identity:
    """Who a socket serves, fixed by the runner when it opened the socket."""

    def __init__(self, card, role, account, family='', providers=None):
        if role not in ROLES:
            raise FactoryError('unknown role %r' % role)
        self.card = None if card is None else int(card)  # None: a run for no card (the analysis of the code)
        self.role, self.account, self.family = role, account, family  # the family launched
        self.providers = None if providers is None else frozenset(providers)  # the model keys this run may use
        self.key = ROLES[role][1]  # whose token: builder, reviewer or reviewer2
        self.agent = '%s-%s' % (role, 'nocard' if self.card is None else self.card)
        mine = {'builder': flow.branch, 'spec_writer': flow.spec_branch}.get(role, lambda n: None)
        self.branch = None if self.card is None else mine(self.card)  # no card: no branch, no pull request of its own
        self.card_branches = () if self.card is None else (flow.branch(self.card), flow.spec_branch(self.card))

    def as_dict(self):
        return {
            'card': self.card,
            'role': self.role,
            'account': self.account,
            'agent': self.agent,
            'branch': self.branch,
        }


class Refused(Exception):
    pass


class Relay:
    """One relay per runner. `open(card, role, workdir)` gives a Session with its own socket."""

    def __init__(self, cfg, root, environ=None, remote=None, gh_run=None):
        self.cfg, self.root = cfg, Path(root)
        self.environ = os.environ if environ is None else environ
        self.remote = remote or 'https://github.com/%s.git' % cfg['repo']
        self.gh_run = gh_run or self._gh_run
        self.private = self.root / '.factory' / 'relay'  # never mounted into a sandbox
        self.providers = providers(cfg)
        self._push_lock = threading.Lock()

    # --- tokens: read here, at call time, and handed only to the relay's own child processes
    def token(self, account):
        var = self.cfg['tokens'].get(account) or ''
        tok = self.environ.get(var) if var else None
        if not tok:
            raise Refused('%s is not set: the relay cannot act as %s' % (var or 'no token variable', account))
        return tok

    def _gh_run(self, account, args, stdin=None):
        env = clean_env()
        env['GH_TOKEN'] = self.token(account)
        if isinstance(stdin, str):  # the agent's own words reach GitHub through this one door: nothing secret-shaped
            try:
                stdin = json.dumps(leaks.withhold(json.loads(stdin), skip=()))
            except ValueError:
                stdin = leaks.withhold(stdin, skip=())
        r = run(['gh'] + args, env=env, stdin=stdin, timeout=120)
        if r.returncode != 0:
            raise Refused('gh %s failed: %s' % (' '.join(args[:3]), (r.stderr or r.stdout).strip()[:300]))
        return r.stdout

    def open(self, card, role, workdir, family='', providers=None):
        account = self.cfg['accounts'].get(ROLES[role][1], '')
        return Session(self, Identity(card, role, account, family, providers), workdir)

    # --- operations; `ident` is the session's identity, never anything the request says
    def handle(self, ident, workdir, req):
        op = req.get('op')
        if op == 'whoami':
            return {'identity': ident.as_dict()}
        if op == 'halted':  # a box cannot see the runner's halt marker: the hook in it asks here
            from . import hook

            return {'halted': hook.halted({'halt_file': str(halt_file(self.root))}) or ''}
        if op == 'halt':  # the hook in a box found a security block: the team's marker is written here, as its own is
            textio.write_text(
                halt_file(self.root), json.dumps({'reason': str(req.get('reason'))[:400], 'role': ident.role})
            )
            return {'halted': True}
        if ident.card is None and op in ('push', 'pr', 'review', 'api'):
            raise Refused('a run for no card (the analysis of the code) acts on nothing in the repository')
        if op == 'push':
            return self.push(ident, workdir)
        if op == 'pr':
            return self.pr(ident, req)
        if op == 'review':
            return self.review(ident, req)
        if op == 'api':
            return self.api(ident, req)
        raise Refused('unknown op %r' % op)

    def push(self, ident, workdir):
        if not ident.branch:
            raise Refused('the %s pushes nothing' % ident.role)
        bare = self.private / 'push.git'
        with self._push_lock:
            if not bare.exists():
                bare.parent.mkdir(parents=True, exist_ok=True)
                git(self.private, 'init', '-q', '--bare', str(bare))
            tmp = 'refs/relay/%s' % ident.agent
            # fetch from the agent's directory into the relay's own repository: no hook or config of the agent's
            # repository runs in a fetch, and the push below reads only the relay's repository
            r = run(
                [
                    'git',
                    '-c',
                    'safe.directory=*',
                    '-C',
                    str(bare),
                    'fetch',
                    '-q',
                    '--no-tags',
                    str(workdir),
                    '+HEAD:' + tmp,
                ]
            )
            if r.returncode != 0:
                raise Refused('cannot read HEAD of the work directory: %s' % r.stderr.strip()[:300])
            sha = git(bare, 'rev-parse', tmp).stdout.strip()
            env = clean_env()
            env.update(GH_TOKEN=self.token(ident.key), GIT_TERMINAL_PROMPT='0')
            hooks = Path(__file__).resolve().parent.parent / 'hooks'
            cmd = [
                'git',
                '-C',
                str(bare),
                '-c',
                'credential.helper=',
                '-c',
                'credential.helper=!gh auth git-credential',
                '-c',
                'core.hooksPath=' + str(hooks),
                'push',
                '-q',
                self.remote,
                '%s:refs/heads/%s' % (tmp, ident.branch),
            ]
            env['FACTORY_MAIN'] = self.cfg['main']
            r = run(cmd, env=env, timeout=300)
            if r.returncode != 0:
                raise Refused('push to %s refused: %s' % (ident.branch, (r.stderr or r.stdout).strip()[:300]))
        return {'pushed': sha, 'branch': ident.branch}

    def pr(self, ident, req):
        if not ident.branch:
            raise Refused('the %s opens no pull request' % ident.role)
        title, body = req.get('title'), req.get('body')
        if not isinstance(title, str) or not title.strip() or not isinstance(body, str):
            raise Refused('pr needs a title and a body')
        owner = self.cfg['repo'].split('/')[0]
        q = 'repos/%s/pulls?state=open&head=%s:%s' % (self.cfg['repo'], owner, ident.branch)
        open_ = json.loads(self.gh_run(ident.key, ['api', q]) or '[]')
        if open_:
            return {'pr': open_[0].get('number'), 'existing': True}
        body_in = json.dumps({'title': title, 'body': body, 'head': ident.branch, 'base': self.cfg['main']})
        out = json.loads(
            self.gh_run(
                ident.key, ['api', '-X', 'POST', 'repos/%s/pulls' % self.cfg['repo'], '--input', '-'], stdin=body_in
            )
        )
        return {'pr': out.get('number'), 'existing': False}

    def review(self, ident, req):
        if ident.branch:
            raise Refused('the %s does not review' % ident.role)
        pr, head, event, body = req.get('pr'), req.get('commit_id'), req.get('event'), req.get('body', '')
        if not isinstance(pr, int) or isinstance(pr, bool) or not isinstance(head, str) or len(head) != 40:
            raise Refused('review needs pr (a number) and commit_id (the 40-character head that was read)')
        if event not in REVIEW_EVENTS or not isinstance(body, str):
            raise Refused('event must be one of %s' % ', '.join(REVIEW_EVENTS))
        p = json.loads(self.gh_run(ident.key, ['api', 'repos/%s/pulls/%d' % (self.cfg['repo'], pr)]))
        ref = (p.get('head') or {}).get('ref')
        if ref not in ident.card_branches:
            raise Refused("pull request #%d (%s) is not card #%d's" % (pr, ref, ident.card))
        mark = review_first_line(ident.role, ident.family) + '\n'  # the line the prompt dictated and the guard holds to
        first, sep, rest = body.partition('\n')
        body = (
            rest if first == mark.rstrip('\n') else body
        )  # that very line, as the prompt gives it: written once, here
        if flow.review_kind(body)[0]:
            raise Refused('the relay writes the first line of a review itself: send the body without a marker')
        body_in = json.dumps({'commit_id': head, 'event': event, 'body': mark + body})
        out = json.loads(
            self.gh_run(
                ident.key,
                ['api', '-X', 'POST', 'repos/%s/pulls/%d/reviews' % (self.cfg['repo'], pr), '--input', '-'],
                stdin=body_in,
            )
        )
        data = {'role': ident.role, 'family': ident.family, 'head': head, 'pr': pr, 'account': ident.account}
        data['review'] = out.get('id')  # the runner's line for this review reads the family from here
        Records(records_dir(self.cfg, self.root)).append('review', data, agent=ident.agent)  # what the merge job reads
        return {'review': out.get('id'), 'state': out.get('state')}

    def api(self, ident, req):
        path, accept = req.get('path'), req.get('accept')
        prefix = 'repos/%s/' % self.cfg['repo']
        if not isinstance(path, str) or not path.startswith(prefix) or '..' in path or '\n' in path:
            raise Refused('api reads only paths under %s' % prefix)
        args = ['api', path] + (['-H', 'Accept: ' + accept] if isinstance(accept, str) and '\n' not in accept else [])
        out = self.gh_run(ident.key, args)
        if len(out) > MAX:
            raise Refused('response larger than %d bytes' % MAX)
        return {'body': out}

    # --- the sandbox's only way out: HTTPS CONNECT to an allowlisted host, spliced byte for byte
    def connect(self, first, rfile, wfile, conn, extra=()):
        parts = first.decode('latin-1').split()
        try:
            for _ in range(HEADERS + 1):
                if self._line(rfile) == '':
                    break
            else:
                raise Refused('more than %d header lines' % HEADERS)
        except Refused:
            parts = []
        target = parts[1] if len(parts) == 3 and parts[0] == 'CONNECT' else ''
        host, _, port = target.rpartition(':')
        host = host.strip('[]')
        if not port.isdigit() or not host_allowed(self.cfg, host, int(port), extra):
            why = 'only HTTPS CONNECT to an allowlisted host (sandbox.network_allow)'
            wfile.write(
                (
                    'HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: %d\r\n\r\n%s' % (len(why), why)
                ).encode()
            )
            return
        try:
            up = socket.create_connection((host, int(port)), timeout=30)
        except OSError as e:
            wfile.write(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
            self.last_error = str(e)
            return
        up.settimeout(None)
        wfile.write(b'HTTP/1.1 200 Connection established\r\n\r\n')
        wfile.flush()
        _splice(conn, up)

    @staticmethod
    def _line(rfile):
        raw = rfile.readline(LINE + 1)
        if len(raw) > LINE or not raw.endswith(b'\n'):  # end of input is not a blank line: a cut request is refused
            raise Refused('request line too long or cut off')
        return raw.decode('latin-1').rstrip('\r\n')

    def _request_line(self, rfile):
        parts = self._line(rfile).split(' ')
        if len(parts) != 3 or not TOKEN_RE.match(parts[0]) or not parts[1].startswith('/'):
            raise Refused('bad request line')
        if BAD_VALUE_RE.search(parts[1]) or not parts[2].startswith('HTTP/1.'):
            raise Refused('bad request line')
        return parts[0], parts[1]

    # --- model calls: one HTTP/1.1 request read from the agent, forwarded with the key, answer streamed back
    def model(self, rfile, wfile, name, still_open=lambda: None, said=lambda names: None):
        p = self.providers.get(name)
        if not p:
            raise Refused('unknown model provider %r' % name)
        key = self.environ.get(p['key_env'])
        if not key:
            raise Refused('%s is not set on the runner' % p['key_env'])
        method, path = self._request_line(rfile)
        if not allowed(p, method, path):  # the held key signs only what the tools need: named method and path
            raise Refused('%s %s is not on the list of %s requests' % (method[:12], path.split('?')[0][:100], name))
        headers, length, dropped = [], None, []
        for _ in range(HEADERS + 1):
            h = self._line(rfile)
            if not h:
                break
            if h[0] in ' \t':
                raise Refused('folded header lines are not accepted')
            k, sep, v = h.partition(':')
            v = v.strip(' \t')
            if not sep or not TOKEN_RE.match(k) or BAD_VALUE_RE.search(v):
                raise Refused('malformed header line')
            low = k.lower()
            if low == 'transfer-encoding':
                raise Refused('chunked request bodies are not supported')
            if low == 'content-length':
                if length is not None or not v.isdigit():
                    raise Refused('one Content-Length of digits only')
                length = int(v)
            elif any(low == a or (a.endswith('-') and low.startswith(a)) for a in p.get('headers', ())):
                headers.append((k, v))
            else:
                dropped.append(low[:60])  # its name only, never its value
        else:
            raise Refused('more than %d header lines' % HEADERS)
        if length is not None and length > MAX:
            raise Refused('request body too large')
        body = rfile.read(length) if length else None
        if length and len(body) != length:
            raise Refused('request body shorter than its Content-Length')
        said(dropped)
        still_open()  # a session closed while the request was read sends nothing with the key
        up = urlsplit(p['upstream'])
        conn = (http.client.HTTPSConnection if up.scheme == 'https' else http.client.HTTPConnection)(
            up.hostname, up.port, timeout=600
        )
        hdrs = dict(headers)
        hdrs[p['header']] = p['prefix'] + key
        conn.request(method, (up.path.rstrip('/') + path) or '/', body=body, headers=hdrs)
        resp = conn.getresponse()
        out = ['HTTP/1.1 %d %s' % (resp.status, resp.reason)]
        for k, v in resp.getheaders():
            if k.lower() not in ('transfer-encoding', 'connection', 'content-length', 'keep-alive'):
                out.append('%s: %s' % (k, v))
        out.append('Connection: close')
        wfile.write(('\r\n'.join(out) + '\r\n\r\n').encode('latin-1'))
        read = getattr(resp, 'read1', resp.read)
        while True:
            chunk = read(65536)
            if not chunk:
                break
            wfile.write(chunk)
            wfile.flush()
        conn.close()


def _pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def _splice(a, b):
    t = threading.Thread(target=_pipe, args=(b, a), daemon=True)
    t.start()
    _pipe(a, b)
    t.join()
    b.close()


HOSTNAME_RE = re.compile(
    r'^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$'
)


def host_allowed(cfg, host, port, extra=()):
    """The sandbox's HTTPS proxy reaches only `sandbox.network_allow` hosts ('*.example.com' for subdomains) on
    `sandbox.network_ports` (443 by default), and the hosts of the one model tool the run belongs to (`extra`)."""
    sb = cfg.get('sandbox') if isinstance(cfg.get('sandbox'), dict) else {}
    ports = sb.get('network_ports') or [443]
    host = (host or '').lower()
    if host.endswith('.'):
        host = host[:-1]
    if port not in ports or not HOSTNAME_RE.match(host):  # no NUL, no control or odd characters: what is matched
        return False  # is exactly what is resolved
    for a in list(sb.get('network_allow') or []) + list(extra):
        a = str(a).lower()
        if host == a or (a.startswith('*.') and host.endswith(a[1:]) and len(host) > len(a) - 1):
            return True
    return False


SOCKET_LIMIT = 100  # a unix socket path holds 103 bytes on a Mac, 107 on Linux


def short_folder(prefix):
    """A new private folder whose socket path (`relay.sock` inside it) fits: under the temporary folder, or when that is
    too long (a Mac's can be) under /tmp; one that fits nowhere is said in words."""
    for where in (None, '/tmp'):
        try:
            d = tempfile.mkdtemp(prefix=prefix, dir=where)
        except OSError:
            continue
        if len(os.path.join(d, 'relay.sock').encode()) <= SOCKET_LIMIT:
            return d
        shutil.rmtree(d, ignore_errors=True)
    raise FactoryError(
        'the temporary folder %s is too long for a socket: set TMPDIR to a short folder, such as /tmp'
        % tempfile.gettempdir()
    )


class Session:
    """One agent run's socket. Use as a context manager; `path` is the socket the agent gets."""

    def __init__(self, relay, ident, workdir):
        self.relay, self.ident, self.workdir = relay, ident, str(workdir)
        self.dir = short_folder('sfkr-')  # short: unix socket paths are limited to about 100 bytes
        os.chmod(self.dir, 0o700)
        self.path = os.path.join(self.dir, 'relay.sock')
        self.calls = []
        self.heard = set()  # header names already noted
        self.hosts = ()  # hosts besides sandbox.network_allow the proxy reaches for this run (its own model tool's)
        self.closed = False
        self.conns = set()
        self._lock = threading.Lock()
        session = self

        class Handler(socketserver.StreamRequestHandler):
            timeout = IDLE  # every read and write on the connection; a stalled agent cannot hold a thread for ever

            def handle(self):
                if not session._enter(self.request):
                    return
                try:
                    session._serve(self.rfile, self.wfile, self.connection)
                finally:
                    session._leave(self.request)

        self.server = socketserver.ThreadingUnixStreamServer(self.path, Handler)
        self.server.daemon_threads = True
        os.chmod(self.path, 0o666)  # the sandbox user differs from the runner's; the directory is the guard
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *a):
        """Revoke: no new connection, no further call on an open one, and every open connection cut."""
        with self._lock:
            self.closed = True
            conns = list(self.conns)
        self.server.shutdown()
        self.server.server_close()
        for c in conns:
            try:
                c.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        shutil.rmtree(self.dir, ignore_errors=True)

    def _enter(self, conn):
        with self._lock:
            if self.closed or len(self.conns) >= CONNECTIONS:
                return False
            self.conns.add(conn)
            return True

    def _leave(self, conn):
        with self._lock:
            self.conns.discard(conn)

    def _dropped(self, names):
        """Note each request header the relay did not forward, by name, once in the session's call log."""
        for n in names:
            if n not in self.heard:
                self.heard.add(n)
                self.calls.append({'op': 'model-dropped', 'header': n, 'at': fmt(now())})

    def _check_open(self):
        if self.closed:
            raise Refused('this run has ended: its relay session is closed')

    def _serve(self, rfile, wfile, conn=None):
        req = None
        try:
            first = rfile.readline(MAX)
            if first[:8] in (b'CONNECT ', b'GET http', b'POST htt', b'HEAD htt', b'PUT http'):
                self._check_open()
                self.calls.append({'op': 'connect', 'at': fmt(now()), 'agent': self.ident.agent})
                self.relay.connect(first, rfile, wfile, conn, self.hosts)
                return
            req = json.loads(first or b'null')
            if not isinstance(req, dict):
                raise Refused('a request is one JSON object on one line')
            self._check_open()
            self.calls.append({'op': req.get('op'), 'at': fmt(now()), 'agent': self.ident.agent})
            if req.get('op') == 'model':
                named = req.get('provider')
                if not isinstance(named, str) or (
                    self.ident.providers is not None and named not in self.ident.providers
                ):
                    raise Refused("this run's role does not use that model")  # another role's key is not this run's
                self.relay.model(rfile, wfile, req.get('provider'), self._check_open, self._dropped)
                return
            res = dict(self.relay.handle(self.ident, self.workdir, req), ok=True)
        except (Refused, FactoryError, ValueError, OSError, http.client.HTTPException) as e:
            if isinstance(req, dict) and req.get('op') == 'model':
                self.calls.append({'op': 'model-refused', 'at': fmt(now()), 'why': str(e)[:160]})  # never body or key
                body = ('relay refused: %s\n' % e).encode()
                head = 'HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: %d\r\n\r\n' % len(body)
                try:
                    wfile.write(head.encode() + body)
                except OSError:
                    pass
                return
            res = {'ok': False, 'error': str(e)}
        try:
            wfile.write((json.dumps(res) + '\n').encode())
        except OSError:
            pass


RELAY_NOTE = (
    '\n\nThis run has no GitHub token and no model key: the factory relay acts for you as {account}. Use '
    '`{client} push` instead of git push (it pushes your HEAD to {branch}); `{client} pr --title "<title>" '
    '--body-file <file>` instead of gh pr create; `{client} review --pr <n> --head <sha> --event APPROVE|'
    'REQUEST_CHANGES --body-file <file>` instead of gh api .../reviews; `{client} api <path> [--accept <type>]` to '
    'read GitHub (paths under repos/{repo}/; `--accept application/vnd.github.diff` on a pull request gives its '
    'diff).'
)


def agent_env(cfg, sock, client_dir=None, only=None):
    """The agent's environment under the relay: the base allowlist, no token and no model key (placeholders), the
    socket, and a git that has no credential helper."""
    secrets = secret_names(cfg)
    allowed = [k for k in cfg.get('agent_env', []) if not str(k).startswith('FACTORY_') and not secret_like(k)]
    env = clean_env([k for k in allowed if k not in secrets])
    for k in secrets:
        env.pop(k, None)
    from . import sandbox

    provs = providers(cfg) if sandbox.access(cfg) == 'relay' else {}  # on a sign-in the tool calls its own service
    provs = {k: v for k, v in provs.items() if only is None or k in only}  # the providers of this run's tool
    env.update(
        FACTORY_RELAY=sock,
        FACTORY_RELAY_MODELS=json.dumps(
            {k: {'env': p['base_env'], 'path': p.get('base_path', '')} for k, p in provs.items()}
        ),
        GIT_CONFIG_COUNT='1',
        GIT_CONFIG_KEY_0='credential.helper',
        GIT_CONFIG_VALUE_0='',
        GIT_TERMINAL_PROMPT='0',
        FACTORY_MAIN=cfg['main'],
    )
    git_settings(env, *AGENT_GIT)  # no repacking or maintenance started in the background by its git
    for p in provs.values():  # the placeholder key: CLIs refuse to start without one (a sign-in has no key at all)
        env.setdefault(p['key_env'], PLACEHOLDER)
    return env


def commit_identity(cfg, key):
    """Commits carry the role's account (as agents.role_env sets them), never the machine's git identity."""
    login = cfg['accounts'].get(key) or key
    email = (cfg.get('commit_emails') or {}).get(key) or '%s@users.noreply.github.com' % login
    return dict(GIT_AUTHOR_NAME=login, GIT_COMMITTER_NAME=login, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)


def card_of(log_dir):
    """The runner names an agent's log directory after its card (`.factory/runs/<n>`): the identity comes from the
    runner, never from the agent."""
    name = Path(log_dir).name
    if not name.isdigit():
        raise FactoryError('cannot tell the card from %s' % log_dir)
    return int(name)


def launcher(cfg, root, relay=None, wrap=None, cardless=False):
    """A drop-in for agents.launch: the same (cfg, role, text, cwd, log_dir) -> (ok, log), with the agent behind
    the relay. `wrap(argv, env, session, cwd, note)` -> (argv, env, note, done) lets the sandbox put it in
    a container; `done(result)` runs after the agent whatever happened and returns why the run failed (or '').
    `cardless`: the runs serve no card (the analysis of the code), so their identity has no branch and acts on
    nothing in the repository, whatever their log folder is named."""
    rl = relay or Relay(cfg, root)

    def launch(cfg, role, text, cwd, log_dir):
        from . import agents, sandbox

        sandbox.require(cfg, wrap is not None)  # the one guard: real work starts an agent only inside the sandbox
        root, task = agents.project_of(cwd), agents.task_scope(cfg, role, cwd, agents.project_of(cwd))
        model = agents.model_for(cfg, role, bool(task.get('risky')))  # as a launch without the relay
        rt = adapters.for_model(model)
        with rl.open(None if cardless else card_of(log_dir), role, cwd, flow.family(cfg, role)) as s:
            bound = run_providers(cfg, model)
            s.ident.providers = None if bound is None else frozenset(bound)  # this run's tool's providers only
            client = 'python3 %s' % CLIENT
            note = RELAY_NOTE.format(
                account=s.ident.account, client=client, branch=s.ident.branch or '(none)', repo=cfg['repo']
            )
            run_dir = agents.run_dir_for(log_dir, role)  # the run's own folder, as outside a box: the log is in it
            pfile = None
            if rt.mode == 'file':  # the tool reads its prompt from a file: a private one in the run's own folder
                pfile = run_dir / 'prompt.txt'
                pfile.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(str(pfile), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    f.write(text + note)
            cmd = rt.command(text + note, str(pfile) if pfile else None)  # as a launch without the relay
            cmd = cmd + agents.hook_args(rt)  # and with the guard's hook where a flag wires it
            argv = [sys.executable, '-I', str(CLIENT), 'run', '--'] + list(cmd)
            env = agent_env(cfg, s.path, only=s.ident.providers)
            env.update(commit_identity(cfg, s.ident.key))
            env.update(agents.safety_env(cfg, role, cwd, root, run_dir, task))  # the hook's
            done = None
            if wrap:
                argv, env, note, done = wrap(argv, env, s, cwd, note, pfile)
            r = None
            try:
                r = adapters.run_tracked(
                    argv,
                    cwd=str(cwd),
                    env=env,
                    stdin=text + note if rt.mode == 'stdin' else None,
                    timeout=cfg['agent_timeout_minutes'] * 60,
                )  # in its own group, so an interrupt of the runner stops it (adapters.guard)
            finally:
                if pfile:  # the prompt is in the log: the private copy does not stay (before done, which may raise)
                    pfile.unlink(missing_ok=True)
                extra = done(r) if done else ''
            calls = list(s.calls)
        log = run_dir / 'agent.log'
        textio.write_text(
            log,
            '$ %s\nexit %d\n%s--- relay calls\n%s\n--- prompt\n%s\n--- stdout\n%s\n--- stderr\n%s\n'
            % (' '.join(argv), r.returncode, extra, json.dumps(calls), text + note, r.stdout, r.stderr),
        )
        return r.returncode == 0 and not extra, log

    return launch


def call(sock, req, timeout=600):
    """Client side, for tests and the kit's own tools: one request, one JSON answer."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(sock)
    try:
        s.sendall((json.dumps(req) + '\n').encode())
        buf = b''
        while not buf.endswith(b'\n'):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf or b'{}')
    finally:
        s.close()


def status_line(cfg):
    """For doctor."""
    if not enabled(cfg):
        return (
            'info    Agents keep their GitHub token and model key to themselves: what the token allows is '
            'the real limit on what an agent can do. Turn on the relay so agents hold none (relay: true).'
        )
    if sandboxed(cfg):
        return 'ok      The relay is on: agents hold no GitHub token or model key, and they run in the sandbox'
    return (
        'ok      The relay is on: agents hold no GitHub token or model key. They still run as you, so this keeps '
        'tokens out of their reach but is not a wall.'
    )
