"""Kilburn's own call is ONE table over measured facts: the shape rows (first match among themselves), the answer
about a new private repository, then every hazard together, each named in the reasons. Driven with facts directly: the
test through `factory fresh --look` comes with the look (lane P). A removal proof rebuilds the function from its own
source with one rule taken out, and the case that rule decides must flip."""

import inspect
import itertools
import types
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import freshcall

BASE = dict.fromkeys(freshcall.BOOLS, False)
BASE.update(files=20, commits=30, source=15, old_files=0, old_bytes=0, git=True, origin=True, new_repo='no')
HAZ = {
    'large': {'old_files': 900},
    'deploy': {'deploy_sign': True},
    'hooks': {'merge_hooks': True},
    'older': {'older_install': True},
    'timed': {'timed_job_writes': True},
    'wiring': {'outside_wiring': True},
    'reads': {'checks_read_instruction_files': True},
}


def facts(*names, **extra):
    out = dict(BASE, **extra)
    for n in names:
        out.update(HAZ[n])
    return out


def call(*names, **extra):
    return freshcall.fresh_call(facts(*names, **extra))


def variant(old, new):
    """The function with one rule's text changed: a module built from the source."""
    src = inspect.getsource(freshcall).replace('from .common', 'from sfk.common')
    assert old in src, old
    mod = types.ModuleType('freshcall_variant')
    exec(compile(src.replace(old, new), 'freshcall_variant', 'exec'), mod.__dict__)  # noqa: S102
    return mod.fresh_call


class ShapeRows(unittest.TestCase):
    def test_notes_or_pages_cannot_be_told_and_ask(self):
        for may in ('yes', 'no'):
            self.assertEqual(call(files=3, notes_only=True, new_repo=may)[0], 'ask')

    def test_the_kits_own_archive_is_not_source_and_the_folder_is_new(self):
        self.assertEqual(call(files=0, archive=True), ('new', ['archive'], []))
        self.assertNotEqual(call(archive=True)[0], 'new')  # with other files it is not counted among them

    def test_an_empty_folder_is_new(self):
        self.assertEqual(call(files=0, git=False, origin=False, commits=0, source=0), ('new', ['empty'], []))

    def test_forty_files_and_no_git_is_existing_and_nothing_is_written_before_git(self):
        got = call(files=40, source=40, git=False, origin=False, commits=0)
        self.assertEqual(got, ('in_place', ['not_git', 'healthy'], ['git_first']))

    def test_a_git_folder_with_no_history_no_origin_no_source_is_new(self):
        self.assertEqual(call(files=2, commits=0, origin=False, source=0)[0], 'new')
        self.assertNotEqual(call(files=2, commits=0, origin=False, source=1)[0], 'new')

    def test_a_new_project_that_holds_a_danger_is_not_new_the_facts_disagree(self):
        for shape in (
            {'files': 0},
            {'files': 0, 'archive': True},
            {'files': 2, 'commits': 0, 'origin': False, 'source': 0},
        ):
            for name in HAZ:
                got = call(name, **shape)
                self.assertEqual(got[0], 'ask', (shape, name))
                self.assertTrue(got[1][0].startswith('disagree:'))
            held = call(must_stay=True, **shape)
            self.assertEqual(held[0], 'ask')
            self.assertIn('must_stay', held[1])  # the reasons name it, as they name every hazard


class TheContractIsStrict(unittest.TestCase):
    def test_a_missing_or_mistyped_fact_is_a_question_never_a_guess(self):
        for key in freshcall.BOOLS + freshcall.COUNTS + ('new_repo',):
            for bad in ('missing', None, 'yes', 1.5, float('nan'), -1, [], 1, True):
                good = BASE.get(key)
                if bad == 'missing':
                    f = {k: v for k, v in BASE.items() if k != key}
                else:
                    f = dict(BASE, **{key: bad})
                    if type(bad) is type(good) and (not isinstance(bad, int) or bad >= 0):
                        continue  # a fact of the right type is read
                    if key == 'new_repo' and isinstance(bad, str):
                        continue
                    if key in freshcall.COUNTS and type(bad) is int and bad >= 0:
                        continue
                self.assertEqual(freshcall.fresh_call(f), ('ask', ['unreadable:%s' % key], []), (key, bad))

    def test_what_is_no_dict_is_a_question_too(self):
        for bad in (None, [], 'x'):
            self.assertEqual(freshcall.fresh_call(bad)[0], 'ask')

    def test_any_text_but_yes_for_the_repository_is_no(self):
        for text in ('no', 'unsure', 'maybe', 'YES ', ''):
            self.assertNotEqual(call('large', new_repo=text)[0], 'new_home', text)
        self.assertEqual(call('large', new_repo='yes')[0], 'new_home')


class HazardRows(unittest.TestCase):
    def test_a_small_project_with_no_old_way_is_healthy_and_nothing_is_hidden(self):
        self.assertEqual(call(new_repo='yes'), ('in_place', ['healthy'], []))

    def test_only_small_harmless_instruction_files_stay_visible(self):
        self.assertEqual(call(harmless=True), ('in_place', ['harmless'], ['keep_visible']))

    def test_a_deploy_sign_alone_never_gives_a_new_home_nor_the_healthy_row(self):
        for may in ('yes', 'no', 'unsure'):
            self.assertEqual(call('deploy', new_repo=may), ('in_place', ['deploy_sign'], ['deploy_sign']), may)

    def test_wiring_outside_the_repository_is_a_hazard_even_when_no_file_shows_a_deploy(self):
        for may in ('yes', 'no'):
            self.assertEqual(call('wiring', new_repo=may), ('in_place', ['outside_wiring'], ['outside_wiring']), may)

    def test_an_older_install_alone_is_in_place_with_an_upgrade(self):
        for may in ('yes', 'no'):
            self.assertEqual(call('older', new_repo=may), ('in_place', ['older_install'], ['older_install']))

    def test_a_size_setting_of_the_wrong_kind_is_the_default_and_said(self):
        for bad in ('x', None, 0, -3, 2.5, True, []):
            got = freshcall.fresh_call(facts(old_files=300), {'fresh_old_files': bad})
            self.assertEqual(got[1], ['large', 'default:fresh_old_files'], bad)  # 300 is over the default 200
        got = freshcall.fresh_call(facts(old_bytes=1), {'fresh_old_bytes': 'x', 'fresh_old_files': 'y'})
        self.assertEqual(got[1], ['healthy', 'default:fresh_old_files', 'default:fresh_old_bytes'])

    def test_the_size_is_the_settings_rows(self):
        self.assertEqual(freshcall.fresh_call(facts(old_files=11), {'fresh_old_files': 10})[1], ['large'])
        self.assertEqual(call(old_files=11)[1], ['healthy'])
        self.assertEqual(call(old_bytes=6_000_000)[1], ['large'])

    def test_the_repository_must_stay_is_in_place_with_every_gate_on(self):
        got = call('large', 'deploy', new_repo='yes', must_stay=True)
        self.assertEqual(got[0], 'in_place')
        self.assertIn('every_gate', got[2])
        self.assertEqual(got[1], ['deploy_sign', 'large', 'must_stay'])

    def test_a_deploy_with_wiring_outside_is_a_question_and_new_home_only_when_typed(self):
        self.assertEqual(call('deploy', 'wiring', new_repo='yes')[0], 'question')
        self.assertEqual(freshcall.QUESTION_DEFAULT, 'in_place')
        self.assertEqual(call('deploy', 'wiring', new_repo='yes', typed_new_home=True)[0], 'new_home')
        self.assertEqual(call('deploy', new_repo='yes', typed_new_home=True)[0], 'in_place')  # nothing to ask


MATRIX = [  # (hazards, answer with permission, answer without, reasons)
    (('large', 'deploy'), 'question', 'in_place', ['deploy_sign', 'large']),
    (('large', 'hooks'), 'new_home', 'in_place', ['merge_hooks', 'large']),
    (('older', 'deploy'), 'in_place', 'in_place', ['older_install', 'deploy_sign']),
    (('older', 'timed'), 'new_home', 'in_place', ['older_install', 'timed_job_writes']),
    (('older',), 'in_place', 'in_place', ['older_install']),
    (('older', 'hooks'), 'in_place', 'in_place', ['older_install', 'merge_hooks']),
    (('hooks',), 'in_place', 'in_place', ['merge_hooks']),
    (('hooks', 'deploy'), 'in_place', 'in_place', ['merge_hooks', 'deploy_sign']),
    (('deploy', 'wiring'), 'question', 'in_place', ['deploy_sign', 'outside_wiring']),
    (('wiring',), 'in_place', 'in_place', ['outside_wiring']),
    (('reads',), 'new_home', 'in_place', ['checks_read_instruction_files']),
]


class Combinations(unittest.TestCase):
    def test_every_combination_with_and_without_permission(self):
        for names, yes, no, reasons in MATRIX:
            for may, want in (('yes', yes), ('no', no), ('unsure', no), ('maybe', no)):
                answer, why, duties = call(*names, new_repo=may)
                self.assertEqual((answer, why), (want, reasons), (names, may))
                if answer in ('in_place', 'question'):
                    self.assertEqual(sorted(duties), sorted(reasons), (names, may))  # a duty for each reason
                else:
                    self.assertEqual(duties, [])

    def test_typed_new_home_changes_only_the_question(self):
        for names, yes, no, _ in MATRIX:
            for may in ('yes', 'no'):
                typed = call(*names, new_repo=may, typed_new_home=True)[0]
                self.assertEqual(typed, 'new_home' if (may == 'yes' and yes in ('question', 'new_home')) else no)

    def test_the_same_facts_give_the_same_answer_twice_whatever_their_order(self):
        f = facts('deploy', 'large', new_repo='yes')
        again = dict(reversed(list(f.items())))
        self.assertEqual(freshcall.fresh_call(f), freshcall.fresh_call(again))
        self.assertEqual(freshcall.fresh_call(f), freshcall.fresh_call(f))

    def test_no_combination_of_hazards_is_ever_healthy_or_new(self):
        for k in range(1, 4):
            for names in itertools.combinations(HAZ, k):
                for may in ('yes', 'no'):
                    got = call(*names, new_repo=may)
                    self.assertIn(got[0], ('in_place', 'question', 'new_home'))
                    self.assertNotIn('healthy', got[1])
                    self.assertEqual(len(got[1]), len(names), (names, got))  # a reason for each hazard


class Removals(unittest.TestCase):
    """Each rule taken out of the function's own source flips the case it decides."""

    def flips(self, old, new, *names, **extra):
        self.assertNotEqual(variant(old, new)(facts(*names, **extra)), call(*names, **extra), old)

    def test_each_shape_row(self):
        for name, shape in (
            ("f['files'] and f['notes_only']", {'files': 3, 'notes_only': True}),
            ("f['archive'] and not f['files']", {'files': 0, 'archive': True}),
            ("not f['files']", {'files': 0}),
            ("f['git'] and not f['commits']", {'files': 2, 'commits': 0, 'origin': False, 'source': 0}),
        ):
            self.assertNotEqual(variant(name, 'False')(facts(**shape)), call(**shape), name)

    def test_each_hazard_row(self):
        self.flips("if f['must_stay']:", 'if False:', 'large', 'deploy', new_repo='yes', must_stay=True)
        self.flips('if strong and may:', 'if False:', 'reads', new_repo='yes')
        self.flips('    if not hazards:', '    if False:')
        self.flips("'outside_wiring' in hazards)", 'False)', 'wiring', 'large', new_repo='yes')
        self.flips("(deploys and 'outside_wiring' in hazards)", 'False', 'deploy', 'wiring', new_repo='yes')
        self.flips("if hazards or f['must_stay']:", 'if False:', 'deploy', files=0)
        self.flips("or f['old_bytes'] > c['fresh_old_bytes']", 'or False', old_bytes=9_000_000)

    def test_the_contract_check(self):
        self.assertNotEqual(variant('type(f.get(k)) is not bool', 'False')(dict(BASE, git=None))[0], 'ask')
        self.assertNotEqual(variant('type(f.get(k)) is not int or f[k] < 0', 'False')(dict(BASE, files=-1))[0], 'ask')

    def test_first_match_flips_a_matrix_case(self):
        """Taking the new-home row before the deploy question (the first rule that matches wins) sends a large old way
        with a deploy sign to a new home, which the table never gives without the owner's typed words."""
        src = inspect.getsource(freshcall)
        a = "    if (deploys or 'outside_wiring' in hazards) and may"
        b = "    if strong and may:\n        return 'new_home', hazards, []\n"
        self.assertIn(a, src)
        mod = types.ModuleType('first_match')
        exec(
            compile(src.replace(b, '').replace(a, b + a).replace('from .common', 'from sfk.common'), 'fm', 'exec'),
            mod.__dict__,
        )  # noqa: S102
        f = facts('deploy', 'large', new_repo='yes')
        self.assertEqual(freshcall.fresh_call(f)[0], 'question')
        self.assertEqual(mod.fresh_call(f)[0], 'new_home')


if __name__ == '__main__':
    unittest.main()
