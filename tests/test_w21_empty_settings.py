"""Set-up on an existing project says, once and in plain words, what it means that a setting that guards the project was
left empty, and a test follows each sentence: it answers what the sentence names and sees the sentence go."""

import unittest

import _paths  # noqa: F401

import test_wizard

GIVEN = {
    'project_checks': 'npm test',
    'frozen_docs': 'docs/**',
    'id_pattern': 'PRJ-[0-9]+',
    'old_queue_label': 'merge-me',
    'old_queue_workflow': 'merge.yml',
    'status_creators': 'ci-bot',
}
FIRST_WORDS = {  # the words each sentence starts with
    'project_checks': "You named none of your project's own checks",
    'frozen_docs': 'You named no document that your own checks protect',
    'id_pattern': 'You gave no pattern for your own requirement ids',
    'old_queue_label': 'You named no label for an old merge queue',
    'old_queue_workflow': 'You named no workflow file for an old merge queue',
    'status_creators': 'You named no CI account whose check results should count',
}


class SetUpSaysWhatAnEmptyGuardMeans(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp
    run_ = test_wizard.NineQuestions.run_
    written = test_wizard.NineQuestions.written

    def said(self, **answers):
        self.setUp()
        self.run_(dict(test_wizard.NINE, **answers))
        item = ' '.join(x for x in self.lines if 'You left' in x or any(w in x for w in FIRST_WORDS.values()))
        return {k for k in FIRST_WORDS if k in item}  # the guards still left empty, named in the one item

    def test_each_empty_setting_that_guards_the_project_is_said_and_answering_it_clears_its_sentence(self):
        every = set(FIRST_WORDS) - {'project_checks'}  # the command the gate runs is offered as the one to keep green
        self.assertEqual(self.said(), every)  # nothing answered: five sentences
        for key, value in GIVEN.items():
            with self.subTest(key):
                self.assertEqual(self.said(**{key: value}), every - {key})  # only that one goes
                written = self.written()
                self.assertTrue(written.get(key), written.get(key))  # and the answer is in the settings
        self.assertEqual(self.said(**GIVEN), set())

    def test_with_no_test_command_the_checks_left_empty_are_said_too(self):
        self.assertEqual(self.said(test_cmd='-'), set(FIRST_WORDS))
        self.assertEqual(self.said(test_cmd='-', project_checks='make check'), set(FIRST_WORDS) - {'project_checks'})

    def test_the_guards_left_empty_are_one_numbered_item_naming_each_with_what_to_do(self):
        self.setUp()
        self.run_(dict(test_wizard.NINE, test_cmd='-'))
        line = next(x for x in self.lines if 'You left' in x)
        self.assertEqual(len([x for x in self.lines if 'You left' in x]), 1)  # one item, not one for each
        for key in FIRST_WORDS:
            self.assertIn(key, line)
        self.assertEqual(line.count('run set-up again'), 1, line)
        self.assertIn('the jobs your pull requests already run', line)  # where to look for the commands


if __name__ == '__main__':
    unittest.main()
