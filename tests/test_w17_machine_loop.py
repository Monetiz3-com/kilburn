"""W17 line 27: `factory machine --loop` survives refused settings, as the page promises. Nothing here runs in a real
account."""

import unittest
from types import SimpleNamespace
from unittest import mock

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import machine
from sfk.common import SettingsRefused


class RefusedSettings(unittest.TestCase):
    def test_the_loop_waits_for_the_settings_to_be_fixed_and_carries_on(self):
        calls, said, clock = [], [], [0.0]

        def once(*a, **k):
            calls.append(1)
            if len(calls) <= 4:
                raise SettingsRefused('rules on main: risk_policy must map labels to one of none, reviewer, two, owner')
            return SimpleNamespace(errors=[], acted=False)  # fixed: a quiet pass

        def sleep(seconds):
            if len(calls) > 200:  # a loop that never ends fails here, with a message, and does not hang
                raise AssertionError('the machine loop: more than 200 passes and it has not stopped')
            clock[0] += seconds

        cfg = {'machine_interval_seconds': 60, 'machine_idle_minutes': 3}
        with mock.patch.object(machine.mergejob, 'machine_once', once):
            got = machine.loop(None, cfg, '.', sleep=sleep, clock=lambda: clock[0], out=said.append)
        self.assertEqual(got, 'idle')  # it did not exit on the error: it went on until it was idle after the fix
        self.assertGreater(len(calls), 4)
        self.assertTrue(any('waiting for the settings to be fixed' in x for x in said), said)


if __name__ == '__main__':
    unittest.main()
