"""Codex's pre-tool hook: the kit's guard, translated. It decides nothing: `sfk.hook` decides, and this file only turns
what Codex sends into what that check reads and the check's answer into what Codex honours.

What was read, and when (28 November 2026, the tool's public source: its hooks crate, `config/src/hook_config.rs`,
`hooks/src/events/pre_tool_use.rs`, `hooks/src/engine/discovery.rs`, `config/src/fingerprint.rs`; its published page
of hooks was not reachable from the build machine). Quoted in docs/CODEX.md. Not verified by a run of the real tool.

THE ONE PLACE THE FORMAT IS ASSUMED is `files()`: the names of the two files, the shape of the hook entry and the way
the trust hash is made. Everything else here follows the answer the source gives (below). A real run that finds the
tool does not load the hook corrects `files()` and nothing else."""

import hashlib
import io
import json
import os
import shlex
import sys
from pathlib import Path

TIMEOUT = 60  # seconds the tool waits for the guard, which refuses by itself sooner (`timing.DEADLINE`)
EVENT = 'pre_tool_use'  # the event's label in a hook's state key


def files(folder, py, script, seen_as=None):
    """The tool's folder as the kit writes it: `{name: text}` for `hooks.json` (the hook, run before every tool call,
    `onFailure: block`) and `config.toml` (the trust the tool wants before it runs a hook: the key names the hooks file
    as the tool sees it, `seen_as`, and the hash is the SHA-256 of the entry's compact JSON with sorted keys). The
    source says a hook that is not trusted is not run, so without the second file the agent is unguarded."""
    handler = {
        'type': 'command',
        'command': '%s -I %s %s' % tuple(shlex.quote(x) for x in (py, script, str(seen_as or folder))),
        'timeout': TIMEOUT,
        'async': False,
        'onFailure': 'block',
    }
    entry = {'event_name': EVENT, 'hooks': [handler]}
    digest = hashlib.sha256(json.dumps(entry, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    key = '%s:%s:0:0' % (Path(seen_as or folder) / 'hooks.json', EVENT)
    return {
        'hooks.json': json.dumps({'hooks': {'PreToolUse': [{'hooks': [handler]}]}}, sort_keys=True),
        'config.toml': '[hooks.state.%s]\ntrusted_hash = "sha256:%s"\n' % (json.dumps(key), digest),
    }


def write(folder, py, script, seen_as=None):
    """Put the hook in this run's own tool folder (never the owner's)."""
    for name, text in files(folder, py, script, seen_as).items():
        with open(Path(folder) / name, 'w', encoding='utf-8', newline='\n') as f:  # run by its file: no `hostos`
            f.write(text)


def translate(code, out, err):
    """The guard's answer as Codex reads it. Codex runs a hook that exits 0 with nothing printed as no objection, takes
    exit 2 with a reason on stderr as a refusal, takes a printed `deny` as one, and fails OPEN on anything else (and on
    a printed `allow`, which it does not support) unless the hook entry says `onFailure: block`. So an allow prints
    nothing; a refusal keeps its words; and an answer that is none of these is a refusal, said as one."""
    try:
        said = json.loads(out).get('hookSpecificOutput', {}).get('permissionDecision') if out.strip() else None
    except (ValueError, AttributeError):
        said = 'unreadable'
    if code == 0 and said == 'allow':
        return 0, '', ''
    if code == 0 and said == 'deny':
        return 0, out, ''
    if code == 2 and err.strip():
        return 2, '', err
    return 2, '', 'factory: the guard did not answer, so the call is refused\n'


def main(stdin=None, stdout=None, stderr=None, argv=None):
    """Codex's PreToolUse entry: the call as JSON on stdin and the tool's folder as the one argument; each form of it
    asked of the kit's check (`sfk.hook`, which decides and records each decision in the run's events), the first
    answer that is not an allow translated. Whatever goes wrong here refuses the call."""
    stdin, stdout, stderr = stdin or sys.stdin, stdout or sys.stdout, stderr or sys.stderr
    folder = (sys.argv[1:] if argv is None else argv)[:1]
    try:
        from management import codexcalls

        from sfk import hook

        call = json.loads(stdin.read() or 'null')
        note(call)  # the record of the call comes first: a guard that dies later has still been asked
        asked, why = (
            codexcalls.calls(call, folder[0] if folder else '') if isinstance(call, dict) else ([], 'malformed')
        )
        if why:
            ctx = hook.context()
            d = hook.enforce(ctx, hook.scope('tool-refused', why))  # one call's refusal: it never halts the team
            hook._event(ctx, call if isinstance(call, dict) else {}, d)
            return _answer(2, '', 'factory: blocked: %s\n' % why, stdout, stderr)
        code, out, err = 0, '', ''
        for each in asked:
            o, e = io.StringIO(), io.StringIO()
            code, out, err = translate(hook.main(io.StringIO(json.dumps(each)), o, e), o.getvalue(), e.getvalue())
            if (code, out, err) != (0, '', ''):
                break
    except BaseException as ex:  # noqa: BLE001
        code, out, err = 2, '', 'factory: the guard failed (%s): the call is refused\n' % type(ex).__name__
    return _answer(code, out, err, stdout, stderr)


def note(call):
    """One line in the run's own record for each call the guard is asked about: the call's own id when the payload
    carries one, and a running number. The canary sets these against the calls the tool says it made. The agent can
    write this file outside a container: it catches a hook that did not run, not an agent that forges the record."""
    folder = os.environ.get('FACTORY_RUN_DIR')
    if folder and os.path.isdir(folder):
        path = Path(folder) / 'hook_calls.jsonl'
        n = len(path.read_text(encoding='utf-8').splitlines()) + 1 if path.is_file() else 1
        with open(path, 'a') as f:
            f.write(json.dumps({'id': call.get('tool_use_id') if isinstance(call, dict) else None, 'n': n}) + '\n')


def mount(env):
    """For a run in a container, for any tool whose hook runs in the box: ONE folder of the host's run folder,
    `hookrec`, which the box sees as its `/tmp/run`: the only place the box can write. What the guard writes there (its
    events, its count of refusals, a park file, its record of the calls it was asked about) is read from the run's
    folder by the runner and the launcher as written from the agent's side: it can only add a stop, never clear one or
    stand in for the runner's own record, which the box cannot reach. `[(host, box)]`."""
    run = env.get('FACTORY_RUN_DIR')
    if not run:
        return []
    folder = Path(run) / 'hookrec'
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o777)  # another uid may own the container's user
    return [(folder, '/tmp/run')]


def after(rec, result):
    """After a run in a container: the canary's comparison, on the record the box wrote and the tool's own output.
    The sentence for the run's log when the hook cannot be said to have run (the attempt fails and the card goes to
    the owner: the park file is written in the run's own folder, which the box cannot write), else ''."""
    from management import hookcanary

    why = hookcanary.canary(rec[0][0].parent, getattr(result, 'stdout', '') or '', rec[0][0])
    return 'hook: %s: the attempt fails and the card goes to the owner\n' % why if why else ''


def _answer(code, out, err, stdout, stderr):
    stdout.write(out)
    stderr.write(err)
    return code


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.dont_write_bytecode = True
    sys.exit(main())
