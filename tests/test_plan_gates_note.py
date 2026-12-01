"""`factory plan check` says at plan time that a task whose paths fall under gates with different test tools is judged
one tool per spec: with the real reader on a real repository."""

import unittest

import test_plan_map as pm

CODE = {
    'jvm/src/Greet.scala': 'object Greet\n',
    'jvm2/src/Hi.scala': 'object Hi\n',
    'web/src/page.ts': 'export const x = 1\n',
}
GATES = [
    {'name': 'jvm', 'paths': ['jvm/**'], 'profile': 'sbt', 'cmd': 'true'},
    {'name': 'jvm2', 'paths': ['jvm2/**'], 'profile': 'sbt', 'cmd': 'true'},
    {'name': 'web', 'paths': ['web/**'], 'profile': 'ts-vitest', 'cmd': 'true'},
]


def check(paths):
    return pm.run_check(
        paths, {'map': 'on', 'gates': GATES, 'gate_profile': 'sbt'}, reader='real', code=CODE, extra={'paths': ['web/']}
    )


class AGateNoteAtPlanTime(unittest.TestCase):
    def test_paths_under_gates_of_two_test_tools_get_the_note(self):
        code, text = check(['jvm/', 'web/'])
        self.assertEqual(code, 0, text)
        self.assertIn('its paths fall under gates with different test tools (sbt, ts-vitest): cut it by gate', text)

    def test_paths_under_gates_of_one_test_tool_get_none(self):
        code, text = check(['jvm/', 'jvm2/'])
        self.assertEqual(code, 0, text)
        self.assertNotIn('different test tools', text)


if __name__ == '__main__':
    unittest.main()
