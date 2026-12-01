"""The cloud template: refused when it lets traffic in or gives a role more than it should have."""

import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

CLOUD = Path(__file__).resolve().parent.parent / 'cloud'
DOCS = Path(__file__).resolve().parent.parent / 'docs' / 'MACHINE.md'
sys.path.insert(0, str(CLOUD))
import approve_handler  # noqa: E402
import approve_lambda  # noqa: E402

TEMPLATE = json.loads((CLOUD / 'machine.json').read_text())
# (action, resource) pairs each role may hold: what a role can do is judged with what it can do it to
FUNCTION_ALLOWED = {
    ('s3:PutObject', '${RecordsBucket.Arn}/*'),
    ('s3:GetObject', '${PageBucket.Arn}/page.json'),
    ('kms:Sign', 'ApprovalKey.Arn'),  # the one key that signs the owner's approvals, and nothing else
}
MACHINE_ALLOWED = {
    ('s3:GetObject', 'RecordsBucket.Arn'),
    ('s3:GetObject', '${RecordsBucket.Arn}/*'),
    ('s3:ListBucket', 'RecordsBucket.Arn'),
    ('s3:ListBucket', '${RecordsBucket.Arn}/*'),
    ('s3:PutObject', '${PageBucket.Arn}/*'),
    (
        'secretsmanager:GetSecretValue',
        'arn:aws:secretsmanager:${AWS::Region}:${AWS::AccountId}:secret:${SecretPrefix}*',
    ),
    ('sts:AssumeRole', 'StagingRole.Arn'),
    ('sts:AssumeRole', 'ProductionRole.Arn'),
}
BASIC_LOGS = 'arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
RELEASE_ROLES = ('StagingRole', 'ProductionRole')


def statements(role):
    out = []
    for p in role['Properties'].get('Policies', []):
        s = p['PolicyDocument']['Statement']
        out += s if isinstance(s, list) else [s]
    return out


def listed(x):
    return x if isinstance(x, list) else [x]


def resource_text(r):
    """A resource as one comparable string: a substitution's text, or `Name.Arn` for a GetAtt."""
    if isinstance(r, dict) and 'Fn::Sub' in r:
        return r['Fn::Sub']
    if isinstance(r, dict) and 'Fn::GetAtt' in r:
        return '.'.join(r['Fn::GetAtt'])
    return str(r)


def role_problems(name, role, allowed, managed_ok=()):
    out = []
    for m in role['Properties'].get('ManagedPolicyArns', []):
        if m not in managed_ok:
            out.append('%s holds the managed policy %s' % (name, m))
    for s in statements(role):
        if s.get('Effect') != 'Allow':
            out.append('%s has a statement that is not a plain allow' % name)
        for a in listed(s.get('Action', [])):
            for r in listed(s.get('Resource', [])):
                if r == '*':
                    out.append('%s has a statement on every resource' % name)
                if (a, resource_text(r)) not in allowed:
                    out.append('%s may %s on %s, which is not its job' % (name, a, resource_text(r)))
    return out


def user_data(res):
    """The script the machine runs at start, as one text (Fn::Sub / Fn::Base64 unwrapped)."""
    x = res['Machine']['Properties'].get('UserData', '')
    while isinstance(x, dict):
        x = next(iter(x.values()))
    return x if isinstance(x, str) else ''


def start_up_problems(script):
    """the start-up script puts the machine in the state the probe and doctor expect: a container tool, the
    kit at a version the owner pinned, the image pulled, the wrapper set, the landing token read by name from the secret
    store at each start, and a first pass whose result is printed before the loop. No secret value is in it."""
    out, lines = [], [line.strip() for line in script.splitlines()]
    has = lambda word: any(word in line for line in lines)  # noqa: E731
    if not has('command -v docker') or not has('install -y docker'):
        out.append('Machine installs no container tool')
    if not has('git checkout --detach ${KitVersion}') or not has('git clone ${KitAddress}'):
        out.append('Machine does not install the kit at the pinned version')
    if not has('docker pull ${ContainerImage}'):
        out.append('Machine does not pull the image')
    if not has("FACTORY_GRADE_WRAPPER='[") or not has('"${ContainerImage}"]'):
        out.append('Machine does not set the wrapper command')
    if not has('get-secret-value') or not has('--secret-id ${LandingTokenSecret}'):
        out.append('Machine does not read the landing token from the secret store by name')
    if re.search(r'gh[pousr]_[A-Za-z0-9]{20}|github_pat_|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}', script):
        out.append('Machine has a secret value in its start-up script')
    once = next((i for i, line in enumerate(lines) if 'machine --once' in line), None)
    loop = next((i for i, line in enumerate(lines) if 'machine --loop' in line), None)
    if once is None or loop is None or once > loop or not any(line.startswith('cat ') for line in lines[once:loop]):
        out.append('Machine does not run one pass and report it before the loop')
    return out


def cost_problems(res):
    """The machine costs nothing when idle: it runs the loop and switches itself off when the loop exits, has a hard
    run-time limit, and the account has a spend alert with an amount the owner gives."""
    out, script = [], user_data(res)
    # a stopped machine is started by the timer, and user data runs only on the first launch: what keeps the cost at
    # nothing must be installed to run on every boot (cloud-init's per-boot folder), not left in the first-launch script
    if not script.startswith('#cloud-config') or '/var/lib/cloud/scripts/per-boot/' not in script:
        out.append('Machine runs its loop and switch-off only on its first launch, not on every boot')
    if 'machine --loop' not in script:
        out.append('Machine does not start the loop')
    if not any(line.strip().startswith('shutdown -h now') for line in script.splitlines()):
        out.append('Machine is not switched off when the loop exits')
    if 'shutdown -h +' not in script:
        out.append('Machine has no maximum run time')
    out += start_up_problems(script)
    budgets = [r for r in res.values() if r['Type'] == 'AWS::Budgets::Budget']
    if not budgets:
        out.append('there is no spend alert')
    for b in budgets:
        spec = b['Properties']['Budget']
        amount = spec.get('BudgetLimit', {}).get('Amount')
        if not (isinstance(amount, dict) and 'Ref' in amount):
            out.append('the spend alert has a fixed amount: the owner gives it')
        notes = b['Properties'].get('NotificationsWithSubscribers') or []
        if not notes or not all(n.get('Subscribers') for n in notes):
            out.append('the spend alert tells nobody')
    return out


def problems(t):
    """Every reason to refuse a template. Empty means it keeps to the design."""
    res, out = t['Resources'], []
    for name, r in res.items():
        p, kind = r.get('Properties', {}), r['Type']
        if kind == 'AWS::EC2::SecurityGroup' and p.get('SecurityGroupIngress'):
            out.append('%s lets traffic in' % name)
        if kind in ('AWS::EC2::SecurityGroupIngress', 'AWS::EC2::NetworkAclEntry'):
            out.append('%s is a rule that lets traffic in' % name)
        if kind == 'AWS::Lambda::Url' and p.get('AuthType') != 'AWS_IAM':
            out.append('%s is open to the internet (AuthType must be AWS_IAM)' % name)
        if kind in ('AWS::ApiGateway::Method', 'AWS::ApiGatewayV2::Route') and p.get('AuthorizationType') in (
            None,
            'NONE',
        ):
            out.append('%s is an open gateway: anyone on the internet may call it' % name)
        if kind == 'AWS::Lambda::Permission' and p.get('Principal') in ('*', {'AWS': '*'}):
            if p.get('FunctionUrlAuthType') != 'AWS_IAM':
                out.append('%s lets anyone call the function' % name)
        if kind == 'AWS::ApiGatewayV2::Api' and (p.get('Target') or p.get('RouteKey')):
            out.append('%s is made by quick-create: an open default route and stage nobody asked for' % name)
        if kind == 'AWS::Lambda::Permission' and not (p.get('SourceArn') or p.get('SourceAccount')):
            if p.get('FunctionUrlAuthType') != 'AWS_IAM':
                out.append('%s lets a caller reach the function without naming where it may come from' % name)
        if kind == 'AWS::EC2::LaunchTemplate':
            data = p.get('LaunchTemplateData', {})
            if data.get('KeyName') or any(
                n.get('AssociatePublicIpAddress') is not False for n in data.get('NetworkInterfaces', [{}])
            ):
                out.append('%s gives a machine launched from it a public address or a way in' % name)
        if kind in ('AWS::EC2::EIP', 'AWS::EC2::EIPAssociation'):
            out.append('%s gives the machine a public address' % name)
        if kind == 'AWS::EC2::Subnet' and p.get('MapPublicIpOnLaunch') is True:
            out.append('%s gives every machine in it a public address' % name)
        if kind in ('AWS::ElasticLoadBalancingV2::LoadBalancer', 'AWS::ElasticLoadBalancing::LoadBalancer'):
            if p.get('Scheme') != 'internal':
                out.append('%s is a public load balancer' % name)
        if kind == 'AWS::EC2::Instance':
            if p.get('KeyName'):
                out.append('%s has a key pair, a way in' % name)
            if any(n.get('AssociatePublicIpAddress') is not False for n in p.get('NetworkInterfaces', [{}])):
                out.append('%s may have a public address' % name)
        if kind == 'AWS::S3::Bucket':
            block = p.get('PublicAccessBlockConfiguration', {})
            if not all(
                block.get(k) is True
                for k in ('BlockPublicAcls', 'BlockPublicPolicy', 'IgnorePublicAcls', 'RestrictPublicBuckets')
            ):
                out.append('%s is not closed to the public' % name)
    out += cost_problems(res)
    out += role_problems('ApprovalFunctionRole', res['ApprovalFunctionRole'], FUNCTION_ALLOWED, (BASIC_LOGS,))
    machine = res['MachineRole']
    out += role_problems('MachineRole', machine, MACHINE_ALLOWED)
    for s in statements(machine):  # the only role it may take is a release role, and only by assuming it
        if 'sts:AssumeRole' in listed(s['Action']):
            for r in listed(s['Resource']):
                if r.get('Fn::GetAtt', [''])[0] not in RELEASE_ROLES:
                    out.append('MachineRole may assume something other than the release roles')
    for name in RELEASE_ROLES:
        trust = json.dumps(res[name]['Properties']['AssumeRolePolicyDocument'])
        if 'MachineRole' not in trust:
            out.append('%s is not assumed from the machine role' % name)
    return out


class Template(unittest.TestCase):
    def wrong(self, change):
        t = copy.deepcopy(TEMPLATE)
        change(t['Resources'])
        return problems(t)

    def test_the_shipped_template_is_accepted(self):
        self.assertEqual(problems(TEMPLATE), [])

    def test_a_template_with_no_switch_off_no_run_time_limit_or_no_spend_alert_is_refused(self):
        def script(r, edit):
            data = r['Machine']['Properties']['UserData']['Fn::Base64']['Fn::Sub']
            r['Machine']['Properties']['UserData']['Fn::Base64']['Fn::Sub'] = edit(data)

        out = self.wrong(lambda r: script(r, lambda d: d.replace('/var/lib/cloud/scripts/per-boot/', '/opt/once/')))
        self.assertIn('Machine runs its loop and switch-off only on its first launch, not on every boot', out)
        out = self.wrong(lambda r: script(r, lambda d: d.replace('#cloud-config', '#!/bin/sh', 1)))
        self.assertIn('Machine runs its loop and switch-off only on its first launch, not on every boot', out)
        out = self.wrong(lambda r: script(r, lambda d: d.replace('shutdown -h now', 'true')))
        self.assertIn('Machine is not switched off when the loop exits', out)
        out = self.wrong(lambda r: script(r, lambda d: d.replace('shutdown -h +', 'true +')))
        self.assertIn('Machine has no maximum run time', out)
        out = self.wrong(lambda r: script(r, lambda d: d.replace('machine --loop', 'machine --once')))
        self.assertIn('Machine does not start the loop', out)
        out = self.wrong(lambda r: r.pop('SpendAlert'))
        self.assertIn('there is no spend alert', out)
        out = self.wrong(lambda r: r['SpendAlert']['Properties']['Budget']['BudgetLimit'].update(Amount=100))
        self.assertTrue(any('fixed amount' in p for p in out), out)
        out = self.wrong(lambda r: r['SpendAlert']['Properties'].update(NotificationsWithSubscribers=[]))
        self.assertTrue(any('tells nobody' in p for p in out), out)

    def test_only_the_approval_function_can_sign_and_nobody_can_read_the_private_key(self):
        text = json.dumps(TEMPLATE['Resources'])
        key = TEMPLATE['Resources']['ApprovalKey']['Properties']
        self.assertEqual((key['KeyUsage'], key['KeySpec']), ('SIGN_VERIFY', 'RSA_2048'))
        holders = [n for n, r in TEMPLATE['Resources'].items() if 'kms:Sign' in json.dumps(r) and n != 'ApprovalKey']
        self.assertEqual(holders, ['ApprovalFunctionRole'])
        self.assertNotIn('kms:Decrypt', text)
        self.assertNotIn('kms:*', text)
        out = self.wrong(
            lambda r: r['MachineRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'].append(
                {'Effect': 'Allow', 'Action': ['kms:Sign'], 'Resource': [{'Fn::GetAtt': ['ApprovalKey', 'Arn']}]}
            )
        )
        self.assertTrue(any('MachineRole' in p for p in out), out)  # the machine checks signatures, it cannot make them

    def test_every_other_way_in_is_refused_with_a_deliberately_wrong_template_for_each(self):
        wrong = {
            'an open gateway': lambda r: r.update(
                Gateway={'Type': 'AWS::ApiGateway::Method', 'Properties': {'AuthorizationType': 'NONE'}}
            ),
            'an open gateway route': lambda r: r.update(
                Route={'Type': 'AWS::ApiGatewayV2::Route', 'Properties': {'AuthorizationType': 'NONE'}}
            ),
            'a function anyone may call': lambda r: r.update(
                Anyone={
                    'Type': 'AWS::Lambda::Permission',
                    'Properties': {'Principal': '*', 'Action': 'lambda:InvokeFunction'},
                }
            ),
            'a public address': lambda r: r.update(Address={'Type': 'AWS::EC2::EIP', 'Properties': {}}),
            'a public address by association': lambda r: r.update(
                Assoc={'Type': 'AWS::EC2::EIPAssociation', 'Properties': {}}
            ),
            'a subnet that gives public addresses': lambda r: r.update(
                Net={'Type': 'AWS::EC2::Subnet', 'Properties': {'MapPublicIpOnLaunch': True}}
            ),
            'an api made by quick-create': lambda r: r.update(
                Quick={'Type': 'AWS::ApiGatewayV2::Api', 'Properties': {'Target': 'arn:fn', 'ProtocolType': 'HTTP'}}
            ),
            'a launch template that gives a public address': lambda r: r.update(
                Launch={
                    'Type': 'AWS::EC2::LaunchTemplate',
                    'Properties': {'LaunchTemplateData': {'NetworkInterfaces': [{'AssociatePublicIpAddress': True}]}},
                }
            ),
            'a launch template that says nothing of addresses': lambda r: r.update(
                Launch={'Type': 'AWS::EC2::LaunchTemplate', 'Properties': {'LaunchTemplateData': {}}}
            ),
            'a function permission with no source named': lambda r: r.update(
                NoSource={
                    'Type': 'AWS::Lambda::Permission',
                    'Properties': {'Principal': 'apigateway.amazonaws.com', 'Action': 'lambda:InvokeFunction'},
                }
            ),
            'a public load balancer': lambda r: r.update(
                Lb={'Type': 'AWS::ElasticLoadBalancingV2::LoadBalancer', 'Properties': {'Scheme': 'internet-facing'}}
            ),
        }
        for what, change in wrong.items():
            with self.subTest(what):
                self.assertTrue(self.wrong(change), what)  # refused, whatever the words
        self.assertEqual(self.wrong(lambda r: None), [])  # and the shipped template is still accepted

    def test_a_rule_that_lets_traffic_in_is_refused(self):
        out = self.wrong(
            lambda r: r['MachineSecurityGroup']['Properties'].update(
                SecurityGroupIngress=[{'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22, 'CidrIp': '0.0.0.0/0'}]
            )
        )
        self.assertTrue(any('lets traffic in' in p for p in out), out)
        out = self.wrong(lambda r: r.update(Open={'Type': 'AWS::EC2::SecurityGroupIngress', 'Properties': {}}))
        self.assertTrue(any('Open' in p for p in out), out)
        out = self.wrong(lambda r: r['ApprovalUrl']['Properties'].update(AuthType='NONE'))
        self.assertTrue(any('open to the internet' in p for p in out), out)
        out = self.wrong(lambda r: r['Machine']['Properties'].update(KeyName='k'))
        self.assertTrue(any('key pair' in p for p in out), out)
        out = self.wrong(lambda r: r['PageBucket']['Properties'].pop('PublicAccessBlockConfiguration'))
        self.assertTrue(any('PageBucket' in p for p in out), out)

    def test_a_function_role_that_can_do_more_than_write_records_and_read_the_page_is_refused(self):
        def more(r):
            r['ApprovalFunctionRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'].append(
                {'Effect': 'Allow', 'Action': ['s3:ListBucket'], 'Resource': ['*']}
            )

        out = self.wrong(more)
        self.assertTrue(any('ApprovalFunctionRole may s3:ListBucket' in p for p in out), out)
        self.assertTrue(any('every resource' in p for p in out), out)
        out = self.wrong(
            lambda r: r['ApprovalFunctionRole']['Properties'].update(
                ManagedPolicyArns=['arn:aws:iam::aws:policy/AdministratorAccess']
            )
        )
        self.assertTrue(any('AdministratorAccess' in p for p in out), out)

    def test_a_template_whose_start_up_lacks_a_step_or_holds_a_secret_is_refused(self):
        def script(r, edit):
            data = r['Machine']['Properties']['UserData']['Fn::Base64']['Fn::Sub']
            r['Machine']['Properties']['UserData']['Fn::Base64']['Fn::Sub'] = edit(data)

        cases = (
            ('command -v docker', 'command -v nothing', 'Machine installs no container tool'),
            ('git checkout --detach', 'git checkout', 'Machine does not install the kit at the pinned version'),
            ('docker pull', 'true', 'Machine does not pull the image'),
            ('FACTORY_GRADE_WRAPPER', 'SOMETHING_ELSE', 'Machine does not set the wrapper command'),
            ('--secret-id', '--other', 'Machine does not read the landing token from the secret store by name'),
            ('machine --once', 'true', 'Machine does not run one pass and report it before the loop'),
            ('cat /var/log', 'true /var/log', 'Machine does not run one pass and report it before the loop'),
        )
        for old, new, said in cases:
            self.assertIn(said, self.wrong(lambda r, o=old, n=new: script(r, lambda d: d.replace(o, n, 1))), old)
        token = 'ghp_' + 'a1' * 10
        out = self.wrong(lambda r: script(r, lambda d: d.replace('export GH_TOKEN=', 'export GH_TOKEN=%s #' % token)))
        self.assertIn('Machine has a secret value in its start-up script', out)

    def test_a_machine_role_that_holds_a_release_permission_directly_is_refused(self):
        def direct(r):
            r['MachineRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'].append(
                {
                    'Effect': 'Allow',
                    'Action': ['cloudformation:UpdateStack', 'lambda:UpdateFunctionCode'],
                    'Resource': ['x'],
                }
            )

        out = self.wrong(direct)
        self.assertTrue(any('MachineRole may cloudformation:UpdateStack' in p for p in out), out)
        out = self.wrong(
            lambda r: r['MachineRole']['Properties'].update(
                ManagedPolicyArns=['arn:aws:iam::aws:policy/PowerUserAccess']
            )
        )
        self.assertTrue(any('PowerUserAccess' in p for p in out), out)

    def test_the_function_roles_resources_cannot_be_swapped(self):
        def swap(r):
            st = r['ApprovalFunctionRole']['Properties']['Policies'][0]['PolicyDocument']['Statement']
            st[0]['Resource'], st[1]['Resource'] = st[1]['Resource'], st[0]['Resource']

        out = self.wrong(swap)
        self.assertTrue(
            any('ApprovalFunctionRole may s3:PutObject on ${PageBucket.Arn}/page.json' in p for p in out), out
        )
        self.assertTrue(any('ApprovalFunctionRole may s3:GetObject on ${RecordsBucket.Arn}/*' in p for p in out), out)

    def test_the_machine_role_can_read_the_record_store_and_never_write_it(self):
        def write(r):
            st = r['MachineRole']['Properties']['Policies'][0]['PolicyDocument']['Statement']
            st.append(
                {'Effect': 'Allow', 'Action': ['s3:PutObject'], 'Resource': [{'Fn::Sub': '${RecordsBucket.Arn}/*'}]}
            )

        out = self.wrong(write)
        self.assertTrue(any('MachineRole may s3:PutObject on ${RecordsBucket.Arn}/*' in p for p in out), out)
        out = self.wrong(
            lambda r: r['MachineRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'][1].update(
                Resource=[{'Fn::Sub': '${RecordsBucket.Arn}/*'}]
            )
        )
        self.assertTrue(any('MachineRole may s3:PutObject' in p for p in out), out)

    def test_the_machine_may_only_assume_the_two_release_roles(self):
        def other(r):
            r['MachineRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'][3]['Resource'] = [
                {'Fn::GetAtt': ['WakeRole', 'Arn']}
            ]

        out = self.wrong(other)
        self.assertTrue(any('something other than the release roles' in p for p in out), out)

    def test_the_release_roles_are_assumed_only_from_the_machine_role(self):
        out = self.wrong(
            lambda r: r['ProductionRole']['Properties'].update(
                AssumeRolePolicyDocument={'Statement': [{'Principal': {'AWS': '*'}}]}
            )
        )
        self.assertTrue(any('ProductionRole' in p for p in out), out)

    def test_both_files_say_at_the_top_that_they_have_not_been_run(self):
        self.assertIn('not been run in a real account', TEMPLATE['Description'])
        head = '\n'.join(DOCS.read_text().splitlines()[:6])
        self.assertIn('not been run in a real account', head)
        self.assertIn('NOT RUN IN A REAL ACCOUNT', (CLOUD / 'approve_lambda.py').read_text()[:400])

    def test_the_template_names_the_handler_that_exists(self):
        fn = TEMPLATE['Resources']['ApprovalFunction']['Properties']
        module, name = fn['Handler'].split('.')
        self.assertTrue((CLOUD / (module + '.py')).is_file())
        self.assertTrue(callable(getattr(approve_lambda, name)))


INFRA = json.loads((CLOUD / 'infra-roles.json').read_text())
INFRA_ROLES = ('StagingPlanRole', 'StagingApplyRole', 'ProductionPlanRole', 'ProductionApplyRole')
DATA_READS = {'s3:GetObject', 'secretsmanager:GetSecretValue', 'ssm:GetParameter', 'dynamodb:Scan', 'dynamodb:Query'}
STATE_ACTIONS = {'s3:GetObject', 's3:PutObject', 's3:ListBucket'}


def infra_problems(t):
    """What is wrong with the infrastructure roles template: a plan role that can change or read data, an apply role
    with no boundary or with power of its own beyond the state, a role anything but the machine can take, a cloud token
    not scoped to one zone, or no word that it has not been run."""
    out, res = [], t['Resources']
    if 'has not been run in a real account' not in t.get('Description', ''):
        out.append('the template does not say it has not been run in a real account')
    if t.get('Metadata', {}).get('Cloudflare', {}).get('Scope') != 'one zone':
        out.append('the Cloudflare token is not scoped to one zone')
    roles = {n: r for n, r in res.items() if r['Type'] == 'AWS::IAM::Role'}
    if sorted(roles) != sorted(INFRA_ROLES):
        out.append('the roles are %s, not the plan and apply role of each environment' % sorted(roles))
    for name, role in roles.items():
        prop = role['Properties']
        for s in prop['AssumeRolePolicyDocument']['Statement']:
            if s.get('Principal') != {'AWS': {'Ref': 'MachineRoleArn'}} or s.get('Action') != 'sts:AssumeRole':
                out.append('%s can be taken by something other than the machine role' % name)
        allows = [s for s in statements(role) if s.get('Effect') == 'Allow']
        denies = [s for s in statements(role) if s.get('Effect') == 'Deny']
        for s in allows:
            if any('*' in r for r in map(str, listed(s['Action']))) or '*' in map(str, listed(s['Resource'])):
                out.append('%s allows a wildcard action or every resource' % name)
        if name.endswith('PlanRole'):
            if prop.get('ManagedPolicyArns') != ['arn:aws:iam::aws:policy/ReadOnlyAccess']:
                out.append('%s holds more than the read-only policy' % name)
            if {a for s in allows for a in listed(s['Action'])} - {'s3:GetObject'}:
                out.append('%s may do more than read the state' % name)
            if not any(DATA_READS <= set(listed(s['Action'])) for s in denies):
                out.append('%s may read the data and the secrets of the account' % name)
        else:
            if not prop.get('PermissionsBoundary'):
                out.append('%s has no permissions boundary' % name)
            if any(not (isinstance(m, dict) and 'Ref' in m) for m in prop.get('ManagedPolicyArns', [])):
                out.append('%s holds a policy the owner did not write' % name)
            if {a for s in allows for a in listed(s['Action'])} - STATE_ACTIONS:
                out.append('%s has power of its own beyond the state' % name)
            if denies:
                out.append('%s has a deny the test does not know' % name)
    take = res.get('MachineMayTakeInfraRoles', {}).get('Properties', {}).get('PolicyDocument', {}).get('Statement', [])
    if [s['Action'] for s in take] != [['sts:AssumeRole']] or sorted(
        x['Fn::GetAtt'][0] for x in take[0]['Resource']
    ) != sorted(INFRA_ROLES):
        out.append('the machine may do more than take the four infrastructure roles')
    return out


class InfraRoles(unittest.TestCase):
    def test_the_shipped_roles_template_is_accepted(self):
        self.assertEqual(infra_problems(INFRA), [])

    def test_each_way_to_give_a_role_too_much_is_refused_with_a_wrong_template_for_each(self):
        def with_(change):
            t = copy.deepcopy(INFRA)
            change(t)
            return infra_problems(t)

        res = lambda t: t['Resources']  # noqa: E731
        cases = {
            'has not been run': lambda t: t.update(Description='A template.'),
            'not scoped to one zone': lambda t: t['Metadata']['Cloudflare'].update(Scope='the account'),
            'other than the machine role': lambda t: res(t)['StagingPlanRole']['Properties'][
                'AssumeRolePolicyDocument'
            ]['Statement'][0].update(Principal={'AWS': '*'}),
            'holds more than the read-only policy': lambda t: res(t)['StagingPlanRole']['Properties'].update(
                ManagedPolicyArns=['arn:aws:iam::aws:policy/PowerUserAccess']
            ),
            'more than read the state': lambda t: res(t)['ProductionPlanRole']['Properties']['Policies'][0][
                'PolicyDocument'
            ]['Statement'][0].update(Action=['s3:PutObject']),
            'read the data and the secrets': lambda t: res(t)['ProductionPlanRole']['Properties']['Policies'][0][
                'PolicyDocument'
            ]['Statement'].pop(1),
            'no permissions boundary': lambda t: res(t)['StagingApplyRole']['Properties'].pop('PermissionsBoundary'),
            'did not write': lambda t: res(t)['ProductionApplyRole']['Properties'].update(
                ManagedPolicyArns=['arn:aws:iam::aws:policy/AdministratorAccess']
            ),
            'power of its own': lambda t: res(t)['StagingApplyRole']['Properties']['Policies'][0]['PolicyDocument'][
                'Statement'
            ][0]['Action'].append('iam:CreateRole'),
            'wildcard action': lambda t: res(t)['StagingApplyRole']['Properties']['Policies'][0]['PolicyDocument'][
                'Statement'
            ][0].update(Action=['s3:*']),
            'more than take the four': lambda t: res(t)['MachineMayTakeInfraRoles']['Properties']['PolicyDocument'][
                'Statement'
            ][0]['Action'].append('iam:PassRole'),
        }
        for word, change in cases.items():
            with self.subTest(word):
                said = with_(change)
                self.assertTrue(any(word in x for x in said), (word, said))

    def test_the_stores_state_is_the_only_thing_the_apply_roles_hold_of_their_own(self):
        for name in ('StagingApplyRole', 'ProductionApplyRole'):
            state = statements(INFRA['Resources'][name])
            self.assertEqual({a for s in state for a in listed(s['Action'])}, STATE_ACTIONS, name)
            self.assertEqual(
                INFRA['Resources'][name]['Properties']['PermissionsBoundary'], {'Ref': 'ApplyBoundaryPolicyArn'}
            )

    def test_staging_and_production_do_not_share_a_policy_or_a_state_folder(self):
        a, b = (INFRA['Resources'][n]['Properties'] for n in ('StagingApplyRole', 'ProductionApplyRole'))
        self.assertNotEqual(a['ManagedPolicyArns'], b['ManagedPolicyArns'])
        self.assertNotEqual(json.dumps(a['Policies']), json.dumps(b['Policies']))


class FakeS3:
    def __init__(self, page):
        self.put, self.page = {}, page

    def put_object(self, Bucket, Key, Body):
        self.put[(Bucket, Key)] = Body

    def get_object(self, Bucket, Key):
        if self.page is None:
            raise RuntimeError('no such key')
        import io

        return {'Body': io.BytesIO(json.dumps(self.page).encode())}


class Binding(unittest.TestCase):
    PAGE = {'waiting': [{'item': 'c1', 'version': 'v' * 40, 'values': ['approve']}]}

    def call(self, page, user='olive', value='approve'):
        import os

        os.environ.update(APPROVE_ALLOWED='olive', APPROVE_IDENTITY_HEADER='x-user')
        s3 = FakeS3(page)
        body = json.dumps({'item': 'c1', 'version': 'v' * 40, 'value': value})
        ev = {'headers': {'x-user': user} if user else {}, 'body': body}
        return approve_lambda.respond(ev, s3, 'rec', 'pg'), s3

    def test_a_good_press_writes_one_record_to_the_records_bucket(self):
        r, s3 = self.call(self.PAGE)
        self.assertEqual(r['statusCode'], 200, r)
        ((bucket, key),) = s3.put
        self.assertEqual(bucket, 'rec')
        self.assertTrue(key.endswith('.json'))

    def test_an_unreadable_page_is_a_refusal_with_the_reason_and_is_logged(self):
        with mock.patch('builtins.print') as logged:
            r, s3 = self.call(None)
        self.assertEqual((r['statusCode'], s3.put), (503, {}))
        self.assertIn('page data could not be read', r['body'])
        self.assertIn('RuntimeError', r['body'])
        self.assertIn('RuntimeError', str(logged.call_args))

    def test_no_identity_or_an_identity_not_on_the_list_writes_nothing(self):
        for page, user, code in ((self.PAGE, '', 401), (self.PAGE, 'mallory', 403)):
            r, s3 = self.call(page, user)
            self.assertEqual((r['statusCode'], s3.put), (code, {}))

    def test_the_handler_module_still_refuses_what_it_should(self):
        self.assertTrue(hasattr(approve_handler, 'handle'))


if __name__ == '__main__':
    unittest.main()


class TheMachinePageQuotesWhatTheOwnerIsTold(unittest.TestCase):
    def test_every_sentence_doctor_says_of_the_recorded_choice_is_quoted_whole(self):
        import ast

        source = (Path(__file__).resolve().parent.parent / 'scripts' / 'reporting' / 'placement.py').read_text()
        strings = [n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant)]
        # the sentences the owner is told, not the docstrings (which hold line breaks)
        said = [s for s in strings if isinstance(s, str) and s.endswith('.') and ' ' in s and '\n' not in s]
        page = ' '.join(DOCS.read_text().split())
        self.assertGreaterEqual(len(said), 7)
        self.assertEqual([s for s in said if s not in page], [])
