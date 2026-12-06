"""The words of the choices put to a person when a card is parked, and of a refused choice, character for character:
for attempts used up (a choice that is no longer allowed is not offered), for a wait that ran past its deadline, a
pull request closed by hand, a card that needs a dropped one and a plan whose questions are still open."""

import copy
import unittest

import _paths  # noqa: F401

from management import choicewords

from sfk.common import DEFAULTS

CFG = copy.deepcopy(DEFAULTS)


class TheChoicesPutToAPerson(unittest.TestCase):
    def test_a_card_that_needs_a_dropped_one(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'dropped_dep', 'dropped_deps': [3, 5]}, dict(CFG, **{})),
            (
                'This card needs #3, #5, which was dropped, so it cannot be built. You choose:\n'
                '- Drop it too. This card is closed as dropped and nothing more is spent on it. (choose it on the '
                'page)\n'
                '- Restore #3, #5. The dropped work comes back to the choice it had, and this card goes on. (choose '
                'it on the page)'
            ),
        )

    def test_a_pull_request_closed_says_by_whom_when_the_runner_recorded_it(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'closed', 'closed_why': 'closed by sam'}, dict(CFG, **{})),
            (
                'A pull request of this card was closed by sam. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Try again. The card builds again on a new pull request; no attempt was used. (choose it on the '
                'page)'
            ),
        )

    def test_a_pull_request_closed_with_no_record_is_only_said_closed(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'closed'}, dict(CFG, **{})),
            (
                'A pull request of this card was closed. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Try again. The card builds again on a new pull request; no attempt was used. (choose it on the '
                'page)'
            ),
        )

    def test_a_wait_that_ran_past_its_deadline(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'wait', 'wait_why': 'the database'}, dict(CFG, **{})),
            (
                'This card has not run: it waited for the database for more than 720 minutes. Fix that, then you '
                'choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Try again. The card runs again; no attempt was used. (choose it on the page)'
            ),
        )

    def test_a_wait_with_no_reason_named(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'wait'}, dict(CFG, **{})),
            (
                'This card has not run: it waited for something outside the task for more than 720 minutes. Fix '
                'that, then you choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Try again. The card runs again; no attempt was used. (choose it on the page)'
            ),
        )

    def test_a_plan_whose_questions_the_owners_record_may_waive(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'plan'}, dict(CFG, **{'approval_source': 'records'})),
            (
                'The plan checker still has questions after 6 checked rounds. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Accept the plan as it stands, with the questions open. It still needs your approval of that exact '
                'version before it lands. (choose it on the page)\n'
                '- Keep going. Six more rounds with the plan checker; the plan stays open. (choose it on the page)'
            ),
        )

    def test_a_plan_under_review_is_not_offered_to_accept(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked_why': 'plan'}, dict(CFG, **{'approval_source': 'review'})),
            (
                'The plan checker still has questions after 6 checked rounds. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Keep going. Six more rounds with the plan checker; the plan stays open. (choose it on the page)'
            ),
        )

    def test_attempts_used_up_with_every_choice_offered(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked': 'build', 'fails': 2}, dict(CFG, **{})),
            (
                'This card did not get done after 2 tries by one AI model. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Accept a simpler version. The task is cut smaller before anything is built again; until then the '
                'card waits and nothing runs. This is the recommended choice. (choose it on the page)\n'
                '- Allow more effort. It gets 3 more tries by the same models, which costs more and may fail the '
                'same way. This can be used once per card. (choose it on the page)'
            ),
        )

    def test_a_recut_and_another_model_are_named_among_the_tries(self):
        self.assertEqual(
            choicewords.choices_text(
                1, {'parked': 'build', 'fails': 3, 'recut_used': True, 'other_build': True}, dict(CFG, **{})
            ),
            (
                'This card did not get done after 3 tries by one AI model, a re-cut of the task by the planning side '
                'and one more try by a different AI model. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Accept a simpler version. The task is cut smaller before anything is built again; until then the '
                'card waits and nothing runs. This is the recommended choice. (choose it on the page)\n'
                '- Allow more effort. It gets 3 more tries by the same models, which costs more and may fail the '
                'same way. This can be used once per card. (choose it on the page)'
            ),
        )

    def test_a_spec_with_one_try(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked': 'spec', 'spec_fails': 1}, dict(CFG, **{})),
            (
                'This card did not get done after 1 try by one AI model. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Accept a simpler version. The task is cut smaller before anything is built again; until then the '
                'card waits and nothing runs. This is the recommended choice. (choose it on the page)\n'
                '- Allow more effort. It gets 3 more tries by the same models, which costs more and may fail the '
                'same way. This can be used once per card. (choose it on the page)'
            ),
        )

    def test_a_card_with_no_simpler_cut_and_no_more_effort_left(self):
        self.assertEqual(
            choicewords.choices_text(
                1, {'parked': 'build', 'fails': 3, 'recut_landed': True, 'more_used': True}, dict(CFG, **{})
            ),
            (
                'This card did not get done after 3 tries by one AI model. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)'
            ),
        )

    def test_a_kind_of_card_that_gets_one_try(self):
        self.assertEqual(
            choicewords.choices_text(1, {'parked': 'build', 'kind': 'change'}, dict(CFG, **{})),
            (
                'This card did not get done on its one try. You choose:\n'
                '- Drop it for now. The card is closed as dropped and nothing more is spent on it. Cards that need '
                'it wait. (choose it on the page)\n'
                '- Accept a simpler version. The task is cut smaller before anything is built again; until then the '
                'card waits and nothing runs. This is the recommended choice. (choose it on the page)\n'
                '- Allow more effort. It gets 3 more tries by the same models, which costs more and may fail the '
                'same way. This can be used once per card. (choose it on the page)'
            ),
        )

    def test_what_was_tried_is_said_in_words(self):
        tried = {'parked': 'build', 'fails': 9, 'recut_used': True, 'other_build': True}
        self.assertEqual(
            [
                choicewords.ran_words({'parked': 'build', 'fails': 1}, CFG),
                choicewords.ran_words(tried, CFG),
                choicewords.ran_words({'parked': 'spec', 'spec_fails': 2, 'other_spec': True}, CFG),
                choicewords.ran_words({}, CFG),
            ],
            [
                '1 try by one AI model',
                '3 tries by one AI model, a re-cut of the task by the planning side and one more try by a different '
                'AI model',
                '2 tries by one AI model and one more try by a different AI model',
                '3 tries by one AI model',
            ],
        )

    def test_what_to_do_about_a_staging_that_failed_twice_waits_for_the_machines_card_or_tries_again(self):
        self.assertEqual(
            choicewords.repair_words({'number': 41}),
            "The machine's card 41 is the fix: wait for it. Try again runs this same version once more, which only "
            'helps when the failure was outside the code, such as a service that was down.',
        )
        self.assertEqual(choicewords.repair_words(None), 'Try again runs it once more.')

    def test_a_refused_choice_names_the_choice_the_reason_and_the_park(self):
        self.assertEqual(
            choicewords.refusal_text('drop', 'it was already chosen', '62ac272c9756'),
            "Factory: the owner's choice drop was refused: it was already chosen\n\n"
            '<!-- factory-refused drop 62ac272c9756 -->',
        )


if __name__ == '__main__':
    unittest.main()
