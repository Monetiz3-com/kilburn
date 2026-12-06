"""The brief package (0.9.2, track A): the text of a card with its code fences respected, and the normal form a
signature is taken of. Plain functions: no network."""

import unittest

import _paths  # noqa: F401  (finds the folders of code)

from brief import body, guard, labels, rounds, signature, text


class Sections(unittest.TestCase):
    def test_a_heading_inside_a_fence_starts_no_section(self):
        s = text.sections('## Goal\nit works\n```\n## Acceptance\nfake\n```\n')
        self.assertEqual(list(s), ['goal'])
        self.assertIn('## Acceptance', s['goal'])  # fenced lines stay in the section they are under

    def test_a_fence_of_another_kind_does_not_close_it(self):
        s = text.sections('## Goal\ng\n```\n~~~\n## Acceptance\nx\n```\n## Acceptance\nreal\n')
        self.assertEqual(s['acceptance'], 'real')

    def test_a_fence_is_closed_by_one_as_long_and_with_nothing_after_it_and_not_by_an_indented_one(self):
        """CommonMark's edges: a longer opener is not closed by a shorter fence, a closing fence has no info text, and a
        fence indented four spaces is an indented code block, not a fence."""
        longer = text.sections('## Goal\ng\n````\n```\n## Acceptance\nx\n````\n## Acceptance\nreal\n')
        self.assertEqual(longer['acceptance'], 'real')
        info = text.sections('## Goal\ng\n```\n```bash\n## Acceptance\nx\n```\n## Acceptance\nreal\n')
        self.assertEqual(info['acceptance'], 'real')
        indented = text.sections('## Goal\ng\n    ```\n## Acceptance\nreal\n')
        self.assertEqual(indented['acceptance'], 'real')

    def test_a_section_with_no_word_in_it_is_empty(self):
        self.assertEqual(text.sections('## Goal\n-\n')['goal'], '')

    def test_an_unclosed_fence_is_reported_and_closed_ones_are_not(self):
        self.assertTrue(text.open_fence('## Goal\n```\nout\n## Acceptance\nx\n'))
        self.assertFalse(text.open_fence('## Goal\n```\nout\n```\n'))

    def test_the_html_comments_are_not_read(self):
        self.assertEqual(text.sections('<!-- ## Goal\nx -->\n## Acceptance\ny')['acceptance'], 'y')


class Resolved(unittest.TestCase):
    BODY = '## Goal\nit works\n\n## Acceptance\n- old\n\n## Reach\nsrc\n'

    def test_a_reply_stands_where_the_bodys_section_was_and_a_later_one_replaces_an_earlier(self):
        got = text.resolved(self.BODY, '## Acceptance\nfirst answer\n\n## Acceptance\nsecond answer')
        self.assertIn('second answer', got)
        self.assertNotIn('first answer', got)
        self.assertNotIn('- old', got)
        self.assertLess(got.index('## Acceptance'), got.index('## Reach'))  # in its place, the other sections kept

    def test_a_section_the_body_has_none_of_is_added_and_the_text_says_whose_it_is(self):
        got = text.resolved('## Goal\nit works\n', '## Acceptance\nthe answer')
        self.assertIn('## Acceptance\nthe answer', got)
        self.assertIn('supplied in a reply', got)

    def test_with_no_reply_the_body_is_as_it_was(self):
        self.assertEqual(text.resolved(self.BODY, ''), self.BODY.strip())

    def test_a_heading_inside_a_fence_of_the_body_is_not_replaced(self):
        body = '## Goal\ng\n```\n## Acceptance\nfenced\n```\n'
        got = text.resolved(body, '## Acceptance\nthe answer')
        self.assertIn('fenced', got)


class Normal(unittest.TestCase):
    def test_whitespace_a_bullet_mark_and_blank_runs_are_no_change(self):
        a = '- export writes a CSV\n\n\n- and a total   row  \n'
        b = '*   export writes a CSV\n\n1) and a total row\n'
        self.assertEqual(text.normal(a), text.normal(b))

    def test_the_content_of_a_fence_and_of_backticks_is_kept_exactly(self):
        self.assertNotEqual(text.normal('```\na  b\n```'), text.normal('```\na b\n```'))
        self.assertNotEqual(text.normal('use `a  b`'), text.normal('use `a b`'))

    def test_case_and_punctuation_are_kept(self):
        self.assertNotEqual(text.normal('Export.'), text.normal('export'))


class Signature(unittest.TestCase):
    S = {'goal': 'g', 'acceptance': 'a', 'must not change': 'm', 'how it is undone': 'u'}

    def test_a_restatement_keeps_it_and_a_change_of_any_part_moves_it(self):
        was = signature.brief_sig(self.S, 'Paths it may change: `src/**`')
        self.assertEqual(was, signature.brief_sig(dict(self.S, goal='g  '), 'Paths it may change:   `src/**`'))
        self.assertEqual(len(was), 12)
        for part in self.S:
            self.assertNotEqual(was, signature.brief_sig(dict(self.S, **{part: 'x'}), 'Paths it may change: `src/**`'))
        self.assertNotEqual(was, signature.brief_sig(self.S, 'Paths it may change: `src/**`, `docs/**`'))
        self.assertNotEqual(was, signature.brief_sig(self.S, 'Paths it may change: `src/**`', ['use the new one']))

    def test_the_id_of_a_task_is_the_same_in_every_wave(self):
        self.assertEqual(signature.task_key('w1/a'), signature.task_key('w2/a'))
        self.assertEqual(signature.task_key('a'), 'a')


class Changed(unittest.TestCase):
    OLD = {'R-1': 'aaa', 'task:goal': 'g1', 'task:acceptance': 'a1', 'task:paths': 'p1'}
    NEW = dict(OLD, **{'_v': '2', 'task:must_not': 'm', 'task:undo': 'u', 'task:depends': 'd', 'task:risk': ''})

    def test_nothing_changed(self):
        self.assertEqual(signature.changed(self.NEW, dict(self.NEW)), [])

    def test_an_older_signature_skips_only_the_keys_version_two_added(self):
        self.assertEqual(signature.changed(self.OLD, dict(self.NEW)), [])
        self.assertEqual(signature.changed(self.OLD, dict(self.NEW, **{'R-2': 'bbb'})), ['R-2'])
        self.assertEqual(signature.changed(self.OLD, dict(self.NEW, **{'name:x': 'h'})), ['name:x'])
        self.assertEqual(signature.changed(self.OLD, dict(self.NEW, **{'task:goal': 'g2'})), ['task:goal'])

    def test_an_older_signature_without_depends_keys_is_not_changed_by_the_ones_it_never_had(self):
        now = dict(self.NEW, **{'depends:A': 'hhh'})
        self.assertEqual(signature.changed(self.OLD, now), [])
        self.assertEqual(
            signature.changed(dict(self.OLD, **{'depends:A': 'old'}), now), ['depends:A']
        )  # still compared
        self.assertEqual(
            signature.changed(dict(self.NEW, **{'depends:A': 'hhh'}), self.NEW), ['depends:A']
        )  # taken away

    def test_a_requirement_taken_away_and_a_changed_line_are_changes(self):
        now = {k: v for k, v in self.NEW.items() if k != 'R-1'}
        self.assertEqual(signature.changed(self.NEW, now), ['R-1'])
        self.assertEqual(signature.changed(self.NEW, dict(self.NEW, **{'R-1': 'bbb'})), ['R-1'])

    def test_a_risk_is_compared_as_additions_only(self):
        was = dict(self.NEW, **{'task:risk': 'risk/security'})
        self.assertEqual(signature.changed(was, dict(was, **{'task:risk': ''})), [])
        self.assertEqual(signature.changed(was, dict(was, **{'task:risk': 'risk/data,risk/security'})), ['task:risk'])

    def test_the_words(self):
        now = {'R-1': 'gone', 'task:goal': 'x'}
        got = signature.words(['R-1', 'R-2', 'task:goal'], now)
        self.assertEqual(got, ['R-1 is gone', 'R-2 is no longer assigned to this task', 'task:goal changed'])


class Guard(unittest.TestCase):
    BODY = '## Goal\ng\n\n## Acceptance\n- a\n\nPaths it may change: `src/x.py`\n'

    def say(self, login, body):
        return {'user': {'login': login}, 'body': body}

    def test_the_brief_now_moves_with_a_reply_a_paths_change_and_not_with_a_restatement(self):
        was = guard.current(self.BODY)
        self.assertNotEqual(was, guard.current(self.BODY, '## Acceptance\nsomething else'))
        self.assertNotEqual(was, guard.current(self.BODY.replace('src/x.py', 'src/**')))
        self.assertEqual(was, guard.current(self.BODY, '## Acceptance\n* a   \n'))  # the same words, a mark and spaces

    def test_the_builders_resolved_text_and_the_reviewers_sections_give_one_signature(self):
        """What the builder is shown and what the reviewers are shown are the same brief, so they are one signature."""
        for replies in (
            '',
            '## Acceptance\nnew answer',
            '## Acceptance\nfirst\n\n## Acceptance\nsecond',
            '## Goal\nother',
        ):
            with self.subTest(replies):
                self.assertEqual(
                    guard.current(self.BODY, replies), guard.current(text.resolved(self.BODY, replies), '')
                )

    def test_the_answers_of_the_owner_move_it(self):
        self.assertNotEqual(guard.current(self.BODY), guard.current(self.BODY, '', ['> use the new export']))

    def test_one_comparison_for_the_runner_and_the_merge_job(self):
        self.assertEqual(
            [guard.compare(None, 'a'), guard.compare('a', 'a'), guard.compare('a', 'b')], ['new', 'same', 'moved']
        )

    def test_the_newest_line_of_the_kits_own_accounts_is_the_one_seen(self):
        cs = [
            self.say('bot', guard.line('a' * 12, 'build_checker')),
            self.say('someone', guard.line('b' * 12, 'reviewer')),
            self.say('bot', guard.line('c' * 12, 'reviewer')),
        ]
        self.assertEqual(guard.seen(cs, 'bot'), 'c' * 12)
        self.assertEqual(guard.seen(cs, ['other', 'BOT']), 'c' * 12)
        self.assertEqual(guard.seen(cs[1:2], 'bot'), None)
        self.assertIsNone(guard.seen([self.say('bot', 'Factory brief: nonsense (x)')], 'bot'))


class Body(unittest.TestCase):
    NEW = '## Goal\ng\n\n## Acceptance\n- a\n\n## Must not change\nm\n'

    def test_a_stamped_body_is_unedited_until_a_word_of_it_changes(self):
        stamped = body.stamp(self.NEW)
        self.assertTrue(body.unedited(stamped))
        self.assertFalse(body.unedited(stamped.replace('- a', '- b')))
        self.assertFalse(body.unedited(self.NEW))  # no mark: nobody vouches for it

    def test_what_is_done_with_a_body_that_differs_from_the_task(self):
        new, before = body.stamp(self.NEW), '## Goal\ng\n\n## Acceptance\n- a\n'
        self.assertEqual(body.how(new, new, before), '')  # as it should be
        self.assertEqual(body.how(before, new, before), 'upgrade')  # exactly what the queue wrote before the marks
        self.assertEqual(body.how(body.stamp('## Goal\nold\n'), new, before), 'rewrite')  # its own, the task moved
        self.assertEqual(body.how(body.stamp('## Goal\nold\n').replace('old', 'mine'), new, before), '')  # edited
        self.assertEqual(body.how(before + 'A note of mine.\n', new, before), '')  # from before, and edited


class Rounds(unittest.TestCase):
    def say(self, login, body):
        return {'user': {'login': login}, 'body': body}

    def test_the_line_carries_the_head_for_a_round_and_for_nothing_else(self):
        self.assertEqual(rounds.line('rounds', 'a' * 40), 'Factory count: rounds +1 ' + 'a' * 40)
        self.assertEqual(rounds.line('spec_rounds', 'b' * 40), 'Factory count: spec_rounds +1 ' + 'b' * 40)
        self.assertEqual(rounds.line('fails', 'a' * 40), 'Factory count: fails +1')
        self.assertEqual(rounds.line('rounds'), 'Factory count: rounds +1')

    def test_the_distinct_heads_since_the_last_reset_by_the_runners_lines_only(self):
        a, b = 'a' * 40, 'b' * 40
        cs = [
            self.say('bot', rounds.line('rounds', a)),
            self.say('bot', rounds.line('rounds', a)),  # the same head twice is one
            self.say('someone', rounds.line('rounds', 'c' * 40)),  # not the runner's
            self.say('bot', 'Factory count: rounds +1'),  # an old line has no head: it names none
            self.say('bot', rounds.line('rounds', b)),
            self.say('bot', rounds.line('spec_rounds', 'd' * 40)),  # the other side's
        ]
        self.assertEqual(rounds.heads(cs, 'bot'), [a, b])
        self.assertEqual(rounds.heads(cs, 'bot', 'spec_rounds'), ['d' * 40])
        self.assertEqual(rounds.heads(cs + [self.say('bot', 'Factory count: rounds reset')], 'bot'), [])
        self.assertEqual(rounds.heads(cs + [self.say('bot', 'Factory count: * reset')], 'bot'), [])

    def test_a_head_the_ledger_holds_is_not_written_again(self):
        cs = [self.say('bot', rounds.line('rounds', 'a' * 40))]
        self.assertTrue(rounds.counted(cs, 'bot', 'a' * 40))
        self.assertFalse(rounds.counted(cs, 'bot', 'b' * 40))

    def test_the_builds_are_the_builders_started_attempts_and_a_reset_does_not_take_them_back(self):
        cs = [
            self.say('bot', 'Factory attempt: fails +1 (builder, started)'),
            self.say('bot', 'Factory attempt: fails -1 (void)'),
            self.say('bot', 'Factory count: fails reset'),
            self.say('bot', 'Factory attempt: fails +1 (builder, started)'),
            self.say('bot', 'Factory attempt: fails +1 (build_checker, started)'),  # a reviewer's run is no build
            self.say('someone', 'Factory attempt: fails +1 (builder, started)'),
        ]
        self.assertEqual(rounds.builds(cs, 'bot'), 2)


class Labels(unittest.TestCase):
    RISK = {'risk/a', 'risk/b'}

    def test_the_plan_adds_what_the_card_lacks(self):
        self.assertEqual(labels.to_add(['risk/a', 'risk/b'], ['risk/a', 'factory']), ['risk/b'])

    def test_only_a_label_the_kit_put_on_and_the_plan_dropped_is_said_to_be_dropped(self):
        have = ['risk/a', 'risk/b', 'factory']
        self.assertEqual(labels.dropped(['risk/a'], have, self.RISK, {'risk/a', 'risk/b'}), ['risk/b'])
        self.assertEqual(labels.dropped(['risk/a'], have, self.RISK, {'risk/a'}), [])  # a person's own label
        self.assertEqual(labels.dropped([], have + ['stage/build'], self.RISK, {'stage/build'}), [])  # not a risk

    def test_a_note_said_by_any_of_the_kits_accounts_is_said(self):
        note = {'user': {'login': 'merger'}, 'body': labels.NOTE % 'risk/b'}
        self.assertEqual(labels.unsaid(['risk/b'], [note], {'runner', 'merger'}), [])
        self.assertEqual(labels.unsaid(['risk/b'], [note], 'runner'), ['risk/b'])
        back = {'user': {'login': 'runner'}, 'body': labels.BACK % 'risk/b'}
        self.assertEqual(labels.unsaid_back(['risk/b', 'risk/a'], [back], {'runner'}), ['risk/a'])

    def test_a_note_is_said_once(self):
        note = {'user': {'login': 'bot'}, 'body': labels.NOTE % 'risk/b'}
        self.assertIn('an owner removes the label to release its review', note['body'])
        self.assertEqual(labels.unsaid(['risk/b'], [], 'bot'), ['risk/b'])
        self.assertEqual(labels.unsaid(['risk/b'], [note], 'bot'), [])
        self.assertEqual(labels.unsaid(['risk/b'], [dict(note, user={'login': 'someone'})], 'bot'), ['risk/b'])


if __name__ == '__main__':
    unittest.main()
