"""The plan reader against what a review found: an attribute known only after the apply, every spelling of an open
policy or range, a safeguard removed, shapes that crashed the reader, and the second yes asked on nearly every plan.
Each rule is seen failing when it is taken away."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_infra_settings as settings
from infra import plan as planner
from infra import run as infra_run
from infra import words as infra_words

from sfk import common
from sfk import infrarules as refused

POL = '{"Statement":[{"Effect":"%s",%s}]}'


def allow(body, effect='Allow'):
    return POL % (effect, body)


class Attacks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def read(self, changes, cost=None, **top):
        Path(self.tmp.name, 'plan.json').write_text(json.dumps(dict({'resource_changes': changes}, **top)))
        Path(self.tmp.name, 'plan.json.cost').unlink(missing_ok=True) if cost is None else Path(
            self.tmp.name, 'plan.json.cost'
        ).write_text(cost)
        return planner.read('plan.json', self.tmp.name)

    def reasons(self, kind, actions, after=None, later=None, before=None, name='x.y', cost='1.5'):
        change = {'actions': actions, 'after': after, 'after_unknown': later, 'before': before}
        got = self.read([{'address': name, 'type': kind, 'change': change}], cost)
        return refused.needs_second_yes(got)

    # a) known only after the apply
    def test_an_attribute_known_only_after_the_apply_is_a_second_yes_in_its_own_words(self):
        cases = [
            ('aws_iam_policy', 'policy'),
            ('aws_s3_bucket_policy', 'policy'),
            ('aws_security_group', 'ingress'),
            ('aws_security_group_rule', 'cidr_blocks'),
            ('aws_db_instance', 'storage_encrypted'),
            ('aws_efs_file_system', 'encrypted'),
            ('aws_rds_cluster', 'backup_retention_period'),
            ('aws_s3_bucket_public_access_block', 'block_public_acls'),
        ]
        for kind, attr in cases:
            for actions in (['create'], ['update'], ['delete', 'create']):
                with self.subTest((kind, attr, actions)):
                    later = {attr: [{'cidr_blocks': [True]}] if attr == 'ingress' else True}
                    why = self.reasons(kind, actions, {}, later, {} if actions == ['update'] else None)
                    self.assertTrue(
                        any(
                            w.endswith('x.y: %s is not known until the apply; a second yes is needed' % attr)
                            for w in why
                        )
                    )

    def test_what_is_known_and_what_is_removed_is_not_asked_about(self):
        known = {'ingress': [{'cidr_blocks': []}], 'policy': {}}  # a structure with nothing unknown in it
        self.assertEqual(self.reasons('aws_security_group', ['create'], {'ingress': []}, known), [])
        self.assertEqual(self.reasons('aws_iam_policy', ['delete'], None, {'policy': True}), [])

    # b) spellings
    def test_every_spelling_of_an_open_policy_is_seen_and_its_narrow_twin_is_not(self):
        wide = {
            'aws_iam_policy': [
                allow('"Action":["s3:GetObject","*"]'),
                allow('"Action":"*:*"'),
                allow('"Action":["*:*"]'),
                allow('"NotAction":"s3:Get*"'),
                allow('"NotAction":["s3:Get*"]', 'Deny'),
            ],
            'aws_s3_bucket_policy': [
                allow('"Principal":"*"'),
                allow('"NotPrincipal":{"AWS":"arn:aws:iam::1:root"}'),
                allow('"Principal":{"AWS":"*"}'),
                allow('"Principal":{"AWS":["arn:aws:iam::1:root","*"]}'),
            ],
        }
        narrow = {
            'aws_iam_policy': [
                allow('"Action":"*"', 'Deny'),
                allow('"Action":["s3:Get*","s3:List*"]'),
                allow('"Action":"s3:*"'),
            ],
            'aws_s3_bucket_policy': [
                allow('"Principal":"*"', 'Deny'),
                allow('"Principal":{"AWS":["arn:aws:iam::1:root"]}'),
            ],
        }
        for kind, docs in wide.items():
            for doc in docs:
                with self.subTest((kind, doc)):
                    self.assertEqual(len(self.reasons(kind, ['create'], {'policy': doc})), 1)
        for kind, docs in narrow.items():
            for doc in docs:
                with self.subTest((kind, doc)):
                    self.assertEqual(self.reasons(kind, ['create'], {'policy': doc}), [])

    def test_a_policy_that_is_not_json_or_has_no_statements_is_a_plan_that_could_not_be_read(self):
        for doc in ('{not json', '{"Version":"x"}', '[]', 5):
            with self.subTest(doc):
                (why,) = self.reasons('aws_iam_policy', ['create'], {'policy': doc})
                self.assertIn('could not be read', why)

    def test_every_open_range_is_seen_in_any_list_and_in_either_family_of_addresses(self):
        cases = [
            ('aws_security_group', {'ingress': [{'cidr_blocks': ['%d.1.0.0/16' % 10, '0.0.0.0/1', '128.0.0.0/1']}]}),
            ('aws_security_group', {'ingress': [{'ipv6_cidr_blocks': ['::/0'], 'cidr_blocks': []}]}),
            ('aws_security_group_rule', {'type': 'ingress', 'cidr_blocks': ['0.0.0.0/0']}),
            ('aws_security_group_rule', {'type': 'ingress', 'ipv6_cidr_blocks': ['::/0']}),
            ('aws_security_group_rule', {'type': 'ingress', 'ipv6_cidr_blocks': ['8000::/1']}),
            ('aws_vpc_security_group_ingress_rule', {'cidr_ipv4': '0.0.0.0/0'}),
            ('aws_vpc_security_group_ingress_rule', {'cidr_ipv4': '1.0.0.0/8'}),
            ('aws_vpc_security_group_ingress_rule', {'cidr_ipv6': '::/0'}),
            ('aws_network_acl_rule', {'egress': False, 'cidr_block': '0.0.0.0/0'}),
            ('aws_network_acl_rule', {'egress': False, 'ipv6_cidr_block': '::/0'}),
        ]
        narrow = [
            (
                'aws_security_group',
                {'ingress': [{'cidr_blocks': ['.'.join(('10', '0', '0', '0')) + '/0']}]},
            ),  # no range: host bits are set
            (
                'aws_security_group',
                {'ingress': [{'cidr_blocks': ['%d.0.0.0/16' % 10], 'ipv6_cidr_blocks': ['2001:db8::/32']}]},
            ),
            ('aws_vpc_security_group_ingress_rule', {'cidr_ipv4': '%d.0.0.0/9' % 10}),
            ('aws_security_group_rule', {'type': 'egress', 'ipv6_cidr_blocks': ['::/0']}),
            ('aws_network_acl_rule', {'egress': True, 'ipv6_cidr_block': '::/0'}),
        ]
        for kind, after in cases:
            with self.subTest((kind, after)):
                self.assertEqual(len(self.reasons(kind, ['create'], after)), 1)
        for kind, after in narrow:
            with self.subTest((kind, after)):
                self.assertEqual(self.reasons(kind, ['create'], after), [])

    def test_no_backups_and_no_versioning_in_every_spelling(self):
        for kind in ('aws_db_instance', 'aws_rds_cluster'):
            for zero in (0, '0', None, 0.0, '0.0'):
                with self.subTest((kind, zero)):
                    self.assertEqual(len(self.reasons(kind, ['create'], {'backup_retention_period': zero})), 1)
            for kept in (1, '7'):
                with self.subTest((kind, kept)):
                    self.assertEqual(self.reasons(kind, ['create'], {'backup_retention_period': kept}), [])
        self.assertEqual(self.reasons('aws_db_instance', ['create'], {'allocated_storage': 5}), [])
        for status in ('Suspended', 'Disabled'):
            after = {'versioning_configuration': [{'status': status}]}
            self.assertEqual(len(self.reasons('aws_s3_bucket_versioning', ['create'], after)), 1)
        after = {'versioning_configuration': [{'status': 'Enabled'}]}
        self.assertEqual(self.reasons('aws_s3_bucket_versioning', ['create'], after), [])
        for off in (False, 'false', 'False'):
            self.assertEqual(len(self.reasons('aws_db_instance', ['create'], {'storage_encrypted': off})), 1)

    # c) a safeguard removed
    def test_removing_or_replacing_a_safeguard_needs_a_second_yes_naming_it(self):
        for kind in refused.RULES['guard']:
            for actions in (['delete'], ['delete', 'create'], ['create', 'delete']):
                with self.subTest((kind, actions)):
                    (why,) = self.reasons(kind, actions, {} if len(actions) > 1 else None, before={})
                    self.assertIn('x.y removes a safeguard: %s' % kind, why)
            self.assertNotIn('removes a safeguard', ''.join(self.reasons(kind, ['create'], {})))
        self.assertEqual(self.reasons('aws_instance', ['delete']), [])

    def test_with_the_list_of_safeguards_emptied_a_removal_asks_one_yes(self):
        with mock.patch.object(refused, 'RULES', dict(refused.RULES, guard=[])):
            self.assertEqual(self.reasons('aws_s3_bucket_versioning', ['delete']), [])

    # d) shapes
    def test_shapes_that_used_to_crash_read_as_a_plan_that_could_not_be_read(self):
        ok = {'address': 'a.b', 'type': 'aws_vpc', 'change': {'actions': ['create']}}
        for bad in (
            'text',
            ['a'],
            5,
            None,
            dict(ok, change={'actions': ['update'], 'before': [1]}),
            dict(ok, change={'actions': ['create'], 'after_unknown': True}),
            dict(ok, change={'actions': ['create'], 'after': ['x']}),
            dict(ok, change=['create']),
            dict(ok, type=['aws_vpc']),
            dict(ok, address={'a': 1}),
            dict(ok, change={'actions': [['create']]}),
        ):
            with self.subTest(bad):
                got = self.read([ok, bad])
                self.assertIn('could not be read', ' '.join(got['unknown']))
                self.assertEqual(len(refused.needs_second_yes(got)), 1)
        for top in ('text', 5, {'a': 1}):
            with self.subTest(top):
                self.assertTrue(self.read(top)['unknown'] and planner.words(self.read(top)))

    def test_nesting_too_deep_for_the_parser_or_the_reader_is_said_not_raised(self):
        Path(self.tmp.name, 'plan.json').write_text('[' * 200000)
        self.assertIn('could not be read', planner.read('plan.json', self.tmp.name)['unknown'][0])
        deep = (
            '{"k": [' * 900 + '"x"' + ']}' * 900
        )  # written as text: an older Python's own writer gives up at this depth
        change = '{"address": "a", "type": "aws_iam_policy", "change": {"actions": ["create"], "after": %s}}' % deep
        Path(self.tmp.name, 'plan.json').write_text('{"resource_changes": [%s]}' % change)
        self.assertIsInstance(planner.read('plan.json', self.tmp.name)['unknown'], list)

    # e) the second yes on nearly every plan
    def test_what_the_provider_computes_is_not_a_change_the_reader_does_not_know(self):
        names = {'id': 'a', 'arn': 'b', 'status': 'c', 'endpoint': 'd', 'hosted_zone_id': 'e', 'cluster_arn': 'f'}
        before = dict(names)
        later = {k: True for k in names}
        for kind in ('aws_dynamodb_table', 'aws_efs_file_system'):
            self.assertEqual(self.reasons(kind, ['update'], {}, later, before), [])
        with mock.patch.object(refused, 'RULES', dict(refused.RULES, harmless=['tags'], harmless_end=[])):
            self.assertEqual(len(self.reasons('aws_dynamodb_table', ['update'], {}, later, {})), 1)

    def test_a_kind_it_does_not_know_made_asks_one_yes_and_is_listed_on_it(self):
        got = self.read([{'address': 'acme_vault.v', 'type': 'acme_vault', 'change': {'actions': ['create']}}], '1.5')
        self.assertEqual((got['unread'], got['unknown'], refused.needs_second_yes(got)), (['acme_vault'], [], []))
        self.assertIn('Created, of a kind Kilburn does not read: acme_vault.', planner.words(got))
        self.assertEqual(planner.words(got), planner.words(got))

    def test_a_kind_in_a_family_that_can_open_access_or_spend_still_asks_the_second_yes_when_made(self):
        for word in refused.RULES['family']:
            for kind in ('acme_%s_thing' % word, 'acme_thing_%s' % word):
                with self.subTest(kind):
                    (why,) = self.reasons(kind, ['create'])
                    self.assertIn(kind, why)
        self.assertEqual(self.reasons('acme_roller_thing', ['create']), [])  # a word, not a part of one
        with mock.patch.object(refused, 'RULES', dict(refused.RULES, family=[])):
            self.assertEqual(self.reasons('acme_iam_thing', ['create']), [])

    def test_an_unknown_kind_changed_removed_or_replaced_and_an_unknown_action_still_ask(self):
        for actions in (['update'], ['delete'], ['delete', 'create'], ['create', 'delete'], ['forget']):
            with self.subTest(actions):
                self.assertTrue(self.reasons('acme_vault', actions, {}, {}, {}))
        got = self.read([], surprise={})
        self.assertEqual(len(refused.needs_second_yes(got)), 1)

    def test_a_family_word_in_the_refused_list_is_not_unread(self):
        self.assertEqual(len(self.reasons('aws_s3_bucket_acl', ['create'], {'acl': 'public-read'})), 1)
        self.assertEqual(self.reasons('aws_iam_role', ['create']), [])  # known by the list

    # f) the show command is the change's own if it is a script in it
    def test_a_command_that_is_a_program_of_the_repository_is_named_by_the_doctor_and_the_plan(self):
        for cmd in (
            './show.sh',
            'bin/show',
            ['tools/show', '-json'],
            'python3 tools/show.py',
        ):
            with self.subTest(cmd):
                self.assertTrue(refused.inside(cmd))
        for cmd in (
            'tofu show -json plan.bin',
            '/usr/bin/tofu show',
            'sudo -u root /usr/local/bin/tofu show',
            'tofu -chdir=infra show',
            ['tofu', 'show'],
            '',
            None,
            'sh -c true',
        ):
            with self.subTest(cmd):
                self.assertEqual(refused.inside(cmd), '')
        work = Path(self.tmp.name)
        work.joinpath('show.sh').write_text('x')
        self.assertEqual(refused.inside('show.sh', work), 'show.sh')
        for key in ('infra_plan_cmd', 'infra_show_cmd', 'infra_apply_cmd'):
            with self.subTest(key):
                self.assertEqual(settings.refused(), '')
                self.assertIn(infra_words.IN_REPO % (key, './x'), settings.refused(**{key: './x plan.bin'}))
                self.assertIn(infra_words.IN_REPO % (key, 'tools/x'), settings.refused(**{key: 'sh tools/x'}))
        self.assertEqual(
            infra_run.in_repo(self.tmp.name, {'infra_apply_cmd': './apply'}),
            infra_words.IN_REPO % ('infra_apply_cmd', './apply'),
        )
        self.assertTrue(common)

    def test_a_null_encryption_flag_is_no_encryption_for_the_kinds_whose_provider_default_is_off(self):
        for kind, attr in (
            ('aws_db_instance', 'storage_encrypted'),
            ('aws_rds_cluster', 'storage_encrypted'),
            ('aws_efs_file_system', 'encrypted'),
        ):
            with self.subTest(kind):
                self.assertEqual(len(self.reasons(kind, ['create'], {attr: None})), 1)
                self.assertEqual(self.reasons(kind, ['create'], {attr: True}), [])
                self.assertEqual(self.reasons(kind, ['create'], {}), [])

    def test_a_program_of_the_repository_behind_env_is_seen(self):
        for cmd in ('env VAR=1 ./show', ['env', '-i', 'A=b', 'sh', 'tools/show.sh'], 'env env X=1 bin/x'):
            with self.subTest(cmd):
                self.assertTrue(refused.inside(cmd))
        self.assertEqual(refused.inside('env VAR=1 tofu show'), '')

    # round 3
    def test_a_kind_the_reader_does_not_know_that_is_made_asks_twice_when_what_it_holds_opens_something(self):
        opening = [
            ('aws_redshift_cluster', {'publicly_accessible': True}),
            ('aws_mq_broker', {'publicly_accessible': True}),
            ('aws_sns_topic', {'policy': allow('"Principal":"*"')}),
            ('aws_glacier_vault', {'access_policy': allow('"Action":"*"')}),
            ('aws_s3_object', {'acl': 'public-read'}),
            ('aws_neptune_cluster', {'ingress_cidr': ['0.0.0.0/0']}),
            ('aws_msk_cluster', {'client': [{'cidr': '::/0'}]}),
            ('aws_dms_replication_instance', {'rules': {'who': '*'}}),
            ('aws_docdb_cluster', {'bucket_acl': 'AllUsers'}),
            ('aws_elasticache_cluster', {'auth_mode': 'NONE'}),
            ('google_pubsub_topic', {'member': 'allUsers'}),
        ]
        plain = {
            'name': 'x',
            'port': 5432,
            'publicly_accessible': False,
            'policy': allow('"Principal":"arn:x"'),
            'auth': 'IAM',
        }
        for kind, body in opening:
            with self.subTest(kind):
                (why,) = self.reasons(kind, ['create'], body)
                self.assertIn(kind, why)
                self.assertEqual(self.reasons(kind, ['create'], plain), [])
                self.assertIn(
                    kind,
                    planner.words(
                        self.read(
                            [{'address': 'a', 'type': kind, 'change': {'actions': ['create'], 'after': plain}}], '1'
                        )
                    ),
                )

    def test_a_policy_that_is_not_one_or_a_name_that_only_looks_like_one_does_not_open_a_kind(self):
        for body in (
            {'policy': 'not json'},
            {'policy': '{"Statement": 5}'},
            {'my_policy_name': '*'.join('ab')},
            {'public_key': 'x'},
        ):
            self.assertEqual(self.reasons('acme_thing', ['create'], body), [])

    def test_with_no_cost_to_bound_it_the_creation_of_a_kind_the_reader_does_not_know_asks_twice(self):
        (why,) = self.reasons('acme_thing', ['create'], {}, cost=None)
        self.assertIn('there is no cost to bound what it spends', why)
        self.assertEqual(len(self.reasons('acme_thing', ['create'], {}, cost='unknown')), 1)
        self.assertEqual(self.reasons('acme_thing', ['create'], {}, cost='3'), [])
        self.assertEqual(self.reasons('aws_vpc', ['create'], {}, cost=None), [])

    def test_the_words_that_name_spend_or_exposure_are_a_second_yes_for_any_kind_made(self):
        for kind in (
            'aws_s3_bucket_website_configuration',
            'aws_lambda_function_url',
            'aws_lambda_permission',
            'aws_apigatewayv2_api',
            'aws_opensearch_domain',
            'aws_db_snapshot',
            'aws_ami_copy',
            'aws_transfer_server',
            'aws_ec2_client_vpn_endpoint',
            'aws_autoscaling_group',
            'aws_ec2_fleet',
            'aws_launch_template',
            'aws_sagemaker_endpoint',
            'aws_emr_cluster',
            'aws_eks_cluster',
            'aws_batch_compute_environment',
            'aws_acmpca_certificate_authority',
            'aws_cognito_identity_pool',
            'aws_organizations_account',
            'aws_ram_resource_share_x_ecs_cluster',
            'aws_s3_access_point',
            'cloudflare_tunnel',
            'azurerm_storage_account',
            'google_cloud_run_service',
            'google_storage_bucket',
            'aws_ecr_repository',
        ):
            with self.subTest(kind):
                self.assertEqual(len(self.reasons(kind, ['create'], {})), 1)

    def test_a_role_that_anyone_may_assume_needs_a_second_yes(self):
        for who in ('"*"', '{"AWS":"*"}', '{"AWS":["arn:aws:iam::1:root","*"]}'):
            doc = allow('"Principal":%s,"Action":"sts:AssumeRole"' % who)
            self.assertEqual(len(self.reasons('aws_iam_role', ['create'], {'assume_role_policy': doc})), 1)
        doc = allow('"Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"')
        self.assertEqual(self.reasons('aws_iam_role', ['create'], {'assume_role_policy': doc}), [])
        (why,) = self.reasons('aws_iam_role', ['create'], {}, {'assume_role_policy': True})
        self.assertIn('assume_role_policy is not known until the apply', why)

    def test_a_range_is_judged_with_the_ports_of_its_rule(self):
        def rule(cidr, first=443, last=None, proto='tcp'):
            after = {
                'type': 'ingress',
                'cidr_blocks': [cidr],
                'from_port': first,
                'to_port': first if last is None else last,
                'protocol': proto,
            }
            return len(self.reasons('aws_security_group_rule', ['create'], after))

        public16, public24, host = '8.8.0.0/16', '1.2.3.0/24', '1.2.3.4/32'
        ten, ula = '%d.0.0.0/8' % 10, 'fd00::/8'
        self.assertEqual((rule(public16, 22), rule(public16, 443)), (1, 1))  # a /16 asks on any port
        self.assertEqual((rule(public24, 443), rule(public24, 80, 90)), (0, 0))
        self.assertEqual(
            [rule(host, p) for p in (22, 3389, 5432, 6379, 9200, 27017, 2375, 23, 445, 1433, 3306)], [1] * 11
        )
        self.assertEqual(rule(host, 443), 0)
        self.assertEqual(rule(host, 20, 30), 1)  # a range of ports that holds 22
        self.assertEqual((rule(host, 0, 0), rule(host, -1, -1), rule(host, 80, 80, '-1')), (1, 1, 1))  # every port
        self.assertEqual((rule(ten, 22), rule(ten, 443), rule(ten, 0, 0, '-1'), rule(ula, 22)), (0, 0, 0, 0))
        self.assertEqual(
            (rule('0.0.0.0/0', 22), rule('0.0.0.0/20', 22), rule('::/0', 80), rule('::/1', 80)), (1, 1, 1, 1)
        )
        self.assertEqual((rule('0.0.0.0/1', 443), rule('64.0.0.0/2', 443)), (1, 1))
        self.assertEqual(
            (rule(public16, 8, 0, 'icmp'), rule('1.0.0.0/8', 8, 0, 'icmp')), (0, 1)
        )  # a message has no port
        for kind, key, after in (
            (
                'aws_vpc_security_group_ingress_rule',
                'cidr_ipv4',
                {'from_port': 22, 'to_port': 22, 'ip_protocol': 'tcp'},
            ),
            ('aws_network_acl_rule', 'cidr_block', {'from_port': 22, 'to_port': 22, 'protocol': '6', 'egress': False}),
        ):
            with self.subTest(kind):
                self.assertEqual(len(self.reasons(kind, ['create'], dict(after, **{key: host}))), 1)
                self.assertEqual(
                    self.reasons(kind, ['create'], dict(after, **{key: host, 'from_port': 443, 'to_port': 443})), []
                )

        def group(cidr, port):
            return {'ingress': [{'cidr_blocks': [cidr], 'from_port': port, 'to_port': port, 'protocol': 'tcp'}]}

        self.assertEqual(len(self.reasons('aws_security_group', ['create'], group(host, 22))), 1)
        self.assertEqual(self.reasons('aws_security_group', ['create'], group(host, 443)), [])
        mixed = {'ingress': [group(host, 443)['ingress'][0], group(ten, 22)['ingress'][0]]}
        self.assertEqual(self.reasons('aws_security_group', ['create'], mixed), [])  # each object has its own ports

    def test_a_program_of_the_repository_is_seen_in_every_way_a_command_can_be_spelled(self):
        for cmd in (
            'bash -x bin/plan.sh',
            'python3 -u tools/plan.py',
            'python3 -m plan',
            'python3 -m pkg.plan',
            'bash -c "./plan.sh"',
            'sh -lc "cd x && ./plan.sh"',
            'VAR=1 ./plan.sh',
            'sudo ./plan.sh',
            'sudo -u root bin/plan',
            'nohup ./plan.sh',
            'time ./plan.sh',
            'cd infra && ./plan.sh',
            'echo hi; ./plan.sh',
            'tofu show | ./filter.sh',
            'tofu plan || bin/fallback',
            'make plan',
            'npm run plan',
            'just plan',
            'task plan',
            'yarn plan',
            'pnpm run plan',
            'gradle plan',
            'mvn plan',
            '/usr/bin/make plan',
            ['bash', '-c', './plan.sh'],
            ['env', 'VAR=1', './x'],
            'env -i A=1 B=2 ./x',
        ):
            with self.subTest(cmd):
                self.assertTrue(refused.inside(cmd))
        for cmd in (
            '/usr/bin/tofu show',
            '/opt/x/bin/tofu plan',
            'tofu -chdir=infra plan',
            'sudo tofu plan',
            'bash -c "tofu plan"',
            'cd infra && tofu plan',
            'VAR=1 tofu plan',
            'python3 -m json.tool',
            'time tofu plan | tee log',
        ):
            with self.subTest(cmd):
                self.assertEqual(refused.inside(cmd) in ('./json/tool', ''), True)
        self.assertEqual(refused.inside('cd infra && tofu plan'), '')
        work = Path(self.tmp.name)
        work.joinpath('plan.sh').write_text('x')
        self.assertEqual(refused.inside('bash -x plan.sh', work), 'plan.sh')
        self.assertEqual(refused.inside('bash -c "plan.sh --go"', work), 'plan.sh')
        self.assertEqual(refused.inside('sh -ec "tofu plan"', work), '')
        self.assertEqual(refused.inside('/usr/bin/tofu show', work), '')
        self.assertEqual(refused.inside(str(work / 'plan.sh'), work), str(work / 'plan.sh'))
        self.assertEqual(refused.inside('/etc/hosts', work), '')

    # round 4
    def test_a_policy_given_as_a_mapping_or_under_any_name_that_holds_policy_is_read(self):
        doc = {'Statement': [{'Effect': 'Allow', 'NotAction': 's3:Get*'}]}
        for key in ('policy', 'iam_policy_json', 'policy_document', 'access_policies', 'my_policy_x'):
            for body in (doc, json.dumps(doc), [json.dumps(doc)], {'inner': {key: doc}}):
                with self.subTest((key, str(body)[:30])):
                    after = body if isinstance(body, dict) and key in body.get('inner', {}) else {key: body}
                    self.assertEqual(len(self.reasons('acme_thing', ['create'], after)), 1)
        for narrow in ({'Statement': [{'Effect': 'Allow', 'Action': 's3:Get*'}]}, {'Statement': 5}, 'text'):
            self.assertEqual(self.reasons('acme_thing', ['create'], {'policy_name': narrow, 'policy': narrow}), [])
        mapping = {'Statement': {'Effect': 'Allow', 'Principal': {'AWS': ['*']}}}
        self.assertEqual(len(self.reasons('acme_thing', ['create'], {'access_policies': mapping})), 1)

    def test_a_flag_given_as_text_and_the_other_names_of_exposure_are_read(self):
        for key in (
            'publicly_accessible',
            'public_network_access',
            'external_access',
            'anonymous',
            'allow_unauthenticated',
        ):
            for value in (True, 'true', 'TRUE', '1', 1, 'ENABLED', 'Enabled'):
                with self.subTest((key, value)):
                    self.assertEqual(len(self.reasons('acme_thing', ['create'], {key: value})), 1)
            for value in (False, 'false', 'DISABLED', '0', 0, None, 'IAM'):
                with self.subTest((key, value)):
                    self.assertEqual(self.reasons('acme_thing', ['create'], {key: value}), [])
        for who in ('Internet', 'any', 'ANY', 'AllUsers'):
            self.assertEqual(len(self.reasons('acme_thing', ['create'], {'rules': [{'source': who}]})), 1)
        self.assertEqual(self.reasons('acme_thing', ['create'], {'source': 'anyone-at-all'}), [])

    def test_a_range_under_a_kind_the_reader_does_not_know_is_judged_with_the_port_beside_it(self):
        def made(cidr, port=None):
            rule = {'cidr': [cidr]} if port is None else {'cidr': [cidr], 'port': port}
            return len(self.reasons('acme_thing', ['create'], {'nested': {'rules': [rule]}}))

        self.assertEqual((made('1.2.3.4/32', 22), made('1.2.3.4/32', 3389), made('1.2.3.4/32', 443)), (1, 1, 0))
        self.assertEqual((made('8.8.0.0/16', 443), made('1.2.3.0/24', 443), made('%d.0.0.0/8' % 10, 22)), (1, 0, 0))
        self.assertEqual((made('1.2.3.4/32'), made('1.2.3.0/24'), made('0.0.0.0/0'), made('1.0.0.0/8')), (0, 0, 1, 1))
        self.assertEqual(
            self.reasons('acme_thing', ['create'], {'from_port': 0, 'to_port': 0, 'cidr': '1.2.3.4/32'}) != [], True
        )

    def test_the_words_of_the_endpoint_service_and_the_resource_share_ask_twice_when_made(self):
        for kind in ('aws_vpc_endpoint_service', 'aws_ram_resource_share', 'aws_ram_principal_association'):
            self.assertEqual(len(self.reasons(kind, ['create'], {})), 1)

    def test_the_second_yes_for_no_cost_says_how_to_stop_it(self):
        (why,) = self.reasons('acme_thing', ['create'], {}, cost=None)
        tail = (
            'there is no cost to bound what it spends: set the cost command (`infra_cost_cmd`) or give the second yes'
        )
        self.assertTrue(why.endswith(tail + '; a second yes is needed'))
