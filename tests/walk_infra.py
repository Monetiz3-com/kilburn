"""One step of the demo walk: a change to a project's infrastructure goes through the real plan reader and the rules
that decide, with a shell script standing for the account. It is planned, the page shows its words (what it makes, its
cost, what is new of a kind the reader does not know), the owner's first record is not enough where the plan opens
something, the second yes lets the stand-in apply it once, and a difference made by hand on the stand-in opens exactly
one card. The plan holds two invented kinds (one plain, one made public) and a known one (a security group open to the
whole world), so the second yes comes from both of the reader's paths.

The owner's records here are written by the owner's own command (`approve-local`, the local route) with the real
checks put back (`_paths.real_owner_checks`), after the page's own row for the plan exists, and one record forged
without the owner's mark must be refused.
The question about the remote is not part of this step. What this does not prove: the signed route (the walk's other
steps sign with the approval function), the owner's terminal and typed name (they are asked of a person), and the
owner's key and store on a computer of their own. Without the owner's record the step fails."""

import json
import os
import shutil
import stat
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import apply, words
from infra import page as infra_page
from reporting import pagerender
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import approvals, mergejob, release

OWNER = 'olive'
VAULT = {'address': 'acme_vault.logs', 'type': 'acme_vault', 'change': {'actions': ['create'], 'after': {'name': 'x'}}}
GATE = {
    'address': 'acme_gate.front',
    'type': 'acme_gate',
    'change': {'actions': ['create'], 'after': {'publicly_accessible': True}},
}
OPEN = {
    'address': 'aws_security_group_rule.world',
    'type': 'aws_security_group_rule',
    'change': {'actions': ['create'], 'after': {'type': 'ingress', 'cidr_blocks': ['0.0.0.0/0'], 'protocol': '-1'}},
}
BY_HAND = {'address': 'acme_vault.logs', 'type': 'acme_vault', 'change': {'actions': ['update'], 'after': {'n': 1}}}


def check(ok, why):
    if not ok:
        raise AssertionError(why)


def script(folder, name, body):
    p = Path(folder) / name
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


def press(p, folder, item, version):
    """The owner's yes through the owner's own command, where the page's row for it exists: the page is written as the
    machine writes it, and `approve-local` marks the record with the owner's key."""
    out = Path(folder) / 'site'
    pagerender.write_files(p.root, p.cfg(), p.gh, out, readings={'failing': [], 'ok': True})
    shutil.copy(out / 'page.json', Path(p.root) / '.factory' / 'page.json')
    approvals.write_local(p.cfg(), p.root, item, version, 'approve', OWNER)


def forge(records, item, version):
    """A record in the owner's name that the owner's command never marked."""
    rec = {
        'item': item,
        'version': version,
        'value': 'approve',
        'who': OWNER,
        'via': 'local',
        'at': '2030-01-01T09:31:00Z',
    }
    approvals.Store(records).put(rec)


def an_infrastructure_change_is_planned_approved_twice_applied_once_and_drift_opens_one_card(walk):
    with ExitStack() as stack:
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        records, log, account = folder / 'records', folder / 'log', folder / 'account.json'
        account.write_text(json.dumps({'resource_changes': []}))
        env = {
            'FACTORY_SCAN_NO_LOCAL': '1',
            'FACTORY_GRADE_WRAPPER': '["env"]',
            'FACTORY_NOW': '2030-01-01T09:00:00Z',
            'XDG_CONFIG_HOME': str(folder / 'config'),
        }
        stack.enter_context(mock.patch.dict(os.environ, env))
        approvals.make_key(records)  # the owner's mark key, outside the project
        stack.enter_context(_paths.real_owner_checks())
        p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'approval_store': str(records),
                'owners': [OWNER],
                'infra_backend': 's3://state/prod',
                'infra_plan_cmd': 'echo planned >> "%s"; cat infra/plan.json > "$FACTORY_INFRA_PLAN"' % log,
                'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
                'infra_cost_cmd': 'echo 12.5',
                'infra_apply_cmd': 'echo applied >> "%s"; cat "$FACTORY_INFRA_PLAN" > /dev/null' % log,
                'infra_drift_hours': 24,
                'infra_drift_cmd': 'cat "%s" > "$FACTORY_INFRA_PLAN"' % account,
                'staging_cmd': script(folder, 'staging.sh', 'echo staging >> "%s"' % log),
                'verify_cmd': script(folder, 'verify.sh', 'true'),
                'production_cmd': script(folder, 'production.sh', 'echo production >> "%s"' % log),
            },
            files=FEATURE,
        )
        stack.callback(shutil.rmtree, p.tmp, True)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        plan = {'resource_changes': [VAULT, GATE, OPEN]}
        pr = p.pr('1', {'infra/plan.json': plan}, branch='task/1')

        def machine():
            for open_pr in p.gh.open_prs():
                p.gh.post_status(open_pr['head']['sha'], 'factory/scan', 'success', 'x')
            return mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)

        def waiting():
            return infra_page.items(p.gh, p.cfg(), p.root)

        def applied():
            return log.read_text().count('applied') if log.exists() else 0

        machine()
        (first,) = waiting()
        for part in (
            'This plan makes 3',
            'Cost: 12.50',
            'Created, of a kind Kilburn does not read: acme_vault.',
            'acme_gate',
            'aws_security_group_rule.world opens a security group to the whole world',
        ):
            check(part in first['sentence'], 'the page does not say "%s": %s' % (part, first['sentence']))
        press(p, folder, first['item'], first['version'])
        machine()
        check(
            any('the owner approved plan' in c['body'] for c in p.gh.comments(pr['number'])),
            "the owner's record of the first yes was not used: nothing says the plan was approved",
        )
        (second,) = waiting()
        check(second['item'].endswith('/data'), 'a plan that opens a new kind asks no second yes: %s' % second['item'])
        for part in ('acme_gate', 'aws_security_group_rule.world opens a security group to the whole world'):
            check(part in second['sentence'], 'the second yes does not name "%s": %s' % (part, second['sentence']))
        forge(records, second['item'], second['version'])
        machine()
        check(
            not any('the owner said yes to the removal' in c['body'] for c in p.gh.comments(pr['number'])),
            'the second yes was taken from a record the owner never marked',
        )
        pr['state'] = 'closed'  # the change lands on the first yes alone: the second yes is met after it has landed
        sha = p.main_commit('Infra change (#1)', {'infra/plan.json': plan})
        machine()
        check(applied() == 0, 'the plan was applied on the first yes alone')
        stuck = release.status_of(p.gh, sha, release.STAGING, p.cfg())['description']
        check('removes data or opens access' in stuck, 'staging does not say the second yes is missing: %s' % stuck)
        (landed,) = waiting() or [{}]
        check(
            landed.get('item') == second['item']
            and 'landed; its apply waits for your second yes' in landed['sentence'],
            'the owner is stuck: staging waits for the second yes and the page offers no row to press: %s' % waiting(),
        )
        press(p, folder, second['item'], second['version'])
        machine()
        machine()
        check(applied() == 1, 'the stand-in account was applied %d times, not once' % applied())
        check(waiting() == [], 'the page still offers the owner the plan after the apply')

        def drift_cards():
            return [i for i in p.gh.issues_.values() if i.get('title') == words.DRIFT_TITLE]

        for day in (2, 3):
            os.environ['FACTORY_NOW'] = '2030-01-0%dT10:00:00Z' % day
            machine()
        check(drift_cards() == [], 'drift opened a card with no difference on the account')
        account.write_text(json.dumps({'resource_changes': [BY_HAND]}))
        for day in (4, 5, 6):
            os.environ['FACTORY_NOW'] = '2030-01-0%dT10:00:00Z' % day
            machine()
        check(len(drift_cards()) == 1, 'drift opened %d cards, not one' % len(drift_cards()))
        check(applied() == 1, 'drift applied something')


def safe(name):
    """A plan of one known kind that is narrow: it needs the owner's first yes and no second one."""
    one = {
        'address': 'aws_security_group.' + name,
        'type': 'aws_security_group',
        'change': {'actions': ['create'], 'after': {'ingress': []}},
    }
    return {'resource_changes': [one]}


def an_infrastructure_apply_with_the_folder_of_this_computer_lost_is_refused_not_guessed(walk):
    """The folder `.factory/infra` holds the saved plans and the total spent. Lost, a saved plan is refused with its
    words (`GONE_FILE`), and the total spent is unknown, not zero: with a spend limit set, the apply needs the owner's
    second yes and says so, and without it nothing is applied."""
    with ExitStack() as stack:
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        records, log = folder / 'records', folder / 'log'
        stack.enter_context(
            mock.patch.dict(
                os.environ,
                {
                    'FACTORY_SCAN_NO_LOCAL': '1',
                    'FACTORY_GRADE_WRAPPER': '["env"]',
                    'FACTORY_NOW': '2030-01-01T09:00:00Z',
                    'XDG_CONFIG_HOME': str(folder / 'config'),
                },
            )
        )
        approvals.make_key(records)
        stack.enter_context(_paths.real_owner_checks())
        p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'approval_store': str(records),
                'owners': [OWNER],
                'infra_backend': 's3://state/prod',
                'infra_plan_cmd': 'cat infra/plan.json > "$FACTORY_INFRA_PLAN"',
                'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
                'infra_cost_cmd': 'echo 10',
                'infra_spend_limit': 1000,
                'infra_apply_cmd': 'echo applied >> "%s"; cat "$FACTORY_INFRA_PLAN" > /dev/null' % log,
                'staging_cmd': script(folder, 'staging.sh', 'true'),
                'verify_cmd': script(folder, 'verify.sh', 'true'),
                'production_cmd': script(folder, 'production.sh', 'true'),
            },
            files=FEATURE,
        )
        stack.callback(shutil.rmtree, p.tmp, True)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        kept = Path(p.root) / '.factory' / 'infra'

        def machine():
            for open_pr in p.gh.open_prs():
                p.gh.post_status(open_pr['head']['sha'], 'factory/scan', 'success', 'x')
            return mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)

        def waiting():
            return infra_page.items(p.gh, p.cfg(), p.root)

        def applied():
            return log.read_text().count('applied') if log.exists() else 0

        def staged(sha):
            return release.status_of(p.gh, sha, release.STAGING, p.cfg())['description']

        def land(task, plan, say):
            """The change is planned, given its first yes, and landed on main: the sha, and the second row if any."""
            pr = p.pr(task, {'infra/plan.json': plan}, branch='task/' + task)
            machine()
            (first,) = waiting()
            press(p, folder, first['item'], first['version'])
            machine()
            pr['state'] = 'closed'
            sha = p.main_commit('Infra change (#%s)' % task, {'infra/plan.json': plan})
            machine()
            return sha

        one = land('1', safe('one'), 'first')
        machine()
        check(applied() == 1, 'a narrow plan with its first yes was not applied: %s' % staged(one))
        done = release.status_of(p.gh, one, apply.CONTEXT, p.cfg())['description']
        check(done.endswith(' cost 10.0'), 'the status of the apply does not carry its cost: %s' % done)
        shutil.rmtree(kept)  # this computer loses its folder: the saved plans and the total spent
        two = land('2', safe('two'), 'second')  # planned again; the total is rebuilt from what GitHub holds
        machine()
        check(applied() == 2, 'the rebuilt total did not let the first yes apply: %s' % staged(two))
        p.gh.post_status(
            one, apply.CONTEXT, 'success', done.split(' cost ')[0]
        )  # as an apply made before the cost was kept
        shutil.rmtree(kept)  # lost again, and now what GitHub holds gives no cost for the first
        three = land('3', safe('three'), 'third')  # the total is unknown, not zero
        check(applied() == 2, 'the apply went ahead on the first yes with the total spent lost: %s' % staged(three))
        check(
            'cannot be checked against the spend limit' in staged(three),
            'staging does not say the total spent is lost: %s' % staged(three),
        )
        (row,) = waiting()
        check(
            row['item'].endswith('/data') and 'total spent so far cannot be checked' in row['sentence'],
            'the page does not offer the second yes in the words of the lost total: %s' % row['sentence'],
        )
        press(p, folder, row['item'], row['version'])
        machine()
        machine()
        check(applied() == 3, 'the second yes did not stand in for the limit: %s' % staged(three))
        four = land('4', safe('four'), 'fourth')
        for saved in kept.glob('*/plan.bin'):  # its saved plan is lost after the yes, before the apply
            saved.unlink()
        machine()
        check(applied() == 3, 'a plan whose saved file is gone was applied: %s' % staged(four))
        check(
            'is gone or cannot be read' in staged(four),
            'staging does not say the saved plan is gone: %s' % staged(four),
        )
