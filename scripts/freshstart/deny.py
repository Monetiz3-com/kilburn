"""freshstart.deny: the one list of commands an agent's guard refuses by default, and the reading of an entry. It is
written once; the guard (`sfk.hook`) asks `refusal` and refuses with the sentence it returns, and the setting
`agent_deny` adds the project's own entries to this list.

An entry is a program (or `a|b` programs) and what it refuses, in words:
  `aws`                  the program, whatever it is told, unless the operation itself is a read form (below)
  `kubectl apply|delete` the program with any one of those words among its arguments (a flag counts as a word)
  `ssh *`                the program, always
  `rsync remote`         the program with an argument that names another computer (`host:path`)
  `claude model`         a model tool: refused unless it is only asked for `--version` or `--help`
  `HOME=`                a command that sets the variable (with `env`, `export` or in front of any command) to
                         anywhere but a temp folder

A bare program reads in the POSITION of the operation, never as "a reading word somewhere": for the programs in READS
only the verbs that table lists are allowed (the verb after the program's own options), for a cloud program the
service and then the operation must be a read form (`ls`, `list*`, `describe*`, `get*`, `show`), and one that reads a
secret value (SECRET, FLAGS) is refused although it only reads. A word right after an option is taken as that
option's value, so it is never the verb; a flag the kit does not know (BOOLS) swallows the word after it, which only
refuses more. What it covers: those commands, run by name, by a link to the program (the name is resolved through
links) or behind `sh -c`, `env`, `sudo` and the like (the guard unwraps them). What it does not: a program the list
does not name, a script or an interpreter's one-liner that runs one inside (the sandbox and the owner's cloud
permissions are the authority there), and, for a cloud program other than `aws`, a change whose verb no word of
CHANGE names and that stands before a read word."""

import os
import re
import shlex
import shutil
from pathlib import Path
from urllib.parse import urlsplit

PUBLISH = (
    r'nx ~(?:^|\s)release(?:\s|$)|(?:^|\s)publish(?:\s|$)|=publish',
    r'turbo ~(?:^|\s)publish(?:\s|$)|=publish',
    'changeset publish',
    'semantic-release|release-it|np|surge|gh-pages|ftp|lftp|ncftp|ncftpput *',
    'lerna|bun|npm|yarn|pnpm publish|pub',  # a database shell and `docker run` are the owner's own additions
    'deno|jsr publish',
    r'python|python3|py ~\bsetup\.py\b.*\b(?:upload|register)\b',
    'lerna version',
    'cargo publish|release|login|yank|owner',
    'rake release',
    'gem push|yank|owner|signin',
    'npm|yarn|pnpm dist-tag|tag|deprecate|unpublish|owner|access|token|login|adduser|logout',
    'poetry|uv|flit|hatch|pdm|maturin|twine publish|upload',
    'mvn|mvnw deploy|release:prepare|release:perform',
    r'gradle|gradlew ~(?<![\w-])(?:[\w-]+:)*publish(?!\w*ToMavenLocal)\w*',
    'sbt publish|publishSigned|ci-release',
    r'dotnet ~(?:^|\s)nuget\s+(?:push|delete)(?:\s|$)',
    'nuget push|delete',
    r'pod ~(?:^|\s)(?:trunk|repo)\s+push(?:\s|$)',
    r'dart|flutter ~(?:^|\s)pub\s+publish(?:\s|$)',
    'mix hex.publish|hex.owner|hex.retire',
    'cabal upload',
    r'hub|glab ~\brelease\s+(?:create|upload|delete|edit)\b',
    'lein deploy|release|push',
    r'rebar3 ~\bhex\s+(?:publish|cut|owner|retire)\b',
    'choco push|apikey',
    'anaconda|conda|rattler-build upload',
    r'jf|jfrog ~(?:^|\s)(?:rt\s+)?(?:u|upload|delete|del|go-publish)(?:\s|$)',
    'appcenter distribute|codepush',
    'jreleaser release|publish|full-release|deploy|upload|announce',
    'vsce|ovsx publish',
    'snapcraft upload|release|promote',
    'conan upload',
    'docker|podman|docker-compose|buildah|crane|oras|nerdctl push',
    r'docker|podman|nerdctl ~\btrust\s+(?:sign|revoke)\b',
    r'docker|podman|docker-compose|buildah|nerdctl ~(?:^|\s)--push(?:\s|=|$)|type=registry',
    r'skopeo ~\b(?:copy|sync)\b.*docker://|(?:^|\s)delete(?:\s|$)',
    'ko publish',
    'cosign sign|sign-blob|attest|attach',
    'vercel|now',
    'expo|expo-cli publish|upload|submit',
    r'eas ~(?:^|\s)(?:submit|update|deploy)(?:\s|$)|(?:^|\s)build(?:\s|$)(?!.*--local)',
    'fastlane',
    r'xcrun ~\b(?:altool|notarytool)\b',
    'skaffold run|deploy|dev|apply|delete',
    'argocd',
    'flux',
    'goreleaser',
    r'ansible-playbook ~^(?!.*--(?:syntax-check|list-tasks|list-hosts|list-tags|version|help))',
    'railway up|deploy|redeploy|down',
    'render deploy',
    r'dokku ~^(?!(?:--version|version|help|apps:list|apps:report|logs|ps:report)(?:\s|$))',
    r'cap|capistrano ~(?:^|\s|:)deploy',
    r'kamal|mrsk ~(?:^|\s)(?:deploy|setup|redeploy|rollback|remove|accessory|registry|push|prune|lock)(?:\s|$)',
    'rclone remote',
)
DEFAULT = (
    'aws|gcloud|gsutil|bq|az|doctl|heroku|flyctl|fly|netlify|wrangler|firebase|eksctl|ibmcloud',
    'terraform|tofu',
    'kubectl',
    'helm',
    'pulumi',
    'cdk',
    'sam',
    'serverless|sls',
    'amplify',
    'sst',
    'cdktf',
    'supabase',
    'prisma',
    'drizzle-kit',
    'psql|mysql|mongosh|mongo|redis-cli|usql|pgcli|mycli|mysqlsh|cockroach|clickhouse-client|clickhouse|cqlsh|'
    'sqlcmd|sqlplus remotedb',  # a client given a host that is not this computer
    'pg_restore|pg_dump|pg_dumpall|pg_basebackup|createdb|createuser|reindexdb|vacuumdb|clusterdb|mysqldump|'
    'mysqlimport|mysqlpump|mongodump|mongorestore|mongoexport|mongoimport|redis-dump remotedb',
    *PUBLISH,  # publishing and deploying: the groups are in the page
    'dropdb|dropuser|pg_dropcluster *',
    'mysqladmin drop',
    'ssh *',  # a bare program on `agent_deny` lets a command that only reads through; these never run
    'scp *',
    'sftp *',
    'rsync remote',
    'HOME=',
    'codex|claude model',  # an agent does not start another model tool: it would run with no guard of its own
)
PROGRAMS = {n for e in DEFAULT if '=' not in e.split()[0] for n in e.split()[0].split('|')}  # the names the list holds
# the verbs an agent may run of a program that has verbs, one table: `verb:sub|sub` is a verb that is read only with
# that word right after it. Everything else of that program is refused.
READS = {
    'terraform|tofu': 'version help validate fmt plan providers graph',
    'kubectl': 'get describe logs top explain api-resources api-versions version config:view|get-contexts',
    'helm': 'list ls status get show template lint version search help',
    'pulumi': 'preview stack:ls|list|output config:get about version whoami help',
    'cdk': 'list ls synth diff doctor docs version help',
    'sam': 'validate build list logs version help',
    'serverless|sls': 'info print package logs version help',
    'vercel|now': 'build help version whoami ls list inspect logs',
    'fastlane': 'test lanes env help version',
    'argocd': 'version help app:list|get|diff|history|manifests|resources|logs proj:list|get cluster:list repo:list',
    'flux': 'version help check get logs events tree trace stats export diff',
    'goreleaser': 'check build healthcheck help version jsonschema completion',
    'amplify': 'status help version',
    'sst': 'diff version help',
    'cdktf': 'synth diff get list version help',
    'supabase': 'status help db:diff|lint migration:list projects:list functions:list branches:list',
    'prisma': 'generate validate format version help migrate:status',
    'drizzle-kit': 'generate check help version',
}
# the flags that change where a request goes or whose sign-in it carries (a program here is refused when it carries
# one: `--flag value`, `--flag=value`, a short form with its value attached, or the start of a long one), and the
# variables, in front of the command, that do the same
SENDS = {
    'kubectl': '--server -s --kubeconfig --token --certificate-authority --insecure-skip-tls-verify --as --as-group '
    '--as-uid --cluster --context --user --client-certificate --client-key --tls-server-name --username --password',
    'helm': '--kube-apiserver --kubeconfig --kube-token --kube-ca-file --kube-context --kube-as-user --kube-as-group '
    '--kube-tls-server-name --kube-insecure-skip-tls-verify --registry-config --repository-config',
    'aws': '--endpoint-url --ca-bundle --no-verify-ssl --profile',
    'gcloud': '--access-token-file --impersonate-service-account',
    'supabase': '--linked',
    'doctl': '--api-url --access-token -t --context --config',
    'fly|flyctl|vercel|netlify|wrangler|firebase': '--token --access-token --auth -t',
    'gsutil': '-o',
    'bq': '--bigqueryrc -bigqueryrc --api -api --credential_file -credential_file --service_account_credential_file '
    '-service_account_credential_file',
}
PLAIN = (
    '--context',
    '--cluster',
    '--user',
    '--kube-context',
    '--profile',
)  # these pick a name the sign-in file already holds
# in a command line that runs one of these programs: a variable of ENVS (named or built up: `export "KUBE"CONFIG=`,
# `export $K=`), a variable that sends the traffic through another host or runs other code inside the program (SEEN),
# or a file read into the shell (`source`, `.`), is refused wherever in the line it stands
ENVS = re.compile(
    r'KUBE|HELM_|AWS_ENDPOINT_URL|AWS_CONFIG_FILE|AWS_SHARED_CREDENTIALS_FILE|AWS_CA_BUNDLE|PULUMI_BACKEND_URL|'
    r'PULUMI_CONFIG|TF_CLI|TF_DATA|TF_PLUGIN|TF_LOG_PATH|GOOGLE_APPLICATION_CREDENTIALS|CLOUDSDK_|AZURE_CONFIG_DIR'
)
SEEN = re.compile(
    r'(?<![A-Za-z0-9_])((?i:https?_proxy|all_proxy)|SSL_CERT_FILE|SSL_CERT_DIR|REQUESTS_CA_BUNDLE|CURL_CA_BUNDLE|'
    r'NODE_EXTRA_CA_CERTS|LD_PRELOAD|LD_LIBRARY_PATH|DYLD_\w+|PATH|PYTHONPATH|PYTHONSTARTUP|NODE_OPTIONS|NODE_PATH|'
    r'GIT_SSH|GIT_SSH_COMMAND)\+?='
)
BUILT = re.compile(
    r'\$\{?\w+\}?=|\b(?:export|declare|typeset|readonly|printf -v|read)\s+(?:-\S+\s+)*[^\s=]*[$`\'"]|'
    r'(?:^|[;&|(]\s*)(?:source|\.)\s+\S'
)
# the flags whose value is a file or folder the program writes, judged by the guard's own check of a write; and
# `terraform fmt`'s paths and the output file of an `aws` `get-*` operation
WRITES = {
    'terraform|tofu': '-out -generate-config-out -state-out -chdir',
    'helm': '--output-dir --destination --repository-cache',
    'pulumi': '--file --save-plan',
    'kubectl': '--cache-dir --log-file --log-dir --profile-output',
    'cdk': '-o --output',
    'sam': '--build-dir --cache-dir',
    'serverless|sls': '--package',
}
INIT = ('-backend=false', '-input=false', '-no-color', '-upgrade=false')  # the one form of `init` that runs
# where the tools this list names (and the package tools and the ones that push images) keep a sign-in in the home
# folder, by kind: the guard refuses a read of each (`sfk.hook`, through HOME_RX) and the note about what an agent on
# this computer could read lists them, so there is one spelling of the names
HOME_FOLDERS = (
    ('cloud', ('.aws', '.config/gcloud', '.azure', '.config/doctl', '.fly', '.config/netlify', '.bluemix')),
    ('cluster', ('.kube', '.terraform.d')),
    ('package', ('.npmrc', '.pypirc', '.cargo/credentials.toml', '.gem/credentials', '.m2/settings.xml')),
    ('container', ('.docker/config.json', '.config/containers/auth.json')),
)
# the same places as one piece of the guard's pattern for a credential path: the place and everything under it
HOME_RX = '|'.join(re.escape(n) + r'(?:/[^\s\'";|&)<>]*)?' for _kind, names in HOME_FOLDERS for n in names)
LOCAL = ('', 'localhost', '127.0.0.1', '::1', '0.0.0.0')  # the hosts that are this computer
NOBARE = ('vercel', 'now', 'fastlane')  # tools that deploy when they are run with nothing
TEMP = ('/tmp/', '/var/tmp/', '/private/tmp/')  # a home moved into a temp folder is a test's scratch home
READ = re.compile(r'^(describe|get|list|show|ls|view|version|help|whoami)(-|$)')
MORE = re.compile(r'^(status|info|logs|head|cat|du|stat|hash)(-|$)')  # other cloud tools' own words for reading
NAMED = ('logs tail', 'logs filter-log-events')  # `aws` operations that read and are not read forms
CHANGE = re.compile(
    r'(^|-)(create|delete|remove|rm|put|update|run|start|stop|terminate|deploy|apply|destroy|attach|modify|invoke|'
    r'publish|login|export|print|configure|set|cp|mv|sync|reboot|import|enable|disable|execute|credentials?|token|'
    r'password|secret)|(^|-)(add|access|decrypt|detach|insert|patch|purge|resize|reset|restart|move|rotate|revoke|'
    r'grant|submit|cancel|ssh|scp|upload|download|push|pull|restore|install|upgrade|copy|tag|untag|label|replace|'
    r'scale|bind|unbind|register|deregister|approve|send|build|trigger|write|release|lock|unlock|sign|encrypt)(-|$)'
)
# a read that gives a secret value: `get-secret-value`, `get-login-password`, `get-session-token`, `get-credentials`,
# `get-authorization-token`, `get-password-data`, `get-access-token`, `configure`, `keyvault secret show`,
# `storage account keys list`, `config appsettings list`, `show-connection-string`
SECRET = re.compile(
    r'(^| )(get-[\w-]*(token|password|credential|secret-value|access-details)|configure|keyvault secret|keys|'
    r'appsettings|[\w-]*connection-string)( |$)'
)
FLAGS = re.compile(r'--(show-secrets|raw|with-d\w*|decrypt\w*|cli-input\w*)')  # decrypts, or hides what it asks for
BOOLS = frozenset(
    '--help -h -help --version -version --debug --verbose --quiet -q --json --no-color --non-interactive --emoji '
    '--no-paginate --no-sign-request --no-verify-ssl --no-cli-pager --cli-auto-prompt --no-cli-auto-prompt '
    '--insecure-skip-tls-verify --disable-compression --warnings-as-errors --logtostderr --skip-update-check '
    '--disable-integrity-checking --trace --strict --log-http'.split()
)  # flags that take no value: any other flag takes the word after it
REMOTE = re.compile(r'^(?!/|\.)(?:[\w.-]+@)?[\w.-]+:(?!//)\S')  # host:path, user@host:path (not a URL or a local path)
SAY = "%s is on the list of commands an agent does not run (the setting agent_deny holds the project's own additions)"


def _positional(args):
    return [a for a in args if not a.startswith('-')]


def _words(args):
    """The words that are not flags nor a flag's value (a flag not in BOOLS, without `=` or a short attached value,
    takes the next word)."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a[:1] == '-' and a != '-':
            skip = '=' not in a and a not in BOOLS and (a[:2] == '--' or len(a) == 2)
        else:
            out.append(a)
    return out


def _names(argv0, cwd=''):
    """The name of the program as typed, and the name of what a link or the search path leads to."""
    path = argv0 if '/' in argv0 else shutil.which(argv0)
    names = {os.path.basename(argv0).lower()}
    return names | {os.path.basename(os.path.realpath(os.path.join(cwd, path))).lower()} if path else names


def _flag(a, flags, abbrev=False):
    """Is `a` one of `flags` (or, for a parser that allows it, the start of a long one)?"""
    n = a.partition('=')[0]
    short = n[:1] == '-' and n[1:2] != '-' and n[:2] in flags  # `-shttps://host`: the value attached
    return n in flags or short or (abbrev and n[:2] == '--' and len(n) > 3 and any(f.startswith(n) for f in flags))


def _sends(args, flags, abbrev):
    """Does a flag change where the request goes or whose sign-in it carries? (`--context c` only names an entry.)"""
    for i, a in enumerate(args):
        n, eq, v = a.partition('=')
        v = v if eq else (args[i + 1 : i + 2] or [''])[0]
        if _flag(a, flags, abbrev) and not (n in PLAIN and v and '/' not in v):
            return True
    return False


def _reads(name, table, args):
    """'' when this program, so told, only reads; else `secret` (it reads a secret value), `send` (it names where the
    request goes or whose sign-in it carries) or `change`."""
    p, chain = _words(args), []
    sends = next((v for k, v in SENDS.items() if name in k.split('|')), '').split()
    if _sends(args, sends, name == 'aws'):
        return 'send'
    bare = not p and (all(a in BOOLS for a in args) or args in (['-v'], ['-V']))  # no verb: only a help or version flag
    bare = bare and not (name in NOBARE and not args)  # a bare call of these deploys
    if table:  # a program with verbs: the verb (and the word after it, where the table has one) is in the table
        top = {t.partition(':')[0]: t.partition(':')[2].split('|') for t in table.split()}
        ok = bare or bool(p) and p[0] in top and (top[p[0]] == [''] or p[1:2] and p[1] in top[p[0]])
        if name in ('terraform', 'tofu') and p == ['init']:  # only the form that reads no remote state and no sign-in
            ok = '-backend=false' in args and all(a == 'init' or a in INIT or a.startswith('-chdir=') for a in args)
        chain = ['secret'] * (name == 'kubectl' and p[:1] == ['get'] and any('secret' in a.lower() for a in args))
    elif name == 'aws':  # the service, then the operation
        ok, chain = (
            bare or p[:1] == ['help'] or len(p) > 1 and bool(READ.match(p[1]) or ' '.join(p[:2]) in NAMED),
            p[:2],
        )
    else:  # the first word that is a read form, with no word of a change before it
        ok = bare
        for i, w in enumerate(p[:5]):
            if READ.match(w) or MORE.match(w):
                ok, chain = True, p[: i + 1]
                break
            if CHANGE.search(w):
                break
    if SECRET.search(' '.join(chain)) or 'secret' in chain or any(FLAGS.match(a) for a in args):
        return 'secret'
    return '' if ok and (table or not any(CHANGE.search(a) for a in _positional(args))) else 'change'


def _remote(name, args, line):
    """Does a database program's command line name a host that is not this computer (`-h`, `--host`, `-S`, a URI,
    `host=`, `user@host`, a `host:port/db` or `host.name` word for `mongosh`, `cqlsh HOST`, a variable in front), or use
    a variable or a substitution as the connection (a word that is no flag's value, `-d`, `-u` of `redis-cli`, `--uri`,
    `--url`, `--db-url`)?"""
    hosts, pos = re.findall(r'\b(?:PGHOST|PGHOSTADDR|PGSERVICE|MYSQL_HOST)=(\S*)', line), _words(args)
    conn = pos[:1] if name == 'cqlsh' else pos
    for i, a in enumerate(args):
        n, eq, v = a.partition('=')
        v = v if eq else (args[i + 1 : i + 2] or [''])[0]
        if n in ('-h', '--host', '--hostname'):
            hosts.append(v)
        elif n == '-S' and name == 'sqlcmd':
            hosts.append(re.sub(r'^\w+:|,.*', '', v))  # `tcp:host,1433`
        elif a[:2] == '-h' and a[:3] != '--' and a != '-help':
            hosts.append(a[2:])  # `-hHOST`
        conn += [v] * (n in ('-d', '--dbname', '--uri', '--url', '--db-url') or n == '-u' and name == 'redis-cli')
        hosts += re.findall(r'[\w+.-]+://(?:[^@/\s]*@)?(\[[^\]]+\]|[^:/?\s]*)', a) + re.findall(
            r'host(?:addr)?=(\S+)', a
        )
        if name in ('sqlplus', 'mysqlsh'):
            hosts += re.findall(r'@([\w.-]+)', a)
        if name in ('mongosh', 'mongo') and a[:1] != '-' and '://' not in a and re.search(r'[:/.]', a) and '=' not in a:
            hosts.append(re.split('[:/]', a)[0])  # `host:port/db`, a dotted name
    if name == 'cqlsh' and pos:
        hosts.append(pos[0])
    hosts += ['$'] * any('$' in w or '`' in w for w in conn)  # a variable or a substitution: not known
    return any(h.strip('[]').lower() not in LOCAL and h[:1] != '/' for h in hosts)


def _targets(name, args):
    """The files and folders this read would write."""
    flags, p = next((v for k, v in WRITES.items() if name in k.split('|')), '').split(), _words(args)
    out = [
        v if eq else (args[i + 1 : i + 2] or [''])[0]
        for i, a in enumerate(args)
        for n, eq, v in [a.partition('=')]
        if n in flags
    ]
    if name in ('terraform', 'tofu') and p[:1] == ['fmt']:  # its paths are rewritten
        out += p[1:]
    if name == 'aws' and p[1:2] and p[1][:4] == 'get-':  # a word after the operation is the file it writes
        out += p[2:]
    return [t for t in out if t]


def _shadowed(name, line):
    """Is the program redefined in the line that runs it (a function, an alias, a `hash -p` path, `enable -f`), or is
    a function named by a variable, which may be it?"""
    n = re.escape(name)
    return bool(
        re.search(
            r'\bfunction\s+(?:%s\b|[$`])|(?<![\w-])%s\s*\(\s*\)|\bhash\s+-p\s+\S+\s+%s\b|\balias\s+(?:-\S+\s+)*%s=|'
            r'\benable\s+(?:-\S+\s+)*\S+\s+%s\b|[$]\{?\w+\}?\s*\(\s*\)' % ((n,) * 5),
            line,
        )
    )


def _hit(entry, words, argv, names=(), cwd='', ctx=None, cmd=''):
    """The sentence that refuses this command for this entry, or ''."""
    prog, _, rest = entry.partition(' ')
    if prog.endswith('='):  # a variable set: in front of the command, or after env, export, declare
        return SAY % ('`%s`' % entry) * any(w.startswith(prog) and not w[len(prog) :].startswith(TEMP) for w in words)
    names = set(names) or ({os.path.basename(argv[0]).lower()} if argv else set())
    if not argv or not names & set(prog.split('|')):
        return ''
    name, args = min(names & set(prog.split('|'))), argv[1:]
    key, line = next((k for k in READS if name in k.split('|')), ''), re.sub(r'[\'"\\]', '', cmd or ' '.join(words))
    shown = re.sub(r'[^\w./:@=+ -]', '?', ' '.join([name] + _words(args)[:2]))[:60]  # as printed: plain characters
    if rest == 'model':  # an agent does not start another model tool: it would run with no guard of its own
        why = 'an agent does not start another model tool (only --version and --help)'
        how = not (args and all(a in ('--version', '--help', '-h') for a in args))
    elif rest == 'remotedb':
        why, how = 'it reaches a database on another computer, which an agent does not', _remote(name, args, line)
    elif not rest:
        reads = ', '.join(
            t.replace(':', ' ').split('|')[0] for t in READS.get(key, 'ls list* describe* get* show').split()[:5]
        )
        why = 'for %s an agent may only read (%s)' % (name, reads)
        how = (
            _reads(name, READS.get(key, ''), args)
            or 'send' * (name == 'supabase' and _remote(name, args, line))
            or 'send'
            * bool(ENVS.search(line) or SEEN.search(line) or BUILT.search(cmd or line) or _shadowed(name, line))
        )
        bad = [] if how or not ctx else _targets(name, args)
        if bad:  # the guard's own check of a write: inside the work area or a temp folder, or refused
            from sfk import hook  # not at the top: the guard imports this module

            bad = [t for t in bad if hook.check_write(t, cwd, ctx)]
        how = how or 'write' * bool(bad)
        why = {
            'secret': 'it reads a secret value, which an agent does not',
            'send': 'it names where the request goes, whose sign-in it carries or what runs inside it, which an agent '
            'does not set',
            'write': 'it would write %s, where an agent may not write'
            % re.sub(r'[^\w./:@=+-]', '?', ' '.join(bad))[:60],
        }.get(how, why)
    else:
        hit = rest == '*' or any(a in rest.split('|') for a in args)
        if rest[:1] == '~':  # a pattern over the arguments, as one line
            hit = bool(re.search(rest[1:], ' '.join(args)))
        return (
            SAY
            % ('`%s`' % (shown if rest[:1] == '~' else entry))
            * (any(REMOTE.match(a) for a in args) if rest == 'remote' else hit)
        )
    return bool(how) * ('`%s` is refused: %s; ' % (shown, why) + SAY % 'it')


RUNTIME = re.compile(r'\$\(|`|\beval\b|\bsource\b|<<|(?:^|[;&|{]\s*)\$\w')  # a body that is built at run time
FILES = re.compile(r'(?<![\w])BASH_ENV=|--(?:rcfile|init-file)\b')  # files a shell reads by itself
SUBSTITUTED = re.compile(r'=["\']?[<>]\(')  # a value that is a file made by a process substitution (`NAME=<(...)`)
FILLED = re.compile(
    r'\b(?:printf\s+-v\s+|(?:read|mapfile|readarray)\s+(?:-\S+\s+)*)'
    r'(?:PATH|LD_PRELOAD|LD_AUDIT|LD_LIBRARY_PATH|DYLD_\w+|NODE_OPTIONS|PYTHONPATH|NODE_PATH|PYTHONSTARTUP|ZDOTDIR|BROWSER|'
    r'GIT_SSH_COMMAND|GIT_SSH|GIT_EXEC_PATH|PERL5OPT|RUBYOPT|BASH_ENV|ENV)\b'
)  # such a variable filled from what a command prints or a line reads
TOOLONG = 'the command line is too long to read'  # what unwrap hands back when it gives up
BRACE = re.compile(r'\{[^{}\s]*,[^{}\s]*\}|\{[^{}\s]*\.\.[^{}\s]*\}')  # a brace expansion: `{aws,}`, `a{w,x}s`
NPMRUNS = re.compile(
    r'(?i)(?:\b(?:npm|pnpm|yarn)_config_|\bYARN_)(?:script_shell|node_options|onload_script|git|yarn_path)=|'
    r'--(?:config\.)?(?:script-shell|onload-script|node-options|git)\b|'
    r'\bconfig\s+set\s+(?:script-shell|node-options|onload-script|git|yarn-?path|npm-?script-?shell)\b'
)  # settings of a package manager that run a program
PS4 = re.compile(r'\bPS4=[^\n;]*(?:\$\(|`)')  # a prompt that runs a command at every traced line
TRACE = re.compile(r'(?:^|\s)-\w*x\b|\bxtrace\b')
FILE_NAMES = (
    'userconfig|globalconfig|shell|editor|browser|node-gyp|init-module|prefix|pnpmfile|global-pnpmfile|use-yarnrc|'
    'preload|require|import|loader|experimental-loader|env-file|config|scriptShell|plugins|yarn-?path'
)  # what makes a package manager, node or bun load a file of the agent's choosing
CONFIG_SET = (
    r'\bconfig\s+' + 'set' + r'\s+'
)  # (built in parts: a test reads whole strings for words that send the owner to a file)
SET_VERSION = r'\b' + 'set' + r'\s+version|\bpolicies\s+' + 'set' + '-version'
LOADFLAG = re.compile(
    r'(?<![\w-])(?:--(?:%s)(?:=|\s+)|-r\s+)("[^"]*"|\'[^\']*\'|\S+)|%s(?:%s)\s+("[^"]*"|\'[^\']*\'|\S+)|'
    r'(?:%s)\s+(\S+)|--config\.(?:%s)=("[^"]*"|\'[^\']*\'|\S+)'
    % (FILE_NAMES, CONFIG_SET, FILE_NAMES, SET_VERSION, FILE_NAMES)
)
LOADENV = re.compile(
    r'(?<![\w])(?P<n>NODE_OPTIONS|LD_PRELOAD|LD_AUDIT|ZDOTDIR|BROWSER|SHELL|PROMPT_COMMAND|PS1|LD_LIBRARY_PATH|PYTHONSTARTUP|PERL5OPT|RUBYOPT|GIT_SSH_COMMAND|GIT_SSH|'
    r'GIT_EXEC_PATH|PYTHONPATH|NODE_PATH|PATH|DYLD_\w+|BUN_OPTIONS|YARN_PLUGINS|YARN_RC_FILENAME|(?i:(?:npm|pnpm|yarn)_config_'
    r'(?:userconfig|globalconfig|shell|editor|browser|node_gyp|init_module|prefix|pnpmfile|global_pnpmfile|plugins)))'
    r'\+?=(?P<v>"[^"]*"|\'[^\']*\'|\S*)'
)
ENDS = ';&|)'  # what may stand glued to the end of a value
SYSTEM = ('/usr/bin', '/bin', '/usr/local/bin', '/opt/homebrew/bin', '/usr/sbin', '/sbin', '/usr/local/sbin')
SOFT = ('BROWSER', 'SHELL', 'PROMPT_COMMAND', 'PS1')  # values that are often a program's name or a prompt
WHOLE = (
    'LD_PRELOAD',
    'LD_AUDIT',
    'ZDOTDIR',
    'PYTHONSTARTUP',
    'GIT_EXEC_PATH',
    'BROWSER',
    'SHELL',
    'PROMPT_COMMAND',
    'PS1',
)  # a value that is a path, bare or not
LISTS = ('PATH', 'LD_LIBRARY_PATH', 'PYTHONPATH', 'NODE_PATH')  # variables that hold a list of folders
REGISTRY = re.compile(
    r'(?i)(?:--(?:config\.)?registry(?:=|\s+)|--node-mirror(?:=|\s+)|'
    r'(?:config\s+)?set\s+(?:registry|npmRegistryServer)\s+|(?:npm|pnpm|yarn|bun)_config_registry=|BUN_CONFIG_REGISTRY=|'
    r'YARN_NPM_REGISTRY_SERVER=|(?:NVM_)?NODEJS_ORG_MIRROR=)["\']?([^\s"\']+)'
)
PIPINDEX = re.compile(  # where pip and uv look for packages: an index, a trusted host
    r'(?i)(?:--(?:extra-)?index-url(?:=|\s+)|--default-index(?:=|\s+)|--trusted-host(?:=|\s+)|'
    r'(?:config\s+)?set\s+(?:\w+\.)?(?:index-url|extra-index-url|trusted-host)\s+|'
    r'PIP_(?:INDEX_URL|EXTRA_INDEX_URL|TRUSTED_HOST)=|UV_(?:EXTRA_)?INDEX_URL=|UV_DEFAULT_INDEX=|'
    r'PIP_FIND_LINKS=(?=["\']?\w+://))["\']?([^\s"\']+)'
)
CALLED = r'(?:^\s*|[;&|({]\s*|\b(?:do|then|else)\s+)'  # where a command may begin
COMMANDARG = re.compile(CALLED + r'"?\$(?:[@*]|\{?[0-9]\}?)')  # a program from the arguments
OTHERPOS = re.compile(
    r'\$\*|\$\{[^}]*[@*0-9#]|\$[0-9#]|\bshift\b|\bset\s+--|(?<!")\$@|\beval\b|\bexec\b'
)  # not only "$@"
SCOPED = re.compile(
    r'(?:--|(?:config\s+)?set\s+)(@[\w.-]+):registry(?:=|\s+)["\']?([^\s"\']+)'
)  # a registry for one scope
POSITIONAL = re.compile(r'\$[@*]|\$\{?[0-9]\}?')  # a function's own arguments
TOODEEP = 'this command is too deeply nested to be judged: put it in a script file of the task, or split it'
SHELL = re.compile(r'\b(?:sh|bash|dash|ksh|zsh)\b')


def _mask(text):
    """`text` with what stands inside quotes made blank, so that what is only quoted is not read as code."""
    return re.sub(r"'[^']*'|\"[^\"]*\"", lambda m: ' ' * len(m.group()), text)


def _unsingle(text):
    """`text` with what stands inside single quotes made blank (inside double quotes a substitution still runs)."""
    out, quote = [], ''
    for c in text:
        quote = '' if c == quote == "'" else c if c in '\'"' and not quote else '' if c == quote == '"' else quote
        out.append(' ' if quote == "'" and c != "'" else c)
    return ''.join(out)


def _subs(text):
    """The commands inside `$(...)`, backticks and `<(...)` or `>(...)` that run, in double quotes too."""
    t = _unsingle(text)
    for m in re.finditer(r'(?<!\$\()(?:\$|[<>])\((?!\()', t):
        j, depth = m.end(), 1
        while j < len(t) and depth:
            depth += (t[j] == '(') - (t[j] == ')')
            j += 1
        yield text[m.end() : j - 1]
    yield from (text[m.start(1) : m.end(1)] for m in re.finditer(r'`([^`]*)`', t))


def _unquote(word):
    """`word` without one pair of quotes round it (`'rm -rf "$x"'` keeps the quotes inside)."""
    return word[1:-1] if len(word) > 1 and word[0] == word[-1] and word[0] in '\'"' else word


def _bodies(text):
    """(the text a function body, an alias value, a trap string or a substitution holds, its kind, the name it is
    defined by) for each one in `text` (not one that only stands inside quotes: `echo 'f(){ x; }'`)."""
    bare = _mask(text)
    for m in re.finditer(
        r'(?:\bfunction\s+([\w$.:-]+)\s*(?:\(\s*\))?|\bcoproc\s+(\w+)\s*|([\w$.:-]+)\s*\(\s*\))\s*\{', bare
    ):
        j, depth = m.end(), 1
        while j < len(bare) and depth:
            depth += (bare[j] == '{') - (bare[j] == '}')
            j += 1
        yield text[m.end() : j - 1], 'function', m.group(1) or m.group(2) or m.group(3)
    for m in re.finditer(r"\balias\s+(?:-\S+\s+)*([\w.-]+)=('[^']*'|\"[^\"]*\"|[^\s;&|]+)", text):
        if bare[m.start()] != ' ':
            yield _unquote(m.group(2)), 'alias', m.group(1)
    for m in re.finditer(r"\btrap\s+(?:-\S+\s+)*('[^']*'|\"[^\"]*\"|[^\s'\";|&]+)", text):
        if bare[m.start()] != ' ' and _unquote(m.group(1)) not in ('', '-'):
            yield _unquote(m.group(1)), 'trap', ''
    yield from ((inner, 'substitution', '') for inner in _subs(text))


def _changed(rel, base, ctx):
    """The sentence that says a path of the work area was written or changed in this task, or ''. The script reader's
    own check of a written file, and what git shows as not yet committed or not in the commit the run began at."""
    from freshstart import runsigns  # not at the top: that module reads this one's neighbours
    from sfk.common import run

    if not ctx['launch']:
        return ''
    if (
        rel.rstrip('/') + '/' in runsigns.DEPENDENCIES
    ):  # a dependency folder: each file against what was there at the start
        for f in sorted(Path(base, rel).glob('*')):
            if f.is_file() and (why := runsigns.written('%s/%s' % (rel.rstrip('/'), f.name), base, ctx)):
                return why
        return ''
    if rel != '.' and (why := runsigns.written(rel, base, ctx)):
        return why
    changed = run(['git', '-C', base, 'status', '--porcelain', '--', rel]).stdout.strip() or (
        run(['git', '-C', base, 'diff', '--quiet', ctx['launch'], '--', rel]).returncode != 0
    )
    return runsigns.WROTE if changed else ''


def _outside(value, cwd, ctx, name=''):
    """Does a value name a path outside the work area, or one written in this task? Each word of it that looks like a
    path is judged, through links, from `cwd`; `$PATH` and the like stand for the system's own, `$PWD` for the folder,
    any other variable or substitution is not known. A list of folders (`PATH`) is split at `:`: every entry that is
    not absolute is a folder of where the line runs, and an empty entry is that folder itself. Source folders
    (`PYTHONPATH`, `NODE_PATH`) are changed by every task, so for them only the place is judged."""
    from sfk import hook  # not at the top: the guard imports this module

    base, folders = hook.real(ctx['worktree'] or cwd), name in LISTS
    for tok in re.split(r':' if folders else r'[\s:=,]+', value.strip('\'"').rstrip(ENDS)):
        t = re.sub(r'^-[A-Za-z](?=[~/.$])', '', re.sub(r'\$\{?PWD\}?|\$\(pwd\)', cwd, tok))  # `-r/tmp/x`
        if re.fullmatch(r'\$\{?(?:PATH|LD_LIBRARY_PATH|PYTHONPATH|NODE_PATH)\}?', t) or not (tok or folders):
            continue
        if name in SOFT and (t == '$' or '/' not in t and '$' not in t and not os.path.lexists(os.path.join(cwd, t))):
            continue  # a program found on the path, a prompt's own words: only a file of the folder is read as one
        if name == 'PATH' and t in SYSTEM:  # the system's own folders for programs
            continue
        if name in WHOLE and (t[:1] == '-' or not t or name == 'SHELL' and os.path.dirname(t) in SYSTEM):
            continue
        if not (
            folders or name in WHOLE or name.startswith('DYLD_') or re.match(r'[/~$`.]', t)
        ):  # (`ts-node/register` is a module, found where the project keeps them)
            continue
        target = None if re.search(r'[$`]', t) else hook.resolve(t or '.', cwd, ctx)
        if not target or not hook.under(target, base):
            return True
        if name not in ('PYTHONPATH', 'NODE_PATH') and (why := _changed(os.path.relpath(target, base), base, ctx)):
            return why
    return False


def _own_hosts(ctx):
    """({scope: hosts}, the default hosts): the registries the project's own files name, as they are in the commit the
    run began at (a file the run wrote does not count), a host named under a scope (`@acme:registry`) being the
    registry of that scope only; and the two common defaults."""
    from sfk.common import run

    scoped, hosts, base = {}, {'registry.npmjs.org', 'registry.yarnpkg.com'}, ctx['worktree'] or '.'
    for f in ('.npmrc', '.yarnrc.yml', '.yarnrc', 'bunfig.toml', 'pnpm-workspace.yaml', 'package.json'):
        if ctx['launch']:
            text = run(['git', '-C', base, 'show', '%s:%s' % (ctx['launch'], f)]).stdout
        else:
            try:
                text = Path(base, f).read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
        for line in (text or '').splitlines():
            found = re.findall(r'https?://([^/:\s\'"]+)', line)
            if scope := re.search(r'(@[\w.-]+)', line):
                scoped.setdefault(scope.group(1), set()).update(found)
            else:
                hosts.update(found)
    return scoped, hosts


def _pip_hosts(ctx):
    """The hosts the project's own pip and uv files name (as in the commit the run began at) and the common ones."""
    from sfk.common import run

    hosts, base = {'pypi.org', 'files.pythonhosted.org'}, ctx['worktree'] or '.'
    for f in ('pip.conf', 'uv.toml', 'pyproject.toml', 'requirements.txt', 'setup.cfg', 'tox.ini'):
        if ctx['launch']:
            text = run(['git', '-C', base, 'show', '%s:%s' % (ctx['launch'], f)]).stdout
        else:
            try:
                text = Path(base, f).read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
        hosts.update(re.findall(r'https?://([^/:\s\'"]+)', text or ''))
    return hosts


def _after_cd(cmd, cwd, ctx):
    """The folder the line's own `cd` leaves it in."""
    from sfk import hook  # not at the top: the guard imports this module

    for m in re.finditer(r'\bcd\s+("[^"]*"|\'[^\']*\'|[^\s;&|]+)', cmd):
        cwd = hook.resolve(m.group(1).strip('\'"'), cwd, ctx) or '/'
    return cwd


def _loading(cmd, cwd, ctx, at_cd=False):
    """The sentence that refuses a setting or a variable that makes a program load a file outside the work area (or one
    written in this task), a package registry the project's own files do not name (for a scope, only what is named for
    it), or a registry without TLS. A relative path is judged from
    where the line's own `cd` leaves it."""
    cwd = (
        _after_cd(cmd, cwd, ctx) if at_cd else cwd
    )  # (the guard moves on its own after a `cd`, for the words after it)
    values = [(m.group('n'), m.group('v')) for m in LOADENV.finditer(cmd)]
    if re.search(r'\b(?:npm|pnpm|yarn|bun|node|npx|pnpx)\b', cmd):
        values += [('', g) for m in LOADFLAG.finditer(cmd) for g in m.groups() if g]
    for name, v in values:
        if out := _outside(v, cwd, ctx, name):
            return (
                out
                if isinstance(out, str) and ' ' in out
                else 'a setting or a variable that loads a file outside the work area is not set'
            )
    urls = [('', u) for u in REGISTRY.findall(cmd)] + SCOPED.findall(cmd)
    scoped, hosts = _own_hosts(ctx) if urls else ({}, set())
    for scope, u in urls:
        parts = urlsplit(u)
        try:
            _ = parts.port
        except ValueError:
            return 'a package registry with a port that is none is not used'
        if (parts.hostname or '') not in hosts | scoped.get(scope, set()):
            return "a package registry that the project's own files do not name for it is not used"
        if parts.scheme == 'http' and parts.hostname not in ('localhost', '127.0.0.1', '::1'):
            return 'a package registry without TLS is not used'
    pips = PIPINDEX.findall(cmd)
    for u in pips:
        parts = urlsplit(u if '//' in u else '//' + u)
        if (parts.hostname or '') not in _pip_hosts(ctx):
            return "a package index that the project's own files do not name for it is not used"
        if parts.scheme == 'http' and parts.hostname not in ('localhost', '127.0.0.1', '::1'):
            return 'a package index without TLS is not used'
    return ''


NAME = re.compile(r'(?i)(?:@[a-z0-9_][\w.-]*/)?[a-z0-9_][\w.-]*(?:@[\w.^~<>=*|+-]*)?')  # `@scope/name@^1`
PYNAME = re.compile(r'(?i)[a-z0-9][\w.-]*(?:\[[\w,.-]+\])?(?:(?:===|==|>=|<=|~=|!=|<|>)[\w.*+!-]+,?)*')
ARCHIVE = re.compile(r'(?i)\.(?:tgz|tar|tar\.gz|zip|whl)$')
NOTAFILE = re.compile(r'[:#$`]')  # a word with one of these is an address or a shorthand, whatever it ends in
MANAGERS = ('npm', 'pnpm', 'yarn', 'bun', 'npx', 'pnpx', 'bunx')
RUNNERS = ('npx', 'pnpx', 'bunx')  # their first word that is a package is the one they run
FETCHING = frozenset(  # verbs of the managers after which every word is judged, wherever the verb stands
    'install i in ins isntall add a install-test it cit install-ci-test update up upgrade u link ln pack fetch patch '
    'plugin dlx exec x create init innit'.split()
)
RUNNING = frozenset('dlx exec x create init innit'.split())  # verbs that download a package and run it
KNOWN = frozenset(  # flags of the managers that take no value (any other flag may take the word after it)
    '-y --yes -g --global -D --save-dev -E --save-exact -O --save-optional -P --save-prod -f --force --no-save '
    '--no-install --ignore-scripts --legacy-peer-deps --dry-run --prefer-offline --offline --silent --json --no-audit '
    '--no-fund --frozen-lockfile --immutable --production --prod --dev -d --workspace-root --recursive -r -s -q -v '
    '--verbose --quiet --exact --no-progress --no-optional --strict-peer-dependencies --'.split()
)
REGFLAG = re.compile(r'--(?:config\.)?registry|--@[\w.-]+:registry')  # their value is judged as a registry host
ADDRESS = re.compile(
    r'(?:^|=)(?:git\+|git@|(?:github|gitlab|bitbucket|gist|sourcehut|npm|jsr|file|path|git|https?|ssh|tarball|flake|hg|svn):)'
    r'|://|(?:^|=)(?:[\w-]+\.)+[a-z]{2,}/\w'
)  # an address, or a name that stands for one (`github:x/y`, a host path)
FETCHERS = (
    'uv',
    'uvx',
    'pipx',
    'poetry',
    'cargo',
    'go',
    'gem',
    'bundle',
    'composer',
    'deno',
    'brew',
    'mise',
    'rtx',
    'asdf',
    'nix',
)
FETCHFLAGS = ('--git', '--github', '--source', '-s')  # of cargo, bundle and gem: a repository or a source to take from
FETCHRUN = {
    'uv': 'run',
    'pipx': 'run',
    'deno': 'run',
    'go': 'run',
    'nix': 'run develop shell',
    'mise': 'exec x',
    'rtx': 'exec x',
    'asdf': 'exec',
}
TRUST = {'direnv': 'allow permit grant', 'mise': 'trust', 'rtx': 'trust'}  # the owner's decisions
RUNS = {  # program -> the verbs that run what a file of the project holds ('*': any line of it)
    'direnv': 'exec reload export',
    'mise': 'exec x install i run r tasks watch w env hook-env activate shell sh up upgrade use u',
    'rtx': 'exec x install i run r tasks watch w env hook-env activate shell sh up upgrade use u',
    'nix': 'develop run build shell eval flake print-dev-env',
    'nix-shell': '*',
    'nix-build': '*',
    'nix-instantiate': '*',
    'devbox': 'shell run install services',
    'devenv': '*',
    'flox': '*',
    'lorri': '*',
    'asdf': 'exec install',
}
RUNFILES = (
    '.envrc', '.mise.toml', 'mise.toml', '.mise.' + 'local.toml', 'mise.' + 'local.toml', '.tool-versions', 'flake.nix',
    'shell.nix', 'default.nix', 'devbox.json', 'devenv.nix', 'devenv.yaml',
)  # fmt: skip
OUTSIDE = 'a path outside the work area'
ADDRESSED = 'a package manager line with an address in it is not run; ask the owner'


def _head(words):
    """The program a command runs, and its words, after assignments and the launchers that only prefix it."""
    i = 0
    while i < len(words) and (
        re.match(r'[A-Za-z_]\w*=', words[i])
        or os.path.basename(words[i]) in ('env', 'sudo', 'command', 'time', 'nohup', 'exec')
    ):
        i += 1
    return (os.path.basename(words[i]).lower(), words[i + 1 :]) if i < len(words) else ('', [])


def _inside(spec, cwd, ctx):
    """'' if a path is in the work area and is as it was when the run began; else the sentence that says it is not."""
    from sfk import hook  # not at the top: the guard imports this module

    base = hook.real(ctx['worktree'] or cwd)
    target = hook.resolve(spec, cwd, ctx)
    if not target or not hook.under(target, base):
        return OUTSIDE
    return '' if spec in ('.', './') else _changed(os.path.relpath(target, base), base, ctx)


def _package(spec, cwd, ctx, python=False):
    """Why a package spec is not run, or ''. Only a plain name (scoped, with a version or a range) from the project's
    registry, or a path in the work area as the run began it; any `:`, any `/` that is not the scope's, any `#`, a
    variable or a substitution is an address, or a shorthand for one (`github:`, `user/repo#main`, `file:`)."""
    if re.match(r'[./~]', spec) or ARCHIVE.search(spec) and not NOTAFILE.search(spec):
        return _inside(spec, cwd, ctx)
    return '' if (PYNAME if python else NAME).fullmatch(spec) else ADDRESSED


def _manager(prog, args, cwd, ctx):
    """The sentence that refuses a line of a package manager with a word that is no plain name, version, flag or path of
    the work area; the words a runner hands to the tool it runs (after the package) are not judged. Wherever the verb
    stands and whatever a flag's value is, every word before that point is."""
    runner, verbs = prog in RUNNERS, FETCHING & set(args)
    if not runner and not verbs:  # `npm run build -- src/a.js`, `yarn build`: nothing is fetched
        return ''
    running, seen, doubt = runner or bool(RUNNING & set(args)), runner, False
    for i, a in enumerate(args):
        if a in ('-p', '--package') and i + 1 < len(args) and (why := _package(args[i + 1], cwd, ctx)):
            return why
    skip = False
    for a in args:
        if skip:
            skip = False
            continue
        if a[:1] == '-' and a != '-':
            name, _, value = a.partition('=')
            if REGFLAG.fullmatch(name):  # a registry: its host is judged by the rule for them
                skip = not value
            elif value and (ADDRESS.search(value) or re.search(r'[:#`$]', value)) and name not in ('--package', '-p'):
                return ADDRESSED
            elif name == '--package':
                if why := _package(value, cwd, ctx):
                    return why
            elif not value:
                if re.fullmatch(r'--call|-\w*c', name):
                    skip = True  # a command line, judged as one
                elif name in ('-p', '--package'):
                    skip = True  # judged above
                elif name not in KNOWN and not (
                    name == '-w' and prog == 'pnpm'
                ):  # (`-w a` names a workspace elsewhere)
                    doubt = True  # perhaps a flag with a value: the next word is judged and is not yet the package
            continue
        if why := _package(a, cwd, ctx):
            return why
        if not seen and a in RUNNING:  # the verb, not the package
            seen = True
            continue
        if running and seen:
            if doubt:
                doubt = False
                continue
            return ''
        doubt = False
    return ''


def _pip(prog, args, cwd, ctx):
    """The same for `pip install` (and `python -m pip`, `uv pip`): a name with a version, or a path of the work area."""
    if not {'install', 'download', 'wheel'} & set(args):
        return ''
    for a in args:
        name, _, value = a.partition('=')
        if a[:1] == '-' and a != '-':
            if value and (ADDRESS.search(value) or re.search(r'[:#`$]', value)):
                return ADDRESSED
        elif ADDRESS.search(a) or (why := _package(a, cwd, ctx, True)):
            return ADDRESSED if ADDRESS.search(a) else why
    return ''


def _written(path, base, ctx):
    """Is this file or folder of the work area one this task wrote or changed? A file: it is not in the commit the run
    began at as it is now, or git ignores it (a dependency folder's files are compared with what was there at the
    start). A folder: it was not in that commit (a folder that git ignores is one the run made)."""
    from freshstart import runsigns
    from sfk.common import run

    rel = os.path.relpath(path, base)
    if rel == '.' or not ctx['launch']:
        return ''
    if not os.path.isdir(path) or rel.rstrip('/') + '/' in runsigns.DEPENDENCIES:
        return _changed(rel, base, ctx)
    return (
        runsigns.IGNORED
        if run(['git', '-C', base, 'cat-file', '-e', '%s:%s' % (ctx['launch'], rel)]).returncode
        else ''
    )


PATHY = re.compile(r'(?i)\w*PATH|\w*_HOME|CLASSPATH|DYLD_\w+')  # variables that hold a folder to look in
LOADERS = re.compile(
    r'-{1,2}(?:javaagent|agentpath|agentlib|preload|require|import|loader|experimental-loader|toolexec|rcfile|'
    r'init-file|rc-filename|use-yarnrc|userconfig|globalconfig|pnpmfile|global-pnpmfile|exec|vettool|wrapper|fplugin|specs)'
)  # options that make a program load a file, on any command
CCS = re.compile(r'(?:[cg]\+\+|g?cc|clang(?:\+\+)?)(?:-[\d.]+)?')  # compilers: `-B DIR` names where their programs are
OUTPUTS = ('--pack-destination', '--outdir', '--out-dir', '--dest')  # where a package manager writes, not what it reads
PYTOOLS = ('pip', 'pip3', 'uv', 'uvx', 'poetry', 'pipx')
INTERPRETERS = re.compile(r'(?:node|deno|python[\d.]*|ruby|perl|java)')
ONWARD = frozenset(
    'config set sync lock venv pip tool download wheel'.split()
)  # verbs after which options still are theirs
GITOPTS = ('-c', '-C', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env')
MAKEOPTS = ('-f', '-C', '--file', '--makefile', '--directory', '-I', '--include-dir')
JAVAPATHS = ('-cp', '-classpath', '--class-path', '--module-path', '-p')  # where java looks for what it runs
BUILDMARK = '\0'  # marks a value that may be what the project's own build made (a jar, a folder of classes)
BUILDFILES = ('pom.xml', 'build.gradle', 'build.gradle.kts')
PATTERN = re.compile(r'[{]|[<>]\(')


def _settings(seq, cwd):
    """(name, value, folder) of what a command sets: every `NAME=value`; the options of the programs whose own
    settings change what runs (the package managers, pip and uv, git before its verb, make, the interpreters, up to the
    file they run), as `--flag value`, `--flag=value`, `-Xvalue`, `-c value`; and on any command the options that make a
    program load a file. A folder is the one a later `make -f` is read from."""
    prog, args = _head(seq)
    lead = len(seq) - len(args) - 1 if prog else len(seq)  # the words before the program: assignments and launchers
    assigns = seq if prog in ('export', 'declare', 'typeset', 'readonly', 'env', 'make', 'gmake') else seq[:lead]
    out = [(m.group(1), m.group(2), cwd) for a in assigns if (m := re.match(r'([A-Za-z_]\w*)\+?=(.*)', a))]
    kind = (
        'manager'
        if prog in MANAGERS or prog in PYTOOLS
        else 'git'
        if prog == 'git'
        else 'make'
        if prog in ('make', 'gmake')
        else 'interpreter'
        if INTERPRETERS.fullmatch(prog)
        else 'cargo'
        if prog == 'cargo'
        else ''
    )
    scanning, skip, where = bool(kind), 0, cwd
    extra = (
        ('-B',) if CCS.fullmatch(prog) else ('-P',) if prog == 'cmake' else ()
    )  # one more option that names a program
    for i, a in enumerate(args):
        if skip:
            skip -= 1
            continue
        if a == '--':
            break
        if prog == 'java' and a[:1] == '@':  # an argument file: its lines are options
            out.append(('', a[1:], where))
            continue
        if a[:1] != '-' or a == '-':
            if kind in ('git', 'interpreter') or prog in RUNNERS or (kind == 'manager' and a not in FETCHING | ONWARD):
                scanning = False  # the verb, the file, the package: what follows is theirs
            continue
        base = re.split(r'[=:]', a, maxsplit=1)[0]
        sep, short = a[len(base) :], a[:2] != '--'
        if (
            kind == 'interpreter'
            and base in ('-m', '-c', '-e', '-p', '-jar', '--eval', '--print')
            and not (prog == 'java' and base == '-p')
        ):
            if base == '-jar' and i + 1 < len(args):
                out.append((BUILDMARK + 'jar', args[i + 1], where))
            scanning, skip = False, 1  # a module, a one-liner, a jar: what follows is theirs
            continue
        if prog == 'java' and base in JAVAPATHS:  # (`-p` is a java option, not an interpreter's `-p`)
            if sep or i + 1 < len(args):
                out.append((BUILDMARK + 'path', sep[1:] if sep else args[i + 1], where))
            skip = 0 if sep else 1
            continue
        if base == '-load' and args[i + 1 : i + 2] == ['-Xclang'] and i + 2 < len(args):  # `-Xclang -load -Xclang FILE`
            out.append(('', args[i + 2], where))
            skip = 2
            continue
        if kind == 'manager' and base in OUTPUTS:  # where it writes
            skip = 0 if sep else 1
            continue
        spaced = i + 1 < len(args) and args[i + 1][:1] != '-' and not (kind == 'manager' and base in KNOWN)
        loader = (
            bool(LOADERS.fullmatch(base))
            or kind == 'interpreter'
            and base == '-r'
            or kind != ''
            and base == '--config'
            or base in extra
            or short
            and len(a) > 2
            and a[:2] in extra
        )
        mine = scanning and (
            kind in ('manager', 'interpreter')
            or kind == 'git'
            and base in GITOPTS
            or kind == 'make'
            and (base in MAKEOPTS or short and base[:2] in MAKEOPTS)
        )
        if loader or mine:
            if sep:
                out.append(('', sep[1:], where))
            elif (
                spaced and (loader or len(base) == 2 or not short) and not (short and len(base) > 2 and a[:2] in extra)
            ):
                out.append(('', args[i + 1], where))
                skip = 1
                if kind == 'make' and base in ('-C', '--directory'):
                    where = os.path.join(where, args[i + 1])
            elif short and len(base) > 2 and (not loader or a[:2] in extra):  # `-Xvalue`
                out.append(('', a[2:], where))
                if kind == 'make' and a[:2] == '-C':
                    where = os.path.join(where, a[2:])
    return out


def _linked(f, target, where, base, ctx, cwd):
    """The sentence that refuses a path of the work area that a link takes out of it (never skipped because it
    resolves outside), or ''."""
    from sfk import hook

    if target and not hook.under(target, base) and os.path.lexists(os.path.join(where, f)):
        here = os.path.normpath(os.path.join(where, os.path.expanduser(f)))
        if hook.under(here, base) or hook.under(here, ctx['worktree'] or cwd):
            return 'a setting on this line points through a link out of the work area: %s' % re.sub(
                r'[^\w./@+-]', '?', os.path.basename(f)
            )
    return ''


def _built(target, base, ctx, jar):
    """Is this path under what the project's own build writes: a `target/` (a jar also `build/libs/`, a folder of
    classes also `build/`) at any depth, in a folder that git ignores by the rules the run began with, whose nearest
    parent folder holds a `pom.xml` or `build.gradle(.kts)` as it was when the run began? That does not prove the jar
    came from a build: a run that may `javac -d target/classes` and then `java -cp target/classes` may also put a jar
    there. What it keeps out is a jar or a folder of classes anywhere else the run wrote. A path that a link takes out
    of the work area is never this."""
    from sfk import hook

    if not ctx['launch'] or not hook.under(target, base):
        return False
    parts = os.path.relpath(target, base).split('/')
    for i, part in enumerate(parts[:-1] if jar else parts):
        if part != 'target' and not (part == 'build' and (parts[i + 1 : i + 2] == ['libs'] if jar else True)):
            continue
        module, folder = '/'.join(parts[:i]), '/'.join(parts[: i + 1])
        files = [f for f in BUILDFILES if os.path.exists(os.path.join(base, module, f))]
        if (
            files
            and not any(_changed(os.path.join(module, f), base, ctx) for f in files)
            and _ignored(folder, base, ctx)
        ):
            return True
    return False


def _ignored(folder, base, ctx):
    """Does git ignore this folder by the ignore files the run began with (a run that changed or added one is trusted
    with none, as the script reader does)?"""
    from sfk.common import run

    def git(*a):
        return run(['git', '-C', base, *a]).returncode

    moved = (
        git('diff', '--quiet', ctx['launch'], '--', '.gitignore', '*/.gitignore') != 0
        or git('ls-files', '-o', '--error-unmatch', '--exclude-standard', '--', '.gitignore', '*/.gitignore') == 0
    )
    return not moved and git('check-ignore', '-q', folder) == 0


def _points(seq, cwd, ctx):
    """The sentence that refuses a command whose settings (`_settings`) point at a file this task wrote or changed, or
    at a folder it made (a folder only for a variable that holds one: PATH, a `_HOME`), whatever the setting is called.
    A value is split at `:`, `=`, `,` and `;`, each piece judged as a path from where the line runs, with or without
    `./`; a pattern is expanded against the folder and every match judged; `{a,b}` and `<(...)` are not read."""
    import glob

    from sfk import hook

    base = hook.real(ctx['worktree'] or cwd)
    for name, v, where in _settings(seq, cwd):
        v = v.strip('\'"')
        if '://' not in v and PATTERN.search(v):
            return 'a setting that names files with braces or a process substitution is not run: write the names out'
        for piece in re.split(r'[:=,;\s]+', v):
            if not piece or piece[:1] == '-' and not piece[1:2].isalpha() or re.search(r'[$`]', piece):
                continue
            for t in {piece, re.sub(r'^-[A-Za-z]', '', piece)}:
                found = sorted(glob.glob(os.path.join(where, t)))[:100] if re.search(r'[*?\[]', t) else [t]
                for f in found:
                    target = hook.resolve(f, where, ctx)
                    if why := _linked(f, target, where, base, ctx, cwd):
                        return why
                    if not (target and hook.under(target, base) and os.path.lexists(target)):
                        continue
                    if name and name[:1] != BUILDMARK and os.path.isdir(target) and not PATHY.fullmatch(name):
                        continue
                    if name[:1] == BUILDMARK and _built(target, base, ctx, name == BUILDMARK + 'jar'):
                        continue
                    if _written(target, base, ctx):
                        return 'a setting on this line points at a file this task wrote or changed: %s%s' % (
                            re.sub(r'[^\w./@+-]', '?', os.path.basename(target)),
                            ' (run the project with `mvn exec:java` or `java -cp target/classes Main`)'
                            * (name[:1] == BUILDMARK),
                        )
    return ''


def _installs(words, cwd, ctx):
    """The sentence that refuses an install of a package that is not a name from the registry, or ''."""
    prog, args = _head(words)
    if prog in MANAGERS:
        return _manager(prog, args, cwd, ctx)
    if prog in ('pip', 'pip3') or re.fullmatch(r'pip3?\.\d+', prog):
        return _pip(prog, args, cwd, ctx)
    if prog.startswith('python') and args[:2] == ['-m', 'pip']:
        return _pip(prog, args[2:], cwd, ctx)
    if prog == 'uv' and args[:1] == ['pip']:
        return _pip(prog, args[1:], cwd, ctx)
    if prog in FETCHERS:
        return _fetch(prog, args)
    return ''


def _fetch(prog, args):
    """The sentence that refuses an address (or a repository flag) among the words a fetching tool takes its packages
    from; the words of what a runner (`uvx`, `uv run`, `pipx run`, `deno run`, `nix run`) runs begin after it."""
    runs = prog == 'uvx' or bool(set(args) & set(FETCHRUN.get(prog, '').split()))
    seen, doubt = prog == 'uvx' or not runs, False
    if prog == 'brew' and args[:1] == ['tap'] and len(args) > 1:
        return ADDRESSED
    for a in args:
        name, _, value = a.partition('=')
        if a[:1] == '-' and a != '-':
            if name in FETCHFLAGS or value and ADDRESS.search(value):
                return ADDRESSED
            doubt = not value
        elif ADDRESS.search(a) or prog == 'nix' and re.search(r'[:#]', a) and not a.startswith('.'):
            return ADDRESSED
        elif runs and not seen and a in FETCHRUN[prog].split():
            seen = True
        elif runs and seen:
            if not doubt:
                return ''
            doubt = False
        else:
            doubt = False
    return ''


def _envtools(words, cwd, ctx):
    """The sentence that refuses a tool that runs what a file of the project holds (`.envrc`, `mise.toml`, `flake.nix`,
    `devbox.json`) when the run wrote or changed that file; `direnv allow` and `mise trust` are the owner's."""
    from sfk import hook  # not at the top: the guard imports this module

    prog, args = _head(words)
    if set(args) & set(TRUST.get(prog, '').split()):
        return "the owner decides which file of a project a tool is allowed to run; it is not an agent's decision"
    if prog not in RUNS or not (RUNS[prog] == '*' or set(args) & set(RUNS[prog].split())):
        return ''
    base, here = hook.real(ctx['worktree'] or cwd), hook.real(cwd)
    names = [a for a in args if a.endswith('.nix')]
    while hook.under(here, base):
        for f in (*RUNFILES, *names):
            path = f if os.path.isabs(f) else os.path.join(here, f)
            if os.path.lexists(path) and hook.under(os.path.realpath(path), base):
                if why := _changed(os.path.relpath(os.path.realpath(path), base), base, ctx):
                    return why
        if here == base:
            break
        here = os.path.dirname(here)
    return ''


def _calls(cmd, name):
    """The words of each call of the function `name` in the command: a list per call, None where they are no literal."""
    out = []
    for m in re.finditer(
        CALLED + r'%s((?:[ \t]+(?:\$\([^)]*\)|[^\s;&|()<>])+)*)(?=\s*(?:[;&|)}]|$))' % re.escape(name), cmd, re.M
    ):
        try:
            words = shlex.split(m.group(1))
        except ValueError:
            words = None
        out.append(None if words is None or any(re.search(r'[$`]', w) for w in words) else words)
    return out


def _fill(body, words):
    """The body with `"$@"` and `$1`... given the words of one call."""
    joined = ' '.join(map(shlex.quote, words))
    body = re.sub(r'"\$[@*]"|\$[@*]', lambda m: joined, body)
    return re.sub(
        r'"?\$\{?([0-9])\}?"?', lambda m: shlex.quote(words[int(m[1]) - 1]) if 0 < int(m[1]) <= len(words) else '', body
    )


_JUDGED = {}  # (the command, the folder, the context) -> the sentence: a line is read once, not once per command in it


def _mentions(cmd, name):
    """How many times the word `name` stands in the command, quoted or not: a function's name is to stand only where it
    is defined and where it is called."""
    return len(re.findall(r'(?<![\w$.:/-])%s(?![\w.:/-])' % re.escape(name), cmd))


def _strip_functions(text):
    """`text` with each function body made blank: what stands at the top of the line, where no call fills `"$@"`."""
    bare, out = _mask(text), list(text)
    for m in re.finditer(
        r'(?:\bfunction\s+([\w$.:-]+)\s*(?:\(\s*\))?|\bcoproc\s+(\w+)\s*|([\w$.:-]+)\s*\(\s*\))\s*\{', bare
    ):
        j, depth = m.end(), 1
        while j < len(bare) and depth:
            depth += (bare[j] == '{') - (bare[j] == '}')
            j += 1
        out[m.end() : j - 1] = ' ' * (j - 1 - m.end())
    return ''.join(out)


def _defined(cmd, ctx, cwd):
    """The sentence that refuses what the command defines or runs apart from its own words: a function body, an alias
    value, a trap string or a substitution is judged as a command line, called or not; a body built at run time (a
    substitution, `eval`, `source`, a here-document, a variable as the command) is refused when the command also calls
    it, and so is a body that hands its own arguments to git, or an alias that is only a listed program's name."""
    from sfk import hook  # not at the top: the guard imports this module

    from . import reads

    key = (cmd, cwd, id(ctx))
    if key in _JUDGED:
        return _JUDGED[key]
    _JUDGED[key] = ''  # a line that holds itself is not read again
    found = list(_bodies(cmd))
    functions = [(b, n) for b, k, n in found if k == 'function']
    for body, kind, name in found:
        called = kind in ('function', 'alias') and re.search(CALLED + r'%s(?:\s|;|&|\||}|$)' % re.escape(name), cmd)
        words, lines = body.split(), '' if kind == 'substitution' else reads.temp_lines(cmd)
        if kind == 'function' and POSITIONAL.search(body):
            # a function that is handed its arguments: read only in the simplest shape (`"$@"` and nothing else of
            # them, and its name stands only where it is defined and where it is called with literal words)
            calls = _calls(cmd, name)
            seen = _mentions(cmd, name)
            nested = any(re.search(CALLED + r'%s\b' % re.escape(name), b) for b, n in functions if n != name)
            if seen > 1 and (OTHERPOS.search(body) or seen != 1 + len(calls) or None in calls or nested):
                why = (
                    'the function `%s` is handed arguments in a way that is not read here'
                    % re.sub(r'\W', '?', name)[:30]
                )
            else:
                why = ''
                for given in [[]] if seen == 1 else calls:
                    filled = _fill(body, given)
                    if blocked := hook.check_bash(lines + filled, ctx, cwd, 1):
                        why = blocked['reason']
                    elif called and RUNTIME.search(filled):
                        why = 'the function `%s` is built at run time and called here' % re.sub(r'\W', '?', name)[:30]
                    if why:
                        break
            if not why:
                continue
        elif blocked := hook.check_bash(lines + body, ctx, cwd, 1):
            why = blocked['reason']
        elif called and RUNTIME.search(body):
            why = 'the function or alias `%s` is built at run time and called here' % re.sub(r'\W', '?', name)[:30]
        elif kind == 'alias' and words and os.path.basename(words[0]) in PROGRAMS and not _words(words[1:]):
            why = 'the alias `%s` is only the name of a program on the list' % re.sub(r'\W', '?', name)[:30]
        else:
            continue
        _JUDGED[key] = why if why.endswith(')') else '%s; %s' % (why, SAY % 'it')
        break
    if len(_JUDGED) > 64:
        _JUDGED.clear()
    return _JUDGED.get(key, '')


def _joined(cmd):
    """The command with a line continuation joined, as bash joins it: `a\\<newline>ws` is `aws`."""
    return cmd.replace('\\\n', '')


def refusal(words, argv, ctx, cwd='', cmd=''):
    """The sentence that refuses this command (`words` as typed, `argv` unwrapped, `ctx` the guard's context), or ''."""
    cmd = _joined(cmd)
    names = _names(argv[0], cwd) if argv else ()
    if argv[:1] == [TOOLONG]:
        return '%s; %s' % (TOODEEP, SAY % 'it')
    why = ''
    if FILES.search(cmd) or re.search(r'(?<![\w])ENV=', cmd) and SHELL.search(cmd):
        why = 'a file for a shell to read by itself (BASH_ENV, ENV, --rcfile, --init-file) is not set'
    elif FILLED.search(cmd):
        why = (
            'a variable that loads a file or a program is not filled from what is read or printed: write its value out'
        )
    elif SUBSTITUTED.search(cmd):
        why = 'a value that is a process substitution (`NAME=<(...)`) is not run: write the file out'
    elif PS4.search(cmd) and TRACE.search(cmd):
        why = 'a prompt (PS4) that runs a command, with tracing on, is not set'
    elif re.search(r'\b(?:npm|pnpm|yarn|bun)\b', cmd) and NPMRUNS.search(cmd):
        why = 'a setting that makes a package manager run a program (a script shell, node options, git) is not set'
    elif COMMANDARG.search(_strip_functions(cmd)):
        why = 'a command named by the arguments of the shell (`"$@"`, `$1`) is not run outside a function it is read in'
    elif argv and BRACE.search(argv[0]) or names & PROGRAMS and any(BRACE.search(w) for w in _words(argv[1:])[:2]):
        why = 'a program or verb named by a brace expansion is not run: write the name out'
    if not why and re.search(
        r'(?i)npm|npx|pnpm|pnpx|yarn|bun|node|registry|index|trusted|pip_|uv_|_options|ld_|pythonstartup|perl5opt|rubyopt|git_|path\+?=|dyld|browser|zdotdir|shell=|prompt_command|ps1=',
        cmd,
    ):
        why = _loading(cmd, cwd, ctx, bool(argv) and argv[0] == 'cd')
    if not why:
        for seq in (words, argv):
            why = why or _installs(seq, cwd, ctx) or _envtools(seq, cwd, ctx) or _points(seq, cwd, ctx)
    if why:
        return '%s; %s' % (why, SAY % 'it')
    if re.search(r'\(\s*\)|\bfunction\b|\balias\b|\btrap\b|\bcoproc\b|\$\(|`|[<>]\(', cmd) and (
        why := _defined(cmd, ctx, cwd)
    ):
        return why
    for entry in (*DEFAULT, *ctx['agent_deny']):
        if why := _hit(entry.strip(), words, argv, names, cwd, ctx, cmd):
            return why
    return ''
