"""The words of the agents' count and of a refused press, character for character as they were before they moved to
`scripts/reporting/`: every reason the count of agents can give, and every kind of refusal of a press."""

import copy
import unittest

import _paths  # noqa: F401

from reporting import agentwords, pressedwords

from sfk.common import DEFAULTS

CFG = dict(copy.deepcopy(DEFAULTS), parallel=4, agents_least=1)


def machine(**over):
    return dict({'memory_mb': 16000, 'cpus': 8, 'disk_mb': 100000}, **over)


COUNT = {
    'roomy': (machine(), {'waiting': 9}, 'that is the most you allow.'),
    'one_waits': (machine(), {'waiting': 1}, 'only 1 card waits.'),
    'none_wait': (machine(), {'waiting': 0}, 'no card waits for an agent.'),
    'cpus': (machine(cpus=2), {'waiting': 9}, 'the computer has only 2 processors for them.'),
    'disk': (machine(disk_mb=1500), {'waiting': 9}, 'the computer has disk space free for only 0.'),
    'memory': (machine(memory_mb=3000), {'waiting': 9}, 'the computer has memory free for only 0 right now.'),
    'unreadable': (
        machine(memory_mb=0),
        {'waiting': 9},
        'the free memory cannot be read, so the least you allow is used.',
    ),
}
HEAD = '%d agent%s can run at once of the 4 allowed: '
FASTER = ' Cards wait for an agent: "factory pace faster" lets one more run.'
NOT_MORE = ' Cards wait for an agent, and a faster pace would not start more now.'
COUNTS = {'roomy': 4, 'one_waits': 1, 'none_wait': 1, 'cpus': 2, 'disk': 0, 'memory': 0, 'unreadable': 1}

PRESSED = [
    ('x is not the current version', 'the change moved on after you pressed, so press again on the version now shown'),
    ('is not waiting for the owner', 'it is not waiting for you any more, so there is nothing to do'),
    ('does not offer', 'that choice is not one this item offers, so press one of the buttons shown'),
    ('hold ran out', 'your hold ran out, so press again if you still want to hold it'),
    ('later decision replaced', 'a later press of yours replaced it, so nothing is needed'),
    ('conflicting decisions', 'you pressed two different choices for it, so a person has to look at it'),
    ('agent account', 'it could not be believed as yours, so press again on the page'),
    ('is not an owner', 'it could not be believed as yours, so press again on the page'),
    ('a bad signature', 'it could not be believed as yours, so press again on the page'),
    ('signed wrongly', 'it could not be believed as yours, so press again on the page'),
    ('anything else', 'it could not be used, so press again on the page'),
]


class TheWordsOfTheCount(unittest.TestCase):
    def test_each_reason_the_count_of_agents_gives_is_said_as_it_always_was(self):
        for name, (h, facts, reason) in COUNT.items():
            n = COUNTS[name]
            waits = facts['waiting'] > n  # cards wait for an agent: the page says how to run more, or that it would not
            hint = (FASTER if n == 4 else NOT_MORE) if waits else ''
            said = HEAD % (n, '' if n == 1 else 's') + reason + hint
            self.assertEqual(agentwords.sentence(CFG, h, facts), said, name)

    def test_a_pause_for_reviews_and_a_side_that_hit_its_limit_are_added(self):
        said = agentwords.sentence(CFG, machine(), {'waiting': 9, 'reviews': 3, 'probing': ('secondary', 'primary')})
        self.assertEqual(
            said,
            '4 agents can run at once of the 4 allowed: that is the most you allow. '
            'No new build starts until fewer than 3 reviews wait. '
            'The primary side hit its usage limit lately, so it runs 1 at a time. '
            'The secondary side hit its usage limit lately, so it runs 1 at a time.' + FASTER,
        )


class TheWordsOfARefusedPress(unittest.TestCase):
    def test_each_kind_of_refusal_is_said_as_it_always_was(self):
        for why, said in PRESSED:
            self.assertEqual(pressedwords.in_words(why), said, why)


if __name__ == '__main__':
    unittest.main()
