"""The plan reader and the list that needs a second yes (scripts/infra/plan.py, refused.py, refused.json): golden words
for four plans, a plan file swapped for a link, the widening of access, the cost, and each rule seen failing when it is
taken away (the removal proofs are cases of their own)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import plan as planner

from sfk import infrarules as refused

POLICY = '{"Statement":[{"Effect":"Allow","Action":%s}]}'


def change(address, kind, actions, after=None):
    return {'address': address, 'type': kind, 'change': {'actions': actions, 'after': after or {}}}


PLANS = {
    'a DNS record': [change('cloudflare_record.www', 'cloudflare_record', ['create'])],
    'a bucket made': [change('aws_s3_bucket.logs', 'aws_s3_bucket', ['create'])],
    'a database replaced': [change('aws_db_instance.main', 'aws_db_instance', ['delete', 'create'])],
    'a type never seen': [change('acme_vault.core', 'acme_vault', ['delete'])],
}
GOLDEN = {
    'a DNS record': 'This plan makes 1, changes 0, removes 0 and replaces 0. Cost: unknown, so it needs you.',
    'a bucket made': 'This plan makes 1, changes 0, removes 0 and replaces 0. Cost: unknown, so it needs you.',
    'a database replaced': 'This plan makes 0, changes 0, removes 0 and replaces 1. '
    'Replaced: aws_db_instance.main (aws_db_instance). Cost: unknown, so it needs you.',
    'a type never seen': 'This plan makes 0, changes 0, removes 1 and replaces 0. '
    'Removed: acme_vault.core (acme_vault). Cost: unknown, so it needs you. '
    'Not understood, so it needs you: acme_vault.core is a kind of resource the reader does not know (acme_vault).',
}


class Reader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def plan(self, changes, cost=None, **top):
        Path(self.root, 'plan.json').write_text(json.dumps(dict({'resource_changes': changes}, **top)))
        if cost is not None:
            Path(self.root, 'plan.json.cost').write_text(cost)
        return planner.read('plan.json', self.root)

    def test_the_words_of_four_plans_are_what_the_page_says_and_the_same_every_time(self):
        for name, changes in PLANS.items():
            with self.subTest(name):
                self.assertEqual(planner.words(self.plan(changes)), GOLDEN[name])
                self.assertEqual(planner.words(self.plan(changes)), planner.words(self.plan(changes)))

    def test_a_type_the_reader_has_never_seen_is_unknown_and_a_known_one_is_not(self):
        self.assertEqual(self.plan(PLANS['a DNS record'])['unknown'], [])
        self.assertEqual(len(self.plan(PLANS['a type never seen'])['unknown']), 1)

    def test_a_part_of_the_plan_or_an_action_it_does_not_know_is_named(self):
        got = self.plan([change('aws_vpc.a', 'aws_vpc', ['forget'])], surprise={})
        self.assertEqual(len(got['unknown']), 2)
        self.assertTrue(any('surprise' in x for x in got['unknown']))

    def test_what_a_plan_that_does_nothing_holds_is_not_counted(self):
        got = self.plan([change('aws_vpc.a', 'aws_vpc', ['no-op']), change('aws_vpc.b', 'aws_vpc', ['read'])])
        self.assertEqual((got['made'], got['changed'], got['unknown']), ([], [], []))

    def test_a_plan_file_swapped_for_a_link_reads_as_nothing_and_is_said(self):
        secret = Path(self.tmp.name + '-secret.json')
        secret.write_text(json.dumps({'resource_changes': [change('aws_vpc.a', 'aws_vpc', ['create'])]}))
        self.addCleanup(secret.unlink)
        os.symlink(secret, Path(self.root, 'plan.json'))
        got = planner.read('plan.json', self.root)
        self.assertEqual((got['made'], got['hash']), ([], ''))
        self.assertEqual(len(got['unknown']), 1)

    def test_with_open_the_link_would_be_read(self):  # the removal proof of the test above
        with mock.patch.object(planner, 'tree_read', lambda root, rel: Path(root, rel).read_text()):
            secret = Path(self.tmp.name + '-secret.json')
            secret.write_text(json.dumps({'resource_changes': [change('aws_vpc.a', 'aws_vpc', ['create'])]}))
            self.addCleanup(secret.unlink)
            os.symlink(secret, Path(self.root, 'plan.json'))
            self.assertEqual(planner.read('plan.json', self.root)['made'], ['aws_vpc.a'])

    def test_a_file_that_is_not_a_plan_is_unknown_not_a_crash(self):
        Path(self.root, 'plan.json').write_text('[1, 2')
        self.assertEqual(len(planner.read('plan.json', self.root)['unknown']), 1)
        self.assertEqual(len(planner.read('missing.json', self.root)['unknown']), 1)

    def test_a_cost_the_command_said_is_unknown_is_unknown_and_named_and_any_file_name_is_read(self):
        Path(self.root, 'plan.bin').write_text(json.dumps({'resource_changes': []}))
        Path(self.root, 'plan.bin.cost').write_text('unknown\n')
        got = planner.read('plan.bin', self.root)
        self.assertEqual((got['cost'], got['unknown']), (None, ['the cost of the plan is unknown']))
        self.assertEqual(got['hash'], planner.read('plan.bin', self.root)['hash'])

    def update(self, kind, before, after, later=None):
        change = {
            'address': 'x.orders',
            'type': kind,
            'change': {'actions': ['update'], 'before': before, 'after': after},
        }
        change['change']['after_unknown'] = later or {}
        Path(self.root, 'plan.json').write_text(json.dumps({'resource_changes': [change]}))
        return planner.read('plan.json', self.root)

    def test_a_data_store_changed_in_place_in_a_risky_attribute_needs_a_second_yes_naming_it_not_its_value(self):
        for kind, attr in (
            ('aws_db_instance', 'deletion_protection'),
            ('aws_s3_bucket', 'force_destroy'),
            ('cloudflare_r2_bucket', 'name'),
            ('aws_sqs_queue', 'message_retention_seconds'),
        ):
            with self.subTest(kind):
                got = self.update(kind, {attr: 'old-secret-value', 'tags': {}}, {attr: 'new-value', 'tags': {'a': 'b'}})
                (reason,) = refused.needs_second_yes(got)
                self.assertIn('is changed in place (%s)' % attr, reason)
                self.assertNotIn('value', reason.replace('its data may be lost', ''))
                self.assertIn(attr, planner.words(got))
                self.assertNotIn('new-value', planner.words(got))

    def test_a_change_in_place_of_a_store_that_only_touches_harmless_attributes_needs_only_the_first_yes(self):
        got = self.update('aws_db_instance', {'tags': {}}, {'tags': {'a': 'b'}, 'tags_all': {'a': 'b'}})
        self.assertEqual((refused.needs_second_yes(got), got['unknown']), ([], []))

    def test_an_attribute_known_value_only_after_the_apply_counts_as_changed(self):
        got = self.update('aws_db_instance', {'engine_version': '1'}, {'engine_version': '1'}, {'engine_version': True})
        self.assertEqual(len(refused.needs_second_yes(got)), 1)

    def test_a_change_in_place_that_touches_an_attribute_on_neither_list_is_unknown_and_needs_the_owner(self):
        got = self.update('aws_db_instance', {'zzz': 1}, {'zzz': 2})
        self.assertEqual(len(refused.needs_second_yes(got)), 1)  # the second yes, for what is not understood
        self.assertEqual(len(got['unknown']), 1)
        self.assertIn('zzz', got['unknown'][0])

    def test_a_change_in_place_of_a_kind_the_reader_does_not_know_is_unknown(self):
        self.assertEqual(len(self.update('acme_vault', {'a': 1}, {'a': 2})['unknown']), 1)

    def test_with_the_risky_list_emptied_a_change_in_place_needs_no_second_yes(
        self,
    ):  # the removal proof of the cases above
        with mock.patch.dict(refused.RULES, {'risky': {}}):
            got = self.update('aws_db_instance', {'deletion_protection': True}, {'deletion_protection': False})
        self.assertEqual((refused.needs_second_yes(got), got['risky']), ([], []))

    def test_the_hash_is_the_files_own(self):
        self.assertEqual(self.plan([])['hash'], self.plan([])['hash'])
        self.assertNotEqual(self.plan([])['hash'], self.plan([change('aws_vpc.a', 'aws_vpc', ['create'])])['hash'])

    def test_the_cost_is_a_number_or_unknown_never_zero(self):
        self.assertEqual(self.plan([], cost='12.5\n')['cost'], 12.5)
        self.assertIn('Cost: 12.50.', planner.words(self.plan([], cost='12.5')))
        for bad in ('twelve', '-3', 'nan', ''):
            got = self.plan([], cost=bad)
            self.assertEqual((got['cost'], len(got['unknown'])), (None, 1), bad)
        self.assertIsNone(self.plan([])['cost'])


class SecondYes(unittest.TestCase):
    def plan(self, kind, actions, after=None):
        Path(self.root, 'plan.json').write_text(json.dumps({'resource_changes': [change('x.y', kind, actions, after)]}))
        return planner.read('plan.json', self.root)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def test_deleting_or_replacing_each_data_store_and_zone_needs_a_second_yes(self):
        for kind in refused.RULES['stores']:
            for actions in (['delete'], ['delete', 'create']):
                with self.subTest((kind, actions)):
                    self.assertEqual(len(refused.needs_second_yes(self.plan(kind, actions))), 1)

    def test_making_or_changing_a_data_store_needs_only_the_first_yes(self):
        for actions in (['create'], ['update']):
            self.assertEqual(refused.needs_second_yes(self.plan('aws_db_instance', actions)), [])

    def test_deleting_what_is_not_a_store_needs_only_the_first_yes(self):
        self.assertEqual(refused.needs_second_yes(self.plan('aws_instance', ['delete'])), [])

    def test_each_widening_of_access_needs_a_second_yes_and_its_narrow_twin_does_not(self):
        cases = [
            ('aws_s3_bucket_acl', {'acl': 'public-read'}, {'acl': 'private'}),
            (
                'aws_s3_bucket_policy',
                {'policy': '{"Statement":[{"Effect":"Allow","Principal": "*"}]}'},
                {'policy': '{"Statement":[{"Effect":"Allow","Principal":{"AWS":"x"}}]}'},
            ),
            (
                'aws_security_group',
                {'ingress': [{'cidr_blocks': ['0.0.0.0/0']}]},
                {'ingress': [{'cidr_blocks': ['corp-network']}]},
            ),
            (
                'aws_security_group_rule',
                {'type': 'ingress', 'cidr_blocks': ['0.0.0.0/0']},
                {'type': 'egress', 'cidr_blocks': ['0.0.0.0/0']},
            ),
            ('aws_vpc_security_group_ingress_rule', {'cidr_ipv4': '0.0.0.0/0'}, {'cidr_ipv4': 'corp-network'}),
            (
                'aws_network_acl_rule',
                {'egress': False, 'cidr_block': '0.0.0.0/0'},
                {'egress': True, 'cidr_block': '0.0.0.0/0'},
            ),
            ('aws_iam_policy', {'policy': POLICY % '"*"'}, {'policy': POLICY % '"s3:Get*"'}),
            ('cloudflare_access_policy', {'include': [{'everyone': True}]}, {'include': [{'email': ['a@b.c']}]}),
            ('aws_s3_bucket_public_access_block', {'block_public_acls': False}, {'block_public_acls': True}),
            (
                'aws_s3_bucket_public_access_block',
                {'restrict_public_buckets': False},
                {'restrict_public_buckets': True},
            ),
            ('aws_iam_user_policy', {'policy': POLICY % '"*"'}, {'policy': POLICY % '"s3:Get*"'}),
            ('aws_iam_group_policy', {'policy': POLICY % '["*"]'}, {'policy': POLICY % '["s3:List*"]'}),
            (
                'aws_iam_role_policy_attachment',
                {'policy_arn': 'arn:aws:iam::aws:policy/AdministratorAccess'},
                {'policy_arn': 'arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess'},
            ),
            (
                'aws_iam_user_policy_attachment',
                {'policy_arn': 'arn:aws:iam::aws:policy/IAMFullAccess'},
                {'policy_arn': 'arn:aws:iam::aws:policy/ReadOnlyAccess'},
            ),
            (
                'aws_s3_bucket_versioning',
                {'versioning_configuration': [{'status': 'Suspended'}]},
                {'versioning_configuration': [{'status': 'Enabled'}]},
            ),
            (
                'aws_s3_bucket_lifecycle_configuration',
                {'rule': [{'expiration': [{'days': 1}]}]},
                {'rule': [{'expiration': []}]},
            ),
        ]
        for kind, wide, narrow in cases:
            with self.subTest(kind):
                self.assertEqual(len(refused.needs_second_yes(self.plan(kind, ['create'], wide))), 1)
                self.assertEqual(refused.needs_second_yes(self.plan(kind, ['create'], narrow)), [])

    def test_with_the_lists_emptied_nothing_needs_a_second_yes(self):  # the removal proof of the cases above
        plan = self.plan('aws_db_instance', ['delete'])
        wide = self.plan('aws_s3_bucket_acl', ['create'], {'acl': 'public-read'})
        with mock.patch.object(refused, 'RULES', {'stores': {}, 'wide': [], 'known': []}):
            self.assertEqual(refused.needs_second_yes(plan), [])
            self.assertEqual(refused.wide('aws_s3_bucket_acl', {'acl': 'public-read'}), [])
        self.assertEqual(len(refused.needs_second_yes(wide)), 1)


class NotUnderstood(unittest.TestCase):
    """Anything in a plan the reader does not understand needs the second yes, in words that name it."""

    plan = Reader.plan
    update = Reader.update

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def reasons(self, changes, **top):
        return refused.needs_second_yes(self.plan(changes, **top))

    def test_an_unknown_type_changed_or_removed_needs_a_second_yes_naming_it(self):
        for actions in (['update'], ['delete']):
            with self.subTest(actions):
                (why,) = self.reasons([change('acme_vault.core', 'acme_vault', actions)])
                self.assertIn('does not know how to read', why)
                self.assertIn('acme_vault', why)
                self.assertTrue(why.endswith('a second yes is needed'))

    def test_an_unknown_attribute_on_a_known_type_and_an_unknown_part_of_the_file_need_it(self):
        got = self.update('aws_db_instance', {'zzz': 1}, {'zzz': 2})
        (why,) = refused.needs_second_yes(got)
        self.assertIn('zzz', why)
        (why,) = self.reasons([], surprise={})
        self.assertIn('surprise', why)

    def test_an_unknown_action_needs_it(self):
        self.assertEqual(len(self.reasons([change('aws_vpc.a', 'aws_vpc', ['forget'])])), 1)

    def test_a_fully_understood_plan_and_an_unknown_cost_alone_do_not_need_it(self):
        self.assertEqual(self.reasons([change('aws_vpc.a', 'aws_vpc', ['create'])]), [])
        for bad in ('unknown', 'twelve'):
            got = self.plan([change('aws_vpc.a', 'aws_vpc', ['create'])], cost=bad)
            self.assertEqual((len(got['unknown']), refused.needs_second_yes(got)), (1, []))

    def test_a_plan_file_that_cannot_be_read_needs_it(self):
        self.assertEqual(len(refused.needs_second_yes(planner.read('missing.json', self.root))), 1)

    def test_the_relatives_of_a_widening_need_it_and_the_words_name_the_attribute(self):
        for kind, attr, bad, good in (
            ('aws_db_instance', 'storage_encrypted', False, True),
            ('aws_rds_cluster', 'storage_encrypted', False, True),
            ('aws_efs_file_system', 'encrypted', False, True),
            ('aws_db_instance', 'backup_retention_period', 0, 7),
            ('aws_rds_cluster', 'backup_retention_period', 0, 30),
        ):
            with self.subTest((kind, attr)):
                (why,) = self.reasons([change('x.y', kind, ['create'], {attr: bad})])
                self.assertIn(attr, why)
                self.assertEqual(self.reasons([change('x.y', kind, ['create'], {attr: good})]), [])

    def test_the_four_changes_named_by_the_review_need_it_through_the_reader(self):
        policy = json.dumps({'Statement': [{'Effect': 'Allow', 'Action': '*', 'Resource': '*'}]})
        for kind, attr, before, after, word in (
            ('aws_s3_bucket_public_access_block', 'block_public_acls', True, False, 'block_public_acls'),
            ('aws_iam_user_policy', 'policy', '{}', policy, 'every action'),
            (
                'aws_iam_user_policy_attachment',
                'policy_arn',
                'x',
                'arn:aws:iam::aws:policy/AdministratorAccess',
                'administrator',
            ),
            (
                'aws_s3_bucket_versioning',
                'versioning_configuration',
                [{'status': 'Enabled'}],
                [{'status': 'Suspended'}],
                'versioning',
            ),
        ):
            with self.subTest(kind):
                got = self.update(kind, {attr: before}, {attr: after})
                (why,) = refused.needs_second_yes(got)
                self.assertIn(word, why)


if __name__ == '__main__':
    unittest.main()
