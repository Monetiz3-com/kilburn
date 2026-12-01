"""Where the files cannot say which test tool a gate runs with: two tools are present (a Maven build and an sbt build
in one folder, say), so no profile is guessed. Set-up and doctor say so in plain words, and set-up does not turn the
gate on unproven: it is one of the gates whose tests were not shown to catch a fault, which the owner may accept
knowing so."""

from pathlib import Path

from adoption import toolprofile
from readers import buildtools

from sfk import gates, words
from sfk.gateprofile import gates_of

DEFAULT = 'python-unittest'  # what `gate_profile` is when nothing names a profile


def undecided(cfg, root):
    """[(gate name, [the profiles its files show])] for each gate that names no profile (its own, or `gate_profile`)
    and whose folder shows two or more test tools."""
    out = []
    for g in gates_of(cfg):
        if g.get('profile') or cfg.get('gate_profile', DEFAULT) != DEFAULT and not cfg.get('gates'):
            continue  # named by the gate, or by the owner for the project (the default is no choice: nothing named it)
        folder = Path(root) / g['paths'][0].removesuffix('**').rstrip('/') if g['paths'] else Path(root)
        if len(tools := toolprofile.shows(folder)) > 1:
            out.append((g['name'], tools))
    return out


def sentence(name, tools):
    """The plain words for one gate: what was found, what it means, what to do."""
    return words.say(
        'The files of the %s gate show %d test tools (%s), so I cannot tell which one runs its acceptance tests'
        % (name, len(tools), ', '.join(tools)),
        'It is one gate for the whole folder, with the command of the first of them found (sbt, then Maven, then '
        'Gradle), '
        "and its tests would run as the default profile says, which may not be the project's own",
        "Name the right profile in the gate's `profile` (a project with no `gates` names it in `gate_profile`), "
        "and give the gate its own `cmd` if that is not the first tool's, then run set-up again",
    )


def unproven(name, tools):
    """`sentence` as a gate that was not proven (what `gates.prove_gate` returns), so the owner may accept it."""
    said = gates.Unproven(sentence(name, tools))
    said.gate = name
    return said


def unnamed_modules(cfg, root):
    """[(gate name, [ids])] for each gate on the sbt profile that names no `module` and whose build has two or more
    sub-projects that hold tests: set-up proposes the module when exactly one does, and where several do it cannot
    choose (which one the acceptance tests belong to is the project's)."""
    out = []
    for g in gates_of(cfg):
        if (g.get('profile') or cfg.get('gate_profile')) != 'sbt' or g.get('module'):
            continue
        folder = Path(root) / g['paths'][0].removesuffix('**').rstrip('/') if g['paths'] else Path(root)
        if len(ids := buildtools.sbt_modules(folder)[1]) > 1:
            out.append((g['name'], ids))
    return out


def module_sentence(name, ids):
    """The plain words for a gate whose sbt build holds tests in several sub-projects and which names none."""
    return words.say(
        'The sbt build of the %s gate has tests in %d sub-projects (%s), and the gate names none'
        % (name, len(ids), ', '.join(ids)),
        "Its acceptance tests would run at the build's root, where they may find no tests to run",
        "Set the gate's `module` to the sub-project they belong to",
    )


def wide_sentence(gates):
    """The plain words for a gate that runs on every change because its paths hold everything while another gate
    guards a folder of its own, else ''."""
    wide = [g['name'] for g in gates if '**' in g['paths']] if len(gates) > 1 else []
    if not wide:
        return ''
    return ' ' + words.say(
        'The gate %s runs on every change' % ', '.join(wide),
        'Its paths hold everything',
        "To run it only for its own code, narrow the gate's `paths` to the folders it builds",
    )
