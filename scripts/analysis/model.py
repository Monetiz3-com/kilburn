"""The one way the analysis runs a model: through the `launch` the runner gives every agent (in real work that is the
sandboxed one, with the role's own sign-in and no GitHub account), in an empty folder so that what the model reads is
the prompt and nothing else, and its answer is what the log of that run holds between the markers `launch` writes. The
prompt may hold text from the project's files, which could hold the markers: the answer is found after the prompt's own
end, never by looking for the marker from the start. A run that did not finish is an error, not an empty answer."""

import shutil
import tempfile
from pathlib import Path

from sfk import relay, sandbox
from sfk.common import FactoryError

STDOUT, STDERR = '\n--- stdout\n', '\n--- stderr\n'


def answer_of(log, prompt):
    """The model's stdout in a run's log text: after the prompt as it was written there, before the last stderr mark."""
    start = log.find('--- prompt\n' + prompt)
    if start < 0:
        raise FactoryError('the log of the model run does not hold its prompt, so its answer cannot be told from it')
    at = log.find(STDOUT, start + len(prompt))
    if at < 0:
        raise FactoryError('the log of the model run has no answer in it')
    return log[at + len(STDOUT) : log.rfind(STDERR)] if log.rfind(STDERR) > at else log[at + len(STDOUT) :]


def asker(launch, cfg, role, folder):
    """run_model(prompt) -> the model's answer, for the writer, the checker and `map ask`: `launch(cfg, role, text, cwd,
    log_dir)` is the runner's own, run with an empty folder under `folder` as its working folder."""
    Path(folder).mkdir(parents=True, exist_ok=True)

    def run(prompt):
        work = Path(tempfile.mkdtemp(prefix='run-', dir=str(folder)))
        ok, log = launch(cfg, role, prompt, work, work / 'log')
        try:
            if not ok:
                raise FactoryError('the model tool did not finish the run (its log is %s)' % log)
            return answer_of(Path(log).read_text(encoding='utf-8', errors='replace'), prompt)
        finally:
            if ok:
                shutil.rmtree(work, ignore_errors=True)  # the log holds the project's text: kept only for a failed run

    return run


def launcher(cfg, root):
    """The runner's own launch: behind its relay, in the sandbox the project's settings name."""
    return relay.launcher(cfg, root, wrap=sandbox.wrapper(cfg, root), cardless=True)


def real(cfg, root, role='spec_writer', cfg_for=None):
    """`asker` for real work: the runner's own launch (behind its relay, in the sandbox the project's settings name) in
    a run folder under the project's kept analysis. `cfg_for` is the config the model side is taken from (the other
    family's for the checker)."""
    return asker(launcher(cfg, root), cfg_for or cfg, role, Path(root) / '.factory' / 'state' / 'analysis' / 'runs')
