"""What the spec writer is told about where its tests go and how they run: from the profile of each gate that guards
the code (several gates: each with the paths it guards), and, for a compiled language, about the stub of a class its
test names. The profiles hold the words (`profiles/*.json`); this puts them in the prompt."""

from sfk import common
from sfk.gateprofile import gates_of


def test_words(cfg, tests, cmd):
    """(the names of acceptance tests, the commands that run one) as the spec writer is told them: from the profile of
    the gate that guards the code the task changes. With several gates that have a profile, each is named with the
    paths it guards, so the writer picks the gate of its files; else `tests` and `cmd`, the settings in force."""
    every = cfg.get('_profiles') or common.gate_profiles()
    rows = [
        (g, common.merge(common.DEFAULTS, every[g['profile']].get('settings', {})))
        for g in gates_of(cfg)
        if g['profile'] in every
    ]
    if len(rows) < 2:
        return tests, cmd
    tests = ', '.join(
        '%s (for code in %s, gate %s)' % (t, ', '.join(g['paths']), g['name'])
        for g, st in rows
        for t in st['acceptance_tests']
    )
    cmd = ''.join(  # the prompt puts it between backticks: each command but the last closes them and names its gate
        st['acceptance_test_cmd'] + ('` (gate %s), `' % g['name'] if i < len(rows) - 1 else '')
        for i, (g, st) in enumerate(rows)
    )
    return tests, cmd


STUB_WORDS = (
    ' A test of a class that does not exist yet does not compile, and that is not failing: land the smallest stub of '
    "that class under the task's paths (its signatures and one statement that throws, nothing else), list it under "
    '"stubs" in task.json, and name only listed classes in the test; the build replaces it.'
)


def stub_words(cfg):
    """What a spec writer of a compiled language is told about the stub of a class its test names, else ''."""
    every = cfg.get('_profiles') or common.gate_profiles()
    names = [cfg.get('gate_profile') or 'python-unittest'] + [g['profile'] for g in gates_of(cfg)]
    return STUB_WORDS if any(every.get(n, {}).get('stub') for n in names) else ''
