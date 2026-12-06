"""An arrangement of tools that cannot do a day's work is said at set-up, in doctor, on the page and by `other`, with
the ways out that would in fact let every job run. The function that answers is `agents.no_tool` (the core, reusing the
guard's own refusal and the two-families rule); `chatstart.arrangement` lists the jobs, tries each change by asking the
core again, and says it. Nothing here makes a model call or reaches an account."""

import copy
import itertools
import os
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_08
import test_wizard
from chatstart import arrangement as ar
from chatstart import arrangementwords as say
from freshstart import hookless
from management import choicewords, controls
from onboarding import setup, wizard
from test_chat_words_in_setup import FILE, Setup
from unfit import unfit

from fake import CFG, FakeGitHub
from sfk import adapters, agents, answers, approvals, common, flow, sandbox
from sfk.common import FactoryError

THIS_COMPUTER = 'To accept, type: this computer'
shutil_which = shutil.which
DEPLOY = 'jobs:\n  go:\n    steps:\n      - run: ./deploy.sh\n'
REVIEW, SPEC, PLAN = 'review the change', 'review the spec', 'criticise the plan and check it'
CODEX = type(adapters.for_model({'command': ['codex']}))


class Arrangement(unittest.TestCase):
    """The table: a builder that is Claude Code and a reviewer that is Codex, whose guard is not yet shown working."""

    def setUp(self):
        self.tools = {'claude': '/bin/claude', 'codex': '/bin/codex', 'docker': '/bin/docker'}
        self.real = _paths.real_owner_checks()
        self.real.__enter__()
        self.addCleanup(self.real.__exit__, None, None, None)
        for p in (
            mock.patch('shutil.which', lambda t: self.tools.get(t)),  # which tools and cloud tools are installed
            mock.patch.object(hookless, 'TOOLS', ['kubectl']),
            mock.patch.object(sandbox, 'tool_problem', lambda c: ('', None)),  # the container program answers
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
            mock.patch.object(common, 'owner_asks', lambda what, name: None),
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
        ):
            p.start()
            self.addCleanup(p.stop)

    def arrange(self, chat='claude', reach='yes', mode='practice', one=False, box=False, signs=True):
        """(cfg, root) for one arrangement; reach is yes, no (said, not typed), typed (the owner's typed no) or none."""
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'deploy.yml').write_text(DEPLOY)
        cfg = copy.deepcopy(CFG)
        cfg['models'] = {
            'primary': {'family': 'codex', 'command': ['codex', 'exec']},
            'secondary': {'family': 'claude', 'command': ['claude', '-p']},
        }
        cfg.update(
            chat_family=chat,
            mode=mode,
            require_two_families=not one,
            destructive_reach={'yes': 'yes', 'no': 'no', 'typed': 'no', 'none': ''}[reach],
            approval_store=str(root / 'records'),
            owners=['olive'],
        )
        if box:
            cfg['sandbox'] = {'runtime': 'docker', 'image': 'x'}
        if reach == 'none' or not signs:
            shutil.rmtree(root / '.github')
        if reach == 'typed':
            approvals.make_key(root / 'records')
            answers.record_reach_no(cfg, root)
        return cfg, root

    def stopped(self, cfg, root):
        return {j for j, _, _, _ in ar.stops(cfg, root)}

    def test_every_arrangement_names_exactly_the_jobs_no_tool_may_run(self):
        for chat, reach, mode, shown, one in itertools.product(
            ('claude', 'codex'), ('yes', 'no', 'typed', 'none'), ('practice', 'real'), (False, True), (False, True)
        ):
            with mock.patch.object(CODEX, 'pretool_hook', shown):
                cfg, root = self.arrange(chat, reach, mode, one)
                got = self.stopped(cfg, root)
            reaching = reach in ('yes', 'no')  # a `no` nobody typed counts as yes; none, with no sign, as no
            want = ({SPEC, REVIEW} if reaching and not shown else set()) | (
                {PLAN} if chat == 'claude' and not one else set()
            )
            self.assertEqual(got, want, (chat, reach, mode, shown, one))

    def test_the_ways_out_are_exactly_the_smallest_sets_that_clear_every_stop(self):
        """Over every arrangement: what set-up would still refuse is a job with no tool (the guard G, the families F),
        a merge that may go live in practice mode (L: lifted by the container or the typed record) and real work with
        no container (R); each way lifts some of them, and a way is offered only if it lifts all that stand."""
        lifts = {'box': 'GLR', 'real': 'LR', 'typed': 'GL', 'claude': 'GF', 'codex': 'F'}
        for chat, reach, mode, shown, one in itertools.product(
            ('claude', 'codex'), ('yes', 'typed', 'none'), ('practice', 'real'), (False, True), (False, True)
        ):
            with mock.patch.object(CODEX, 'pretool_hook', shown):
                cfg, root = self.arrange(chat, reach, mode, one)
                got = {frozenset(c) for c in ar.choices(cfg, root)}
            g = reach == 'yes' and not shown
            stands = (
                ('G' if g else '')
                + ('F' if chat == 'claude' and not one else '')
                + ('L' if mode == 'practice' and reach != 'none' else '')
                + ('R' if mode == 'real' else '')
            )

            def clears(names, stands=stands, g=g):
                left = set(stands) - set(''.join(lifts[k] for k in names))
                if 'codex' in names and g and not set('G') & set(''.join(lifts[k] for k in names if k != 'codex')):
                    left.add('G')  # both jobs on the tool whose guard is not shown
                return not left

            keys = list(lifts)
            ok = [
                frozenset(c)
                for n in (1, 2, 3)
                for c in itertools.combinations(keys, n)
                if not {'claude', 'codex'} <= set(c) and clears(c)
            ]
            want = {c for c in ok if not any(o < c for o in ok)} if stands else set()
            self.assertEqual(got, want, (chat, reach, mode, shown, one, stands))

    def test_a_way_is_printed_in_plain_lines_with_what_it_gives_up_and_no_setting_name_in_them(self):
        cfg, root = self.arrange('claude', 'yes', 'practice', signs=False)
        text = ar.stop(cfg, root)
        first = text.splitlines()[0]
        self.assertTrue(first.startswith('Set-up stopped and wrote nothing.'), first)
        self.assertLess(len(first), 600)  # the reason in a short sentence: the guard's advice is left to the ways
        self.assertNotIn('use a model tool the kit guards', first)
        self.assertIn('1. ', text)
        for name in ('sandbox.runtime', 'require_two_families', 'jobs.reviewer'):
            self.assertTrue(
                all(name not in x for x in text.splitlines() if not x.strip().startswith('For an engineer'))
            )
        self.assertEqual(
            text.count('What you give up:'), text.count('\n1. ') + text.count('\n2. ') + text.count('\n3. ')
        )

    def test_in_practice_with_no_sign_of_a_deploy_the_typed_way_is_the_first_and_says_who_it_is_for(self):
        cfg, root = self.arrange('codex', 'yes', signs=False)
        ways = ar.ways(cfg, root)
        self.assertTrue(' '.join(ways[0]).startswith('If this is a practice project with nothing real in it'))
        self.assertGreater(len(ways), 1)  # the others are still offered, after it
        self.assertEqual(sum('For an engineer (destructive_reach no' in ' '.join(w) for w in ways), 1)
        self.assertTrue(all('For an engineer (' in w[-1] for w in ways))  # and each way keeps its line for an engineer

    def test_in_real_mode_the_order_and_the_words_are_what_they_were(self):
        cfg, root = self.arrange('codex', 'yes', 'real', signs=False)
        cfg['sandbox'] = dict(
            cfg.get('sandbox') or {}, where='this-computer'
        )  # only the guard stands: typed is offered
        chosen = ar.choices(cfg, root)
        self.assertIn(('typed',), chosen)
        ways = ar.ways(cfg, root)
        typed = ' '.join(next(w for c, w in zip(chosen, ways) if tuple(c) == ('typed',)))
        self.assertTrue(typed.startswith('Only if it is true:'), typed[:80])
        self.assertNotIn('If this is a practice project', ' '.join(' '.join(w) for w in ways))

    def test_with_a_file_that_looks_like_a_deploy_the_order_and_the_words_are_what_they_were(self):
        cfg, root = self.arrange('codex', 'yes', signs=True)
        ways = ar.ways(cfg, root)
        self.assertNotIn('If this is a practice project', ' '.join(' '.join(w) for w in ways))
        typed = next(' '.join(w) for c, w in zip(ar.choices(cfg, root), ways) if tuple(c) == ('typed',))
        self.assertTrue(typed.startswith('Only if it is true:'))
        self.assertEqual(
            ar.choices(cfg, root)[-1], ('typed',) if ('typed',) in ar.choices(cfg, root) else ar.choices(cfg, root)[-1]
        )

    def test_the_question_says_to_type_no_for_a_practice_project_and_only_there(self):
        for mode, hint in (('practice', True), ('real', False)):
            with self.subTest(mode):
                cfg, root = self.arrange('codex', 'yes', mode, signs=False)
                asked = []

                def ask(key, sentence, default, ok, _a=asked):
                    _a.append(sentence)
                    return 'yes'

                ar.ask_reach(ask, cfg, root, {})
                self.assertTrue(asked, mode)
                self.assertEqual('If this is a practice project with nothing real in it, type no.' in asked[0], hint)
                self.assertTrue(asked[0].endswith('Press Enter to keep it as yes'))

    def test_a_practice_project_with_a_deploy_sign_is_not_told_to_type_no(self):
        cfg, root = self.arrange('codex', 'yes', 'practice', signs=True)
        asked = []
        ar.ask_reach(lambda key, sentence, default, ok: asked.append(sentence) or 'yes', cfg, root, {})
        self.assertTrue(asked)
        self.assertNotIn('type no', asked[0])
        self.assertTrue(asked[0].endswith('Press Enter to keep it as yes'))

    def test_each_way_says_what_it_gives_up_for_that_way(self):
        cfg, root = self.arrange(
            'codex', 'yes', signs=False
        )  # practice, and no sign of a deploy: the typed way is first
        by = {tuple(c): ' '.join(w) for c, w in zip(ar.choices(cfg, root, typed_first=True), ar.ways(cfg, root))}
        self.assertIn('nothing; it needs docker installed', by[('box',)])
        self.assertIn('you are saying that no command of this project can change or delete anything', by[('typed',)])
        self.assertIn(
            'this project has no file that looks like a deploy: the record stands until one appears', by[('typed',)]
        )
        self.assertTrue(by[('typed',)].startswith('If this is a practice project with nothing real in it'))
        self.assertIn('an AI whose guard has not been shown could do it', by[('typed',)])
        self.assertIn('the second pair of eyes', by[('claude',)])
        self.assertIn(
            'cards marked risky will be refused until a second tool or a second reviewing account', by[('claude',)]
        )
        self.assertIn(
            'This is not the tool this chat is (Codex)', by[('claude',)]
        )  # the advice follows the chat's tool
        ctx = dict(box='', ready=False, files='0', live=False, reach='x', file='', chat='Claude Code')
        self.assertIn(
            'This is the tool this chat is, so prefer it', ' '.join(say.way(('claude',), ctx))
        )  # the same way
        self.assertNotIn('prefer the one this chat is', ' '.join(by.values()))
        self.assertIn('Name Claude Code for who builds and who reviews', by[('claude',)])
        self.assertIn('give the number of the line that begins "I found" and names them', by[('claude',)])
        self.assertIn('give docker as the container program', by[('box',)])  # no container named: the way's lines

    def test_in_practice_with_deploy_files_a_way_adds_what_the_earlier_stop_needs(self):
        cfg, root = self.arrange('codex', 'yes', 'practice')
        by = {tuple(c): ' '.join(w) for c, w in zip(ar.choices(cfg, root), ar.ways(cfg, root))}
        # real work is a way of its own (with one tool, since an unguarded Codex still stops), and one tool alone is not
        self.assertEqual(set(by), {('box',), ('real', 'claude'), ('typed',)})
        self.assertIn('no, nothing goes live here', by[('typed',)])  # the second record the practice stop needs
        self.assertIn('exact text of the 1 of them', by[('typed',)])
        self.assertIn('factory fresh --look', by[('typed',)])
        order = [tuple(c) for c in ar.choices(cfg, root)]
        self.assertEqual(order, [('box',), ('real', 'claude'), ('typed',)])  # least given up first, the record last
        self.assertTrue(by[('real', 'claude')].startswith('Choose real work and let one tool do both'))

    def test_the_head_names_the_stop_for_practice_mode_the_typed_lines_answer(self):
        cfg, root = self.arrange('codex', 'yes', 'practice')
        self.assertIn('Also: mode is practice, but a merge here may put the project live', ar.stop(cfg, root))
        cfg, root = self.arrange('codex', 'yes', 'real', signs=False)
        self.assertNotIn('Also:', ar.stop(cfg, root))

    def test_the_typed_reach_no_of_a_first_set_up_makes_the_owners_key_and_a_later_command_does_not(self):
        cfg, root = self.arrange('codex', 'none', signs=False)
        with self.assertRaises(FactoryError) as why:  # no key yet, and no first set-up of this run: not made
            answers.record_reach_no(cfg, root)
        self.assertIn(approvals.NO_KEY, str(why.exception))
        approvals.FIRST[str(root)] = {'approval_store': cfg['approval_store']}
        self.addCleanup(approvals.FIRST.pop, str(root), None)
        self.assertTrue(answers.record_reach_no(cfg, root))  # this run's set-up: the key is made, the words recorded

    def test_no_container_is_offered_where_none_is_installed_or_answering(self):
        self.tools.pop('docker')
        cfg, root = self.arrange('codex', 'yes')
        self.assertFalse(any('box' in c for c in ar.choices(cfg, root)))
        self.tools['docker'] = '/bin/docker'
        with mock.patch.object(sandbox, 'tool_problem', lambda c: ('does not answer', None)):
            self.assertFalse(any('box' in c for c in ar.choices(cfg, root)))
        self.assertTrue(any('box' in c for c in ar.choices(cfg, root)))

    def test_the_two_families_rule_is_the_one_in_the_core_and_the_guards_sentence_is_quoted_whole(self):
        cfg, root = self.arrange('claude', 'yes')
        by = {j: why for j, _, _, why in ar.stops(cfg, root)}
        self.assertEqual(by[PLAN], agents.setupstops.family_check('claude', 'claude'))
        self.assertEqual(by[REVIEW], agents.hookless_start(cfg, adapters.for_model(cfg['models']['primary']), root))
        self.assertTrue(hookless.is_refusal(by[SPEC]))

    def test_no_model_is_called_and_nothing_is_written(self):
        cfg, root = self.arrange('claude', 'yes')
        before = sorted(str(p) for p in root.rglob('*'))
        with mock.patch.object(agents, 'launch', side_effect=AssertionError('a model call')):
            ar.problem(cfg, root)
        self.assertEqual(sorted(str(p) for p in root.rglob('*')), before)

    def test_every_word_the_owner_reads_is_fit(self):
        cfg, root = self.arrange('claude', 'yes')
        self.assertEqual(unfit(ar.problem(cfg, root)), [])
        self.assertTrue(ar.problem(cfg, root).startswith('PROBLEM '))
        self.assertNotIn('cannot', ar.stop(cfg, root))

    def with_gh(self):
        bin_ = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_, True)
        (bin_ / 'gh').write_text('#!/bin/sh\nexit 0\n')
        (bin_ / 'gh').chmod(0o755)
        self.tools['gh'] = str(bin_ / 'gh')
        p = mock.patch.dict(os.environ, {'PATH': str(bin_) + os.pathsep + os.environ['PATH']})
        p.start()
        self.addCleanup(p.stop)

    def test_doctor_prints_the_stop_as_a_problem_with_the_same_ways_out(self):
        self.with_gh()
        cfg, root = self.arrange('codex', 'yes', signs=False)
        lines = []
        setup.check_setup(cfg, lines.append, root)
        mine = [x for x in lines if x.startswith('PROBLEM No tool may run these jobs')]
        self.assertEqual(len(mine), 1, lines)
        self.assertIn(SPEC + ' and ' + REVIEW, mine[0])
        for way in ar.ways(cfg, root):
            self.assertIn(way[0], mine[0])
            self.assertTrue(all(line in mine[0] for line in way))
        cfg, root = self.arrange('codex', 'none', signs=False)
        lines.clear()
        setup.check_setup(cfg, lines.append, root)
        self.assertFalse([x for x in lines if 'No tool may run' in x], lines)

    def test_a_card_that_failed_for_this_reason_offers_retry_and_the_ways_out_not_drop_simpler_or_more(self):
        cfg, root = self.arrange('codex', 'yes')
        state = {'parked': 'build', 'parked_from': 'build', 'parked_why': 'arrangement'}
        self.assertEqual(flow.allowed_choices(state, cfg), ['drop', 'retry'])
        with mock.patch('sfk.common.project_root', lambda: root):
            text = choicewords.choices_text(7, state, cfg)
        self.assertIn('not at fault', text)
        self.assertIn(SPEC, text)
        for way in ar.ways(cfg, root):
            self.assertTrue(all(line in text for line in way))
        self.assertIn('Retry', text)
        self.assertIn('Drop it for now', text)  # an owner who keeps the arrangement can put the card away
        for word in ('simpler version', 'Allow more effort'):
            self.assertNotIn(word, text)
        plain = dict(state, parked_why='')  # any other park keeps its three choices
        self.assertEqual(flow.allowed_choices(plain, cfg), ['drop', 'simpler', 'more'])

    def test_other_says_what_would_work_when_it_refuses(self):
        cfg, root = self.arrange('codex', 'none', signs=False)
        cfg['other_family'] = {'primary': 'secondary', 'secondary': 'primary'}
        approvals.make_key(root / 'records')
        with self.assertRaises(FactoryError) as why:
            controls.press(cfg, root, 'other', ['1'])
        said = str(why.exception)
        self.assertIn('the other family cannot take this card', said)
        self.assertIn('What would work: Let one tool do both the building and the reviewing', said)
        self.assertIn('second pair of eyes', said)


class TheRunnerParksThemAsTheArrangements(unittest.TestCase):
    """A card whose job no tool may run is parked as one that did not run: its reason and the ways out, not three."""

    setUp = test_w22_fs_08.Hookless.setUp
    tick = test_w22_fs_08.Hookless.tick

    def test_a_card_stopped_by_the_guard_says_so_and_offers_only_retry(self):
        said = self.tick('codex', destructive_reach='yes')
        self.assertIn('does not run here', said)
        self.assertIn('This card did not run, and it is not at fault', said)
        self.assertNotIn('Accept a simpler version', said)
        self.assertNotIn('Allow more effort', said)


class ARetryReleasesTheCardAndNothingElseDoes(unittest.TestCase):
    def parked(self):
        from sfk import runner

        gh = FakeGitHub()
        gh.add_issue(1, '## Goal\nx\n', labels=('factory', 'stage/human'))
        state = {'parked': 'build', 'parked_from': 'build', 'parked_why': 'arrangement', 'ledger': 1}
        gh.comment(1, runner.state_body(state))
        return gh, runner

    def test_retry_sends_the_card_back_to_where_it_was_and_more_and_simpler_are_refused(self):
        gh, runner = self.parked()
        for choice in ('more', 'simpler'):
            with self.assertRaises(FactoryError) as why:
                runner.release(gh, CFG, 1, choice=choice)
            self.assertIn('did not run out of attempts', str(why.exception))
        self.assertIn('released, back to build', runner.release(gh, CFG, 1, choice='retry'))


class WhatSetUpDoes(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def go(self, **more):
        answers_ = dict(test_wizard.ANSWERS, project='new', checks_on='computer', publish='n', **more)
        with mock.patch('shutil.which', lambda t: {'docker': '/bin/docker'}.get(t)):
            with mock.patch.object(hookless, 'TOOLS', ['kubectl']):
                return wizard.run(
                    self.root,
                    out=lambda *_: None,
                    answers=answers_,
                    env={},
                    prove=lambda *a: [],
                    gh=(FakeGitHub(),) * 2,
                )

    def test_set_up_stops_before_it_writes_and_a_chat_reads_the_choices_as_a_question(self):
        for more, jobs in (
            ({'chat_family': 'codex', 'destructive_reach': 'yes'}, (SPEC, REVIEW)),  # only the guard
            ({'chat_family': 'claude', 'destructive_reach': 'yes'}, (PLAN, SPEC, REVIEW)),  # and the two families
        ):
            with self.assertRaises(FactoryError) as why:
                self.go(**more)
            said = str(why.exception)
            self.assertIn('No tool may run these jobs', said)
            self.assertTrue(all(j in said for j in jobs), said)
            self.assertIn('Read this to the owner and ask which they choose', said)
            self.assertIn('\n1. ', said)
            self.assertIn('What you give up:', said)
            self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_set_up_goes_on_when_every_job_has_a_tool(self):
        self.assertEqual(
            self.go(chat_family='codex'), 0
        )  # no sign of a deploy, no cloud tool, no answer: a codex run is allowed
        self.assertTrue((self.root / '.factory' / 'config.json').exists())

    def test_a_terminal_is_told_to_choose_and_run_set_up_again(self):
        cfg, root = Arrangement.arrange(self.table(), 'codex', 'yes')
        with mock.patch('shutil.which', lambda t: {'docker': '/bin/docker'}.get(t)):
            said = ar.stop(cfg, root)
        self.assertIn('Choose one of these ways, then run set-up again:', said)
        self.assertNotIn('Read this to the owner', said)

    def table(self):
        return self if hasattr(self, 'addCleanup') and hasattr(self, 'tools') else self.setup_table()

    def setup_table(self):
        t = Arrangement('test_every_word_the_owner_reads_is_fit')
        t.setUp()
        self.addCleanup(t.doCleanups)
        return t


class EachPrintedWayGetsSetUpToItsEnd(Setup):
    """The ways set-up prints are followed, by the owner's answers, for the two states: a practice project with deploy
    files (where set-up refuses earlier for a merge that may go live) and real work that reaches a cloud. Each way ends
    with set-up written; the stop the owner met first is the one stop, with the ways that clear both."""

    TYPED = ('type its name', 'no, nothing goes live here')

    def owner(self, says, **kw):
        base = [('Which tool is this chat', 'codex'), ('Write it', 'y'), ('Send the', 'n')]
        return self.by_hand(says + base, **kw)

    def meet(self, deploy, real):
        """(the stop, the ways in it) of the first set-up with the default tools: an unguarded Codex reviews."""
        if deploy:
            self.deploy_workflow()
        says = [('does anything build or go live', 'yes'), ('cloud account or a server', 'yes')]
        if real:
            says += [
                ('practice or real', 'real'),
                ('I understand', 'yes'),
                ('To accept, type: this computer', 'this computer'),
            ]
        with self.assertRaises(FactoryError) as why:
            self.owner(says, sandbox_level=lambda c: (False, 'ok'))
        text = str(why.exception)
        ways = re.split(r'\n(?=\d+\. )', text)[1:]
        return text, ways

    def tools_line(self):
        """The number of the line about the AI tools in what set-up listed that it decided, as the owner reads it."""
        found = [x for x in self.lines if re.match(r'\s+\d+\. I found (Claude Code|Codex|neither)', x)]
        return re.match(r'\s+(\d+)\.', found[-1]).group(1) if found else ''

    def follow(self, way, real):
        """The owner's answers for one printed way, read from its own lines."""
        says = [('does anything build or go live', 'yes' if 'puts anything live' not in way else 'no')]
        if 'Choose real work' in way and not real:
            real = True
        typed = 'on a server, and type' in way
        says += [('cloud account or a server', 'no' if typed else 'yes')]
        says += [
            ('A model tool whose guard', 'no' if typed else '')
        ]  # the one question about the reach, with what was found
        if real:
            says += [
                ('practice or real', 'real'),
                ('I understand', 'yes'),
                ('To accept, type: this computer', 'this computer'),
            ]
        if 'type the words' in way or 'type "no, nothing goes live here"' in way:
            says += [self.TYPED]
        for name, fam in (('Claude Code', 'claude'), ('Codex', 'gpt')):
            if 'Name %s for who builds' % name in way:
                says += [('Numbers of the lines', self.tools_line), ('Model that writes specs', fam)]
                says += [('Model that reviews', fam), ('Allow one model family', 'y')]
        return says

    def test_every_printed_way_gets_set_up_to_its_end_in_both_states(self):
        for p in (  # a container program is installed and answers: it is still not offered where set-up is the finish
            mock.patch('shutil.which', lambda t: '/bin/docker' if t == 'docker' else shutil_which(t)),
            mock.patch.object(sandbox, 'tool_problem', lambda c: ('', None)),
        ):
            p.start()
            self.addCleanup(p.stop)
        for deploy, real in ((True, False), (False, True), (True, True)):
            self.setUp()
            text, ways = self.meet(deploy, real)
            self.assertTrue(ways, text)
            self.assertNotIn('where the guard is the container', ' '.join(ways))  # set-up writes no container settings
            if deploy and not real:
                self.assertIn(
                    'mode is practice, but a merge here may put the project live', text
                )  # the earlier stop...
                self.assertIn('wrote nothing', text)  # ...and this one, in one message
            for way in ways:
                self.setUp()
                if deploy:
                    self.deploy_workflow()
                try:
                    code = self.owner(self.follow(way, real), sandbox_level=lambda c: (False, 'ok'))
                except FactoryError as e:
                    self.fail('%s %s: %s' % (deploy, real, str(e)[:2500] + ' <- following ' + way))
                self.assertEqual(code, 0, (deploy, real, way))
                self.assertTrue((self.root / '.factory' / 'config.json').exists(), way)


class TheScanRunsOnceAndTheStopIsEarly(Setup):
    """On a large project the scan of the files is slow: the stop asks it once for every way tried, and says itself
    before the table, the costs and the question to write."""

    def slow_scan(self, seconds=0.3):
        from freshstart import signscan

        real, calls = signscan._listed, []

        def listed(*a, **k):
            calls.append(time.monotonic())
            time.sleep(seconds)  # a stand-in for a very large project
            return real(*a, **k)

        p = mock.patch.object(signscan, '_listed', listed)
        p.start()
        self.addCleanup(p.stop)
        return calls

    def test_every_way_is_tried_on_one_reading_of_the_files(self):
        from freshstart import signscan

        calls = self.slow_scan()
        self.deploy_workflow()
        cfg, root = Arrangement.arrange(self.table(), 'codex', 'yes', 'practice', signs=False)
        shutil.copytree(self.root / '.github', root / '.github')
        signscan.CACHE[:] = []
        signscan.TREES[:] = []
        started = time.monotonic()
        with mock.patch('shutil.which', lambda t: '/bin/docker' if t == 'docker' else None):
            text = ar.stop(cfg, root)
        self.assertIn('1. ', text)  # several ways were tried (each one asks the settings check and the guard)
        self.assertLessEqual(len(calls), 1, calls)  # ...and the files were read once
        self.assertLess(time.monotonic() - started, 30)

    def test_set_up_says_the_stop_before_the_table_the_costs_and_the_write(self):
        from freshstart import signscan

        calls = self.slow_scan(0.2)
        self.deploy_workflow()
        before = len(calls)
        with self.assertRaises(FactoryError) as why:
            self.by_hand([('does anything build or go live', 'no'), ('cloud account or a server', 'yes')])
        self.assertIn('No tool may run these jobs', str(why.exception))
        asked = ' '.join(self.asked)
        for later in ('Is this table right', 'Write it'):
            self.assertNotIn(later, asked)
        self.assertLess(len(calls) - before, 12, calls)  # a handful of readings in all, not one for each way
        signscan.CACHE[:] = []

    def table(self):
        t = Arrangement('test_every_word_the_owner_reads_is_fit')
        t.setUp()
        self.addCleanup(t.doCleanups)
        return t


class TheReachIsAskedWhereSetUpWouldStopForIt(Setup):
    """Where the guard of a tool stops set-up and the owner's typed no would lift it, set-up asks the question right
    there (the answers file's own no is never that record), and stops with the ways out where it is not typed."""

    QUESTION = 'A model tool whose guard'
    TYPED = 'no, nothing here reaches a cloud'

    def run_(self, reply, write='y', typing=None, **answers):
        replies = {
            'Allow one model family': 'y',
            'When a change': 'no',
            self.QUESTION: reply,
            'type its name': self.TYPED,
            '\nWrite': write,
        }
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next((v for k, v in replies.items() if prompt.startswith(k)), '')

        both = dict(FILE, project='existing', builder_model='gpt', reviewer_model='gpt', destructive_reach='no')
        with mock.patch('shutil.which', lambda t: '/bin/' + t if t in ('gcloud', 'docker') else None):
            with (
                mock.patch('sfk.common.owner_asks', side_effect=typing),
                mock.patch.object(hookless, 'TOOLS', ['gcloud']),
                mock.patch.object(sandbox, 'tool_problem', lambda c: ('', None)),  # the container program answers
            ):
                try:
                    code = wizard.run(
                        self.root, ask=ask, out=self.lines.append, answers=dict(both, **answers), file=True, env={}
                    )
                    return code, asked, ''
                except FactoryError as e:
                    return None, asked, str(e)

    def test_a_typed_no_to_the_question_is_the_record_and_set_up_goes_to_its_end(self):
        code, asked, stop = self.run_('no')
        self.assertEqual((code, stop), (0, ''))
        question = [q for q in asked if q.startswith(self.QUESTION)]
        self.assertEqual(len(question), 1, asked)
        self.assertIn('I found the cloud tools gcloud', question[0])  # what was found, said
        self.assertIn('A no written in an answers file is not that record', question[0])
        self.assertEqual(self.written()['destructive_reach'], 'no')
        self.assertIn('Your words that nothing here reaches a cloud are recorded', self.said())

    def test_with_no_typed_answer_set_up_stops_and_says_the_file_is_not_the_record(self):
        code, asked, stop = self.run_('')
        self.assertIn('No tool may run these jobs', stop)
        self.assertIn('A no written in an answers file is not that record', stop)
        self.assertIn(
            '1. If this is a practice project with nothing real in it', stop
        )  # practice, no deploy file: first
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_no_the_owner_does_not_type_when_asked_for_the_words_leaves_the_stop(self):
        code, asked, stop = self.run_('no', typing=FactoryError('type it yourself'))
        self.assertIn('No tool may run these jobs', stop)  # kept as not sure: the stop stands, with its ways
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_where_the_two_families_stop_it_too_the_question_is_asked_and_what_is_left_is_said(self):
        code, asked, stop = self.run_('no', tool='Claude Code', builder_model='claude', reviewer_model='gpt')
        self.assertTrue([q for q in asked if q.startswith(self.QUESTION)], asked)  # the guard is a reason: asked
        self.assertIn('criticise the plan and check it', stop)  # and after the typed no what is left is said
        self.assertNotIn('The codex tool does not run here', stop)  # the guard's refusal is not said twice
        self.assertFalse([q for q in asked if q.startswith('\nWrite')], asked)  # said at once, not after the write
        self.assertIn(
            'Your typed words are not kept: nothing is written before the yes', stop
        )  # accepted, then stopped
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_the_default_two_families_with_a_cloud_tool_on_the_path_go_on_with_a_typed_no(self):
        two = dict(
            builder_model='claude', reviewer_model='gpt', tool='Codex'
        )  # Claude builds, Codex reviews, chat Codex
        code, asked, stop = self.run_('no', **two)
        self.assertEqual((code, stop), (0, ''))
        self.assertEqual(self.written()['destructive_reach'], 'no')
        self.assertFalse(self.written()['require_two_families'] is False)  # two families, and the reviewer is Codex

    def test_with_no_typed_answer_the_default_stops_with_ways_that_never_name_an_unasked_question(self):
        two = dict(builder_model='claude', reviewer_model='gpt', tool='Codex')
        code, asked, stop = self.run_('', **two)
        self.assertIn('No tool may run these jobs', stop)
        self.assertIn('review the spec and review the change (codex)', stop)
        for line in stop.splitlines():
            if (
                'when set-up asks whether any command of this project' in line
            ):  # a question named in a way is a question asked
                self.assertTrue([q for q in asked if q.startswith(self.QUESTION)], asked)
        self.assertIn('prepare a container for the agents', stop)  # a container is listed where one is installed
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_the_answer_is_the_owners_own_and_never_read_from_a_file(self):
        with self.assertRaises(FactoryError) as why:
            wizard.run(
                self.root,
                out=self.lines.append,
                answers=dict(FILE, project='existing', reach_here='no'),
                file=True,
                env={},
            )
        self.assertIn('reach_here', str(why.exception))


class TheLandingAccountsOwnStatuses(unittest.TestCase):
    def gh(self, *rows):
        gh = FakeGitHub()
        gh.api = lambda path, **k: {'sha': 'c' * 40}
        gh.r = lambda p: p
        for context, creator in rows:
            gh.post_status('c' * 40, context, 'success', 'ok', creator=creator)
        return gh

    def cfg(self, lander):
        return dict(CFG, accounts=dict(CFG['accounts'], runner='bot-run', merger=lander))

    def test_the_account_set_up_named_to_land_is_trusted_for_the_statuses_the_kit_posts_itself(self):
        gh = self.gh(('factory/main', 'lander'))
        self.assertEqual(setup.ignored_status_creators(dict(self.cfg('lander'), merge_mode='job'), gh), [])

    def test_where_a_person_merges_the_flow_does_not_count_them_so_the_line_stays(self):
        got = setup.ignored_status_creators(
            dict(self.cfg('lander'), merge_mode='person'), self.gh(('factory/main', 'lander'))
        )
        self.assertEqual(len(got), 1, got)

    def test_it_is_not_trusted_for_a_status_the_kit_does_not_post_and_not_when_it_is_not_the_lander(self):
        gh = self.gh(('jenkins', 'lander'), ('factory/main', 'stranger'))
        got = setup.ignored_status_creators(self.cfg('lander'), gh)
        self.assertEqual(len(got), 2, got)
        self.assertTrue(all('not one the kit trusts' in x for x in got))
        self.assertFalse(any('settings' in x for x in got))  # a lander is named: nothing waits on the settings

    def test_with_no_lander_in_the_settings_the_sentence_says_it_holds_until_they_land(self):
        got = setup.ignored_status_creators(self.cfg(''), self.gh(('factory/main', 'lander')))
        self.assertEqual(len(got), 1, got)
        self.assertIn('no account that lands work is in the settings yet', got[0])
        other = setup.ignored_status_creators(self.cfg(''), self.gh(('jenkins', 'ci')))
        self.assertNotIn('settings', other[0])  # a CI's statuses are not about the lander


if __name__ == '__main__':
    unittest.main()
