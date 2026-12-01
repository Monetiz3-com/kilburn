"""docs/PACKS.md says what the pack reader and the owners of the parts do at this commit; this holds each name, limit
and example to the code, so a part that gains its owner (or a limit that moves) fails here until the page changes."""

import inspect
import json
import re
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from teampack import glossary, reader, rules
from test_commands_doc import commands

from sfk import servers

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'PACKS.md').read_text()


def section(heading):
    """The text under `## heading`, up to the next heading outside a code block (an example holds `## Do`)."""
    out, on, fenced = [], False, False
    for line in TEXT.splitlines():
        fenced ^= line.startswith('```')
        if not fenced and line.startswith('## '):
            if on:
                break
            on = line == '## ' + heading
        elif on:
            out.append(line)
    return '\n'.join(out)


def ticked(text):
    return re.findall(r'`([^`\n]+)`', text)


class Page(unittest.TestCase):
    def test_the_six_parts_are_the_readers_parts(self):
        line = re.search(r'The six parts are (.*?);', TEXT, re.S).group(1)
        named = [x.replace('.md', '').replace('.json', '') for x in ticked(line)]
        self.assertEqual(sorted(named), sorted(reader.PARTS))

    def test_the_limits_are_the_readers_constants(self):
        text = TEXT.split('## What a pack is', 1)[1].split('## Who may', 1)[0]
        want = {
            '10': reader.PACKS,
            '60': reader.PACK_FILES,
            '20': reader.FILE_BYTES // 1024,
            '500': reader.COMMAND_CHARS,
        }
        for shown, value in want.items():
            self.assertIn('`%s`' % shown, text)
            self.assertEqual(int(shown), value)
        self.assertEqual(reader.FILE_BYTES % 1024, 0)

    def test_the_sizes_of_a_skill_a_convention_and_a_glossary_are_the_codes(self):
        from sfk import pack

        text = section('What is only read, and what is checked')
        for shown, value in {
            '4000': rules.SKILL_CHARS,
            '12000': rules.ALL_CHARS,
            '60': pack.CONVENTION_LINES,
            '200': glossary.MOST_LINES,
            '300': glossary.MOST_LINE,
        }.items():
            self.assertIn('`%s`' % shown, text)
            self.assertEqual(int(shown), value)

    def test_each_part_is_said_checked_only_when_it_has_an_owner(self):
        rows = {
            re.match(r'\| `([a-z.]+?)(?:\.md|\.json)?` \|', r).group(1): r
            for r in section('What is only read, and what is checked').splitlines()
            if re.match(r'\| `', r)
        }
        self.assertEqual(sorted(rows), sorted(reader.PARTS))
        for part, row in rows.items():
            cells = [c.strip() for c in row.strip('|').split('|')]
            owner = reader.owner_of(part)
            owned = owner is not None
            where = (
                'docs/PACKS.md, table "What is only read, and what is checked", the row of `%s`: change the cell' % part
            )
            self.assertEqual(
                'not yet' not in cells[2], owned, '%s "Checked by factory pack check" (%s)' % (where, part)
            )
            self.assertEqual(
                cells[3].startswith('none'),
                part in ('skills', 'conventions', 'glossary', 'closed'),
                '%s "Proof before it lands" (%s)' % (where, part),
            )
            self.assertNotIn('not yet', cells[3], '%s "Proof before it lands" (%s)' % (where, part))
            if owned:  # a proof is an owner's own `prove`, not the default that finds nothing wrong
                self.assertEqual(
                    owner.prove.__name__ != '<lambda>',
                    cells[3].startswith('yes'),
                    '%s "Proof before it lands": it says %r (%s)' % (where, cells[3][:30], part),
                )

    def test_profile_keys_and_the_commands_a_profile_lists_are_the_codes(self):
        from teampack import profilecheck

        from sfk import common

        text = section('What is only read, and what is checked')
        keys = re.search(r'with the keys (.*?); a profile\s+may not', text, re.S).group(1)
        allowed = set(common.PACK_KEYS) | {'settings'} | set(common.PACK_SETTINGS)
        self.assertEqual(sorted(re.findall(r'`(\w+)`', keys)), sorted(allowed))
        files = {'.factory/packs/t/profiles/x.json': json.dumps({'all_cmd': 'run all'})}
        self.assertEqual([w for w, _ in profilecheck.pack_commands(files)], ['t/x: all tests'])
        self.assertIn('profiles list two', ' '.join(TEXT.split()))

    def test_a_pack_profile_is_merged_over_the_kits_and_fills_the_settings_the_config_leaves(self):
        from sfk import common

        kit = common.gate_profiles()['sbt']
        got = common.merge(kit, {'all_cmd': 'other', 'settings': {'acceptance_tests': ['x/**']}})
        self.assertEqual(got['all_cmd'], 'other')  # key by key: what the pack names wins, the rest stays the kit's
        self.assertEqual(got['settings']['acceptance_tests'], ['x/**'])
        self.assertEqual(got['settings']['acceptance_test_cmd'], kit['settings']['acceptance_test_cmd'])
        cfg = common.with_gate_profile({'gate_profile': 'sbt'})
        for key in ('acceptance_tests', 'acceptance_test_cmd'):  # a setting the config does not set comes from it
            self.assertEqual(cfg[key], kit['settings'][key])
        self.assertEqual(
            common.with_gate_profile({'gate_profile': 'sbt', 'acceptance_tests': ['mine/**']})['acceptance_tests'],
            ['mine/**'],
        )
        self.assertIn('which files count as acceptance tests', ' '.join(TEXT.split()))

    def test_the_closed_file_is_read_and_checked_and_the_page_no_longer_says_otherwise(self):
        self.assertIsNotNone(
            find_spec('teampack.closed'),
            'docs/PACKS.md says closed.json is read: change the closed.json row and its sentence',
        )
        self.assertNotIn('the code that reads the file is not', TEXT)

    def test_a_server_recipe_has_the_keys_the_page_names(self):
        text = section('What is only read, and what is checked')
        keys = re.search(r'with (`start`.*?`for`)', text, re.S).group(1)
        self.assertEqual(ticked(keys), list(servers.KEYS))

    def test_a_server_recipe_is_checked_shown_and_proven_as_the_page_says(self):
        from teampack import serverpart

        from sfk import pack

        self.assertIsNotNone(
            reader.owner_of('servers'), 'docs/PACKS.md says a server is checked and proven: change the servers row'
        )
        recipe = {'.factory/packs/t/servers/x.json': '{"start": "run it", "ready": "true", "stop": "end it"}'}
        shown = [what for what, _ in serverpart.pack_commands(recipe)]
        self.assertEqual(len(shown), 3)  # start, ready and stop, each in full
        self.assertIn(
            'start`, `ready` and `stop`', ' '.join(TEXT.split()).replace('its `start`, `ready`', '`start`, `ready`')
        )
        self.assertIn(
            'server x: the file is not JSON', pack.servers_check({'.factory/packs/t/servers/x.json': 'bad'})[0]
        )
        self.assertTrue(callable(pack.servers_prove))

    def test_each_shipped_pack_carries_the_server_the_page_names(self):
        text = section('The packs the kit ships')
        for pack, server in {'jvm-sbt': 'postgres', 'jvm-maven-gradle': 'postgres', 'react': 'dev-server'}.items():
            self.assertTrue((ROOT / 'packs' / pack / 'servers' / (server + '.json')).is_file(), pack)
            self.assertIn('`%s`' % server, text)
        self.assertEqual(len(list((ROOT / 'packs').glob('*/servers/*.json'))), 3)

    def test_the_commands_are_the_parsers_actions(self):
        table = section('The commands')
        rows = re.findall(r'^\| `factory pack (\w+)', table, re.M)
        pack = commands()['pack']
        actions = next(a for a in pack._actions if a.dest == 'action').choices
        self.assertEqual(sorted(rows), sorted(actions))

    def test_the_shipped_packs_are_the_folders_of_packs(self):
        shipped = sorted(p.name for p in (ROOT / 'packs').iterdir() if (p / 'pack.json').is_file())
        text = section('The packs the kit ships')
        names = text.strip().split('Each says')[0]  # the shipped names come before the sentence on how they are used
        self.assertEqual(sorted(ticked(re.sub(r'\([^)]*\)', '', names))), shipped)

    def test_the_worked_example_reads_clean(self):
        from sfk import pack

        text = section('Writing your own pack: a worked example')
        blocks = re.findall(r'`(\.factory/packs/team/[^`]+)`[^\n]*\n\n```\w*\n(.*?)```', text, re.S)
        got = {p: b for p, b in blocks}
        self.assertEqual(len(got), 4, sorted(got))
        self.assertEqual(json.loads(got['.factory/packs/team/pack.json'])['name'], 'team')
        self.assertEqual(pack.problems(got), [])

    def test_a_server_that_is_not_valid_is_refused_and_so_is_a_part_nothing_reads(self):
        from sfk import pack

        got = {
            '.factory/packs/t/pack.json': '{"name": "t", "summary": "s", "applies_to": []}',
            '.factory/packs/t/servers/x.json': 'not json',
        }
        self.assertTrue(any('not JSON' in x for x in pack.problems(got)))
        with mock.patch.dict(reader.OWNERS):
            reader.OWNERS.pop('closed', None)
            got['.factory/packs/t/closed.json'] = '[]'
            self.assertTrue(any('cannot read' in x and 'closed.json' in x for x in pack.problems(got)))


class WhenAServerRunsIsSaid(unittest.TestCase):
    def test_the_page_says_a_servers_proof_runs_after_the_owner_approves_at_the_landing_step(self):
        text = ' '.join(TEXT.split())
        self.assertNotIn('is not settled in the code yet', text)
        for claim in ('after you approve', 'at the landing step', 'does not land'):
            self.assertIn(claim, text, 'docs/PACKS.md: say when a server runs, as the code does it')
        self.assertNotIn('before you are asked to approve', text)


class WhenAServersProofRuns(unittest.TestCase):
    def test_the_proof_runs_in_the_merge_jobs_landing_step_after_the_approvals_are_read_again(self):
        import inspect

        from sfk import mergejob

        source = inspect.getsource(mergejob.process)
        self.assertLess(source.index('missing = need(carried)'), source.index('pack_proof(work, main_sha, cfg)'))
        self.assertLess(source.index('pack_proof(work, main_sha, cfg)'), source.index('graded_tree = '))
        text = ' '.join(TEXT.split())
        self.assertIn('after you approve, at the landing step, each server of the change is started', text)
        self.assertIn('None of them has been run when you read it', text)
        self.assertIn('the card says it did not pass its proof', text)  # the comment the merge job writes
        self.assertIn('did not pass its proof', source)

    def test_closed_paths_are_taken_by_the_merge_job_and_the_plan_check(self):
        from sfk import mergejob, scope

        self.assertIn('pack.closed_problems', inspect.getsource(mergejob.in_scope))
        self.assertIn('closed_paths', inspect.getsource(scope))
        self.assertIn("the merge job's guard and the plan check take", ' '.join(TEXT.split()))


class AProfileIsProvedAtTheLandingStep(unittest.TestCase):
    def test_the_two_places_say_the_same_and_the_owner_has_a_proof_that_reads_its_recorded_output(self):
        from sfk import pack

        text = ' '.join(TEXT.split())
        self.assertNotIn('nothing proves it before it lands', text)
        self.assertEqual(text.count('proved only at the landing step, after you approve'), 2)
        self.assertNotEqual(reader.owner_of('profiles').prove.__name__, '<lambda>')
        self.assertIn('its patterns read', inspect.getsource(pack.profiles_prove))  # the recorded-output proof


class TheShippedPacksCarryNoProfile(unittest.TestCase):
    def test_no_shipped_pack_has_a_profile_and_the_page_says_so(self):
        for pack in (ROOT / 'packs').iterdir():
            if (pack / 'pack.json').is_file():
                self.assertFalse(
                    (pack / 'profiles').exists(), '%s: say in docs/PACKS.md that it has a profile' % pack.name
                )
        self.assertIn('The shipped packs carry skills and servers and no profile', ' '.join(TEXT.split()))
        kit = sorted(p.stem for p in (ROOT / 'profiles').glob('*.json'))
        for name in ('sbt', 'maven', 'gradle'):
            self.assertIn(name, kit)


if __name__ == '__main__':
    unittest.main()
