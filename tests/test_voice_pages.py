"""The pages that were reworded to a plain, confident voice keep every limit and say each one once: what the
demo, the first-hour guide and the voice records now hold is checked here by reading the pages."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def flat(path):
    return ' '.join((ROOT / path).read_text().split())


class TheDemoPage(unittest.TestCase):
    def test_it_says_before_the_steps_that_the_kit_is_in_beta_and_what_the_walks_are(self):
        text = flat('docs/DEMO.md')
        self.assertIn('Kilburn is in beta and has not run on a real project', text)
        self.assertIn('the guard of Codex is wired and tested with a stand-in only', text)
        self.assertIn('practice mode does not protect against an agent that sets out to be unsafe', text)
        self.assertIn("The walks are the tests' walks with stand-ins, not a real run", text)
        self.assertIn('that is for the first real run to measure', text)
        self.assertNotIn('No real run has shown any of it yet', text)


class TheFirstHourPage(unittest.TestCase):
    def test_it_says_what_the_first_run_is_the_first_to_meet_and_keeps_the_unmeasured_hour(self):
        text = flat('docs/FIRST_HOUR.md')
        self.assertIn('this run is the first to meet real ones', text)
        self.assertIn('run against scripted model tools and an in-memory GitHub', text)
        self.assertIn('a real first day will settle it', text)
        self.assertIn('we have not measured this on a real first day', text)
        self.assertIn('Whether it does is for your first real card to show', text)


class TheChatInstallPage(unittest.TestCase):
    def test_each_open_point_is_named_as_what_a_real_run_will_show(self):
        text = flat('INSTALL-FOR-CHATS.md')
        for point in (
            "A real run will show what each tool's default sandbox allows",
            "A real run will show what each tool's own status command prints on a real computer",
            'which setting does that a real run will show',
        ):
            self.assertIn(point, text)
        self.assertNotIn('Not yet shown on a real run', text)


class TheVoiceRecords(unittest.TestCase):
    def test_they_do_not_tell_a_writer_to_claim_a_second_family_reviewed_the_kits_own_changes(self):
        for name in ('VOICE-0.9.2.md', 'VOICE-GUIDE-0.9.2.md'):
            text = flat('docs/program/' + name)
            self.assertNotIn('every change of the kit was reviewed by a second model family', text, name)
        guide = flat('docs/program/VOICE-GUIDE-0.9.2.md')
        self.assertIn('every check so far was made by models of one family', guide)


class ThePublishingTemplateAndTheRealRunList(unittest.TestCase):
    def test_the_release_note_template_says_tested_and_not_yet_run_and_keeps_the_one_family_fact(self):
        text = flat('docs/PUBLISHING.md')
        self.assertIn('(beta). Tested: the tests pass', text)
        self.assertIn('Not yet run: the kit has not yet met a real run', text)
        self.assertNotIn('Not proven:', text)
        self.assertIn('every change was reviewed by a second account', text)

    def test_the_real_run_list_keeps_what_the_scripted_tools_cannot_show_of_the_guard(self):
        text = flat('docs/REAL-RUN.md')
        self.assertIn(
            'The guard is tested against scripted tools, not yet against everything each real tool does', text
        )
        self.assertIn('Every check made so far was made by one family of models', text)


class TheThreatModelWording(unittest.TestCase):
    def test_what_a_real_run_will_show_is_named_and_the_limits_are_still_said(self):
        text = flat('THREAT_MODEL.md')
        self.assertIn(
            "a real repository will show whether GitHub's branch rules or rulesets cover `refs/factory/*`", text
        )
        self.assertIn('every scenario here is tested against stand-ins', text)
        self.assertIn('lists what the first real run will check', text)
        self.assertNotIn('is not yet shown on a real repository', text)
        self.assertIn(
            "the kit's pre-tool hook for Codex is wired and tested with a stand-in, and not yet run against a real "
            'Codex',
            text,
        )


class ThePrdWording(unittest.TestCase):
    def test_the_status_is_stated_as_what_is_next_and_the_status_column_keeps_its_words(self):
        text = flat('docs/program/PRD.md')
        self.assertIn('What is built and tested, and what a real run is next to show', text)
        self.assertIn('The first real run is next; so far the as-is report has been made on a copy', text)
        self.assertIn(
            'The kit has been tested with stand-ins for a real model tool, a real GitHub and a cloud account', text
        )
        self.assertIn('the go-ahead has been given, which is still to come', text)
        self.assertIn('Partly implemented | `tests/test_services.py`; not yet run for real', text)
        self.assertNotIn('marked proven', text)


class TheCodexAndPracticeSentencesMatchWhatTheKitPrints(unittest.TestCase):
    def test_the_doctor_sentence_is_the_one_the_pages_quote(self):
        import _paths  # noqa: F401  (puts scripts/ on the import path)

        from freshstart import hookless
        from management import hookcanary

        said = 'wired and tested with a stand-in, not yet run against the real tool'
        self.assertTrue(hookcanary.standin_words(False).startswith(said))
        self.assertIn(said, hookless.STATE['standin'])
        for page in ('docs/CODEX.md', 'docs/REAL-RUN.md'):
            self.assertIn(said, flat(page), page)

    def test_the_practice_sentence_is_the_one_the_pages_hold_and_the_old_words_are_gone(self):
        import _paths  # noqa: F401

        from management import pagewords

        for page in ('README.md', 'docs/FIRST_HOUR.md'):
            self.assertIn(pagewords.PRACTICE_LINE, flat(page), page)
        self.assertIn('it is tested with scripted tools, not yet run on a real container tool', pagewords.PRACTICE_LINE)
        for page in ('README.md', 'SECURITY.md', 'THREAT_MODEL.md', 'docs/HOW-IT-WORKS.md', 'docs/CODEX.md'):
            self.assertNotIn('shown with a stand-in only', flat(page), page)


class TheRewrittenPagesCarryNoOldHedge(unittest.TestCase):
    OLD = ('said plainly', 'not proven yet', 'unproven', 'not yet shown on a real run')
    PAGES = (
        'README.md',
        'docs/FAQ.md',
        'docs/COMPARISON.md',
        'docs/POSITIONING.md',
        'INSTALL-FOR-CHATS.md',
        'docs/DEMO.md',
        'THREAT_MODEL.md',
    )

    def hedges(self, text, phrases=None):
        """The old hedge phrases a page's text holds."""
        text = ' '.join(text.split()).lower()
        return [p for p in (phrases or self.OLD) if p in text]

    def test_no_rewritten_page_holds_an_old_hedge_phrase(self):
        for page in self.PAGES:
            self.assertEqual(self.hedges((ROOT / page).read_text()), [], page)

    def test_the_first_hour_holds_none_of_the_old_hedges_except_the_words_the_code_prints(self):
        text = (ROOT / 'docs' / 'FIRST_HOUR.md').read_text()
        self.assertEqual(self.hedges(text, self.OLD[:3]), [])
        self.assertEqual(
            ' '.join(text.split()).lower().count('not yet shown on a real run'), 1
        )  # the hand-over's words

    def test_a_hedge_planted_in_a_copy_of_each_page_is_caught_and_the_page_itself_is_clean(self):
        for page in self.PAGES:
            text = (ROOT / page).read_text()
            for phrase in self.OLD:
                planted = text + '\n\nNot proven yet, said plainly. Unproven. Not yet shown on a real run.\n'
                self.assertIn(phrase, self.hedges(planted), (page, phrase))
            self.assertEqual(self.hedges(text), [], page)


class ThePositioningLimits(unittest.TestCase):
    def test_the_limits_say_beta_no_real_project_yet_testers_and_one_family(self):
        text = flat('docs/POSITIONING.md')
        self.assertIn('Kilburn is in beta: it is built and tested against stand-ins,', text)
        self.assertIn('has not yet run on a real project and wants testers', text)
        self.assertIn('Every check of it so far was made by one model family', text)
        self.assertIn('its rule of two families is first met in a real run', text)


class TheKnownIssuesOpening(unittest.TestCase):
    def test_it_says_what_is_wrong_or_not_yet_run_for_real_in_this_release(self):
        text = flat('docs/KNOWN-ISSUES.md')
        self.assertIn('what is known to be wrong or not yet run for real in the current beta', text)
        self.assertNotIn('not yet proven', text)


class TheKnownIssueForCodex(unittest.TestCase):
    def test_ki_4_says_what_is_tested_and_what_is_not_yet_run_against_a_real_codex(self):
        row = [x for x in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines() if x.startswith('| KI-4 |')][0]
        row = ' '.join(row.split())
        self.assertIn(
            'pre-tool hook for Codex is wired and tested with a stand-in, and not yet run against a real Codex', row
        )
        self.assertIn("Codex's own sandbox and approval settings", row)
        self.assertNotIn('shown with a stand-in only', row)

    def test_the_prd_row_for_the_codex_guard_says_the_same(self):
        text = flat('docs/program/PRD.md')
        self.assertIn('wired and tested with a stand-in, and not yet run against a real Codex', text)
        self.assertNotIn('is unproven', text)


class TheFirstRealRunIsTwoTinyWaves(unittest.TestCase):
    def test_the_pages_that_describe_the_first_run_say_two_tiny_waves(self):
        for page in ('README.md', 'docs/FAQ.md', 'docs/REAL-RUN.md', 'docs/PUBLISHING.md', 'docs/program/PRD.md'):
            text = flat(page)
            self.assertIn('two tiny waves', text, page)
            self.assertNotIn('is one trivial task on a practice', text, page)

    def test_the_last_real_run_items_name_the_waves_the_agent_ids_the_use_lines_the_measure_and_the_owners_minutes(
        self,
    ):
        text = (ROOT / 'docs' / 'REAL-RUN.md').read_text()
        last = ' '.join(text.split('\n92. ')[1].split())
        for needle in (
            '`factory report --wave 1`',
            '`factory report --wave 2`',
            '`builder#12`, `reviewer#12`',
            '`Factory use: <family> <tokens> tokens <minutes> min`',
            "`factory report --wave 2` shows the number before the wave's first landing and the number now",
            'the plan check refuses it with \'the wave has no "limits" …\'',
            'each finished run that wrote a log leaves one comment',
            'or "met" for a number that did not reach its target',
            "The owner's minutes and the recovery effort, noted by hand",
            'not measured: no run minutes were recorded',
        ):
            self.assertIn(needle, last)
        self.assertEqual(last.lower().count('you would see'), 6)  # each of the six items says what you would see

    def test_the_refusal_the_items_name_is_the_one_the_plan_check_prints_for_a_later_wave_without_them(self):
        import _paths  # noqa: F401  (puts scripts/ on the import path)

        from sfk import plan

        said = plan.limit_problems('docs/plan/wave-2.json', {})
        self.assertEqual(len(said), 2)
        self.assertIn('the wave has no "limits"', said[0])
        self.assertIn('the wave has no "measure"', said[1])
        self.assertEqual(
            plan.limit_problems(
                'w',
                {
                    'limits': {'new_files': 3, 'new_packages': 0},
                    'measure': {'name': 'n', 'command': 'c', 'target': '5'},
                },
            ),
            [],
        )
        first_hour = flat('docs/FIRST_HOUR.md')
        self.assertIn(
            "The second wave's file also needs `limits` and a `measure`, or the plan check refuses it", first_hour
        )
        self.assertIn('`new_files` and `new_packages`', first_hour)

    def test_the_words_the_items_quote_are_the_ones_the_code_prints(self):
        import _paths  # noqa: F401  (puts scripts/ on the import path)

        from planning import wavefacts
        from reporting import report_wave

        from sfk import use

        self.assertTrue(use.LINE.match('Factory use: claude 100 tokens 2.5 min'))
        self.assertEqual(wavefacts.cost(None), 'not measured: no run records were given')
        self.assertIn(
            'not measured: no run minutes were recorded', (ROOT / 'scripts/planning/wavefacts.py').read_text()
        )
        self.assertIn('tokens not reported', (ROOT / 'scripts/reporting/report_wave.py').read_text())
        self.assertTrue(report_wave)

    def test_the_first_hour_asks_for_the_second_wave_the_two_reports_and_the_owners_minutes(self):
        text = flat('docs/FIRST_HOUR.md')
        self.assertIn('### A second tiny wave, then the report', (ROOT / 'docs' / 'FIRST_HOUR.md').read_text())
        self.assertIn("the kit counts the agents' minutes, not yours", text)
        self.assertIn('`report --wave 1` and `report --wave 2`', text)
        self.assertIn('we have not measured how much', text)


class TheReadmeSaysWhatWasRunAndWhatComesBeforeTheNextRelease(unittest.TestCase):
    def test_how_it_is_tested_names_the_hosted_runs_of_the_public_release_and_the_check_on_the_owners_mac(self):
        text = flat('README.md')
        self.assertIn(
            "for 0.9.2 the fast set ran and passed on GitHub's own hosted machines "
            '(Linux with Python 3.9 to 3.13, and macOS with Python 3.12) and the full suite ran once on Linux',
            text,
        )
        self.assertIn("for 0.9.3 the fast set also passed on a Mac with Apple's own Python 3.9", text)
        self.assertNotIn('comes before 0.9.3 is published', text)  # the Mac check and the first real run: one is done, one is next
        self.assertIn("and, for 0.9.2, the fast set on GitHub's own hosted Linux and macOS machines", text)
        self.assertNotIn('a full run on a Mac for 0.9.1', text)
        self.assertNotIn('full run on a Mac', text)


class TheFirstHourAfterTheRehearsal(unittest.TestCase):
    def test_the_guide_says_what_the_rehearsal_found_wrong(self):
        text = flat('docs/FIRST_HOUR.md')
        for said in (
            'step 5 sets it in the two loop terminals.',
            'at this point only this terminal has these tokens',
            'the section "What to send back" at the end of this page says what to write down',
            '(one for each skill of the kit, for each tool)',
            "Some things stay in your own hands: running set-up's last line and typing its yes",
            'giving a yes to names, and starting and stopping the two loops',
            'the chat runs the factory commands for you, except the few that are yours to type',
            'the chat is told never to type it',
            'the chat is told never to give it',
            'run `caffeinate -d` in another window',
            'Open the pinned issue called "Factory status page" on the repository\'s Issues tab',
            '(it contacts github.com once to see that the network answers)',
            'invite it to the organisation and give it Write access on the practice repository',
        ):
            self.assertIn(said, text)
        for old in (
            '(eighteen for each tool)',
            'you do not type factory commands',
            'a chat has no terminal',
            'in a third window',
        ):
            self.assertNotIn(old, text)
        self.assertIn('## What to send back'.replace('## ', '### '), (ROOT / 'docs' / 'FIRST_HOUR.md').read_text())

    def test_the_title_of_the_page_issue_is_the_one_set_up_gives_it_in_every_page_that_names_it(self):
        import _paths  # noqa: F401  (puts scripts/ on the import path)

        from onboarding import publish

        self.assertEqual(publish.PAGE_TITLE, 'Factory status page')
        for page in ('docs/FIRST_HOUR.md', 'docs/PRACTICE.md', 'docs/README.md'):
            self.assertIn('"Factory status page"', flat(page), page)
            self.assertNotIn('"Factory page"', flat(page), page)

    def test_the_real_run_list_says_how_it_is_ordered_and_what_the_hosted_mac_ran(self):
        text = flat('docs/REAL-RUN.md')
        self.assertIn('the items under "The first real run must check" are in the order they were added', text)
        self.assertIn(
            'has run on a hosted Mac (macOS with Python 3.12, in the checks of 0.9.2), '
            'but the kit has not been run on a real Mac',
            text,
        )
        self.assertIn('What still needs one is the container tool and the keychain items listed below', text)


if __name__ == '__main__':
    unittest.main()
