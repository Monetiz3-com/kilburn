"""A run's model calls are bound to its role, and a review's family is the relay's stamp:
the relay signs a model call only for a provider its run's tool uses (a builder asking for the reviewer's provider
is refused, nothing reaches the provider, the refusal is recorded without key or body), and the runner's line for a
review carries the family the relay stamped, which the merge job counts instead of the family the text claims."""

import copy
import errno
import http.client
import http.server
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_relay
from management import hookcanary

from fake import CFG
from helpers import needs_sockets, repo_with_origin, sh
from repo_helpers import RULES, Project, manifest
from sfk import agents, mergejob, relay
from sfk.common import DEFAULTS, review_first_line
from sfk.records import Records, records_dir

ENV = dict(test_relay.ENV, OPENAI_API_KEY='sk-' + 'o' * 40)
WORDS = "this run's role does not use that model"


def models(**sides):
    return dict(CFG['models'], **sides)


Upstream = test_relay.Upstream


class WhichProviders(unittest.TestCase):
    def test_a_runs_providers_are_its_tools_and_never_another_tools(self):
        claude = {'family': 'a', 'command': ['claude', '-p']}
        codex = {'family': 'b', 'command': ['codex', 'exec', '-']}
        cfg = dict(CFG, models={'primary': claude, 'secondary': codex})
        self.assertEqual(relay.run_providers(cfg, claude), {'anthropic'})
        self.assertEqual(relay.run_providers(cfg, codex), {'openai'})

    def test_a_tool_with_only_one_family_in_the_settings_has_its_own_providers(self):
        codex = {'family': 'b', 'command': ['codex', 'exec', '-']}
        self.assertEqual(relay.run_providers(dict(CFG, models={'primary': codex}), codex), {'openai'})

    def test_a_tool_that_names_none_gets_the_providers_no_other_tool_uses(self):
        claude = {'family': 'a', 'command': ['claude', '-p']}
        other = {'family': 'b', 'command': ['mytool']}
        cfg = dict(
            CFG,
            models={'primary': claude, 'secondary': other},
            relay_providers={'local': {'upstream': 'http://127.0.0.1:1'}},
        )
        self.assertEqual(relay.run_providers(cfg, other), {'openai', 'local'})  # never the claude tool's
        self.assertEqual(relay.run_providers(cfg, dict(other, providers=['local'])), {'local'})  # as the settings say

    def test_no_model_to_go_by_binds_nothing(self):
        self.assertIsNone(relay.run_providers(CFG, None))


class AskedOverTheSocket(unittest.TestCase):
    def serve(self):
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        Upstream.seen = []
        url = 'http://127.0.0.1:%d' % srv.server_address[1]
        self.cfg = copy.deepcopy(CFG)
        self.cfg['relay_providers'] = {'anthropic': {'upstream': url}, 'openai': {'upstream': url}}

    def ask(self, s, provider, request=b'GET /v1/models HTTP/1.1\r\n\r\n'):
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(10)
        c.connect(s.path)
        c.sendall(json.dumps({'op': 'model', 'provider': provider}).encode() + b'\n' + request)
        try:
            c.shutdown(socket.SHUT_WR)
        except OSError as e:  # the relay refused and closed first: a Mac then says not connected
            if e.errno != errno.ENOTCONN:
                raise
        buf = b''
        while chunk := c.recv(65536):
            buf += chunk
        c.close()
        return buf

    @needs_sockets
    def test_a_builder_asking_for_the_reviewers_provider_is_refused_and_nothing_reaches_the_provider(self):
        self.serve()
        root = Path(tempfile.mkdtemp())
        with relay.Relay(self.cfg, root, environ=ENV).open(3, 'builder', root, 'claude', {'anthropic'}) as s:
            got = self.ask(s, 'openai', b'POST /v1/responses HTTP/1.1\r\nContent-Length: 9\r\n\r\nsecretbody')
            self.assertTrue(got.startswith(b'HTTP/1.1 403'))
            self.assertIn(WORDS.encode(), got)
            self.assertEqual(Upstream.seen, [])  # nothing was sent anywhere, with any key
            refused = [c for c in s.calls if c['op'] == 'model-refused']
            self.assertEqual([c['why'] for c in refused], [WORDS])
            text = json.dumps(s.calls)
            self.assertNotIn('secretbody', text)
            self.assertNotIn(ENV['OPENAI_API_KEY'], text)
            ok = self.ask(s, 'anthropic')  # its own provider still works
            self.assertTrue(ok.startswith(b'HTTP/1.1 200'))
        self.assertEqual(Upstream.seen[-1][1]['x-api-key'], ENV['ANTHROPIC_API_KEY'])

    @needs_sockets
    def test_a_session_given_no_binding_keeps_the_old_reach(self):
        self.serve()
        root = Path(tempfile.mkdtemp())
        with relay.Relay(self.cfg, root, environ=ENV).open(3, 'builder', root) as s:
            self.assertTrue(self.ask(s, 'openai').startswith(b'HTTP/1.1 200'))

    @needs_sockets
    def test_a_provider_that_is_no_text_is_refused_with_the_sentence_and_raises_nothing(self):
        self.serve()
        root = Path(tempfile.mkdtemp())
        for bound in ({'anthropic'}, None):
            with relay.Relay(self.cfg, root, environ=ENV).open(3, 'builder', root, 'claude', bound) as s:
                for odd in (['openai'], {'a': 1}, 7, None, True):
                    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    c.settimeout(10)
                    c.connect(s.path)
                    c.sendall(
                        json.dumps({'op': 'model', 'provider': odd}).encode() + b'\nGET /v1/models HTTP/1.1\r\n\r\n'
                    )
                    try:
                        c.shutdown(socket.SHUT_WR)
                    except OSError as e:  # the relay refused and closed first: a Mac then says not connected
                        if e.errno != errno.ENOTCONN:
                            raise
                    got = b''
                    while chunk := c.recv(65536):
                        got += chunk
                    c.close()
                    self.assertTrue(got.startswith(b'HTTP/1.1 403'), (odd, got))
                    self.assertIn(WORDS.encode(), got)
        self.assertEqual(Upstream.seen, [])

    def test_the_agents_environment_names_only_its_runs_providers(self):
        env = relay.agent_env(dict(CFG, sandbox={'model_access': 'relay'}), '/s', only={'anthropic'})
        self.assertEqual(set(json.loads(env['FACTORY_RELAY_MODELS'])), {'anthropic'})
        self.assertIn('ANTHROPIC_API_KEY', env)
        self.assertNotIn('OPENAI_API_KEY', env)
        both = relay.agent_env(dict(CFG, sandbox={'model_access': 'relay'}), '/s')
        self.assertEqual(set(json.loads(both['FACTORY_RELAY_MODELS'])), {'anthropic', 'openai'})


TOOL = (  # a model tool that asks the relay for each provider and writes down what it was answered
    '#!%s\nimport errno, json, os, socket\n'
    'out = {}\n'
    'for name in ("openai", "anthropic"):\n'
    '    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)\n'
    '    c.connect(os.environ["FACTORY_RELAY"])\n'
    '    ask = json.dumps({"op": "model", "provider": name}) + "\\nGET /v1/models HTTP/1.1\\r\\n\\r\\n"\n'
    '    c.sendall(ask.encode())\n'
    '    try:\n'
    '        c.shutdown(socket.SHUT_WR)\n'
    '    except OSError as e:  # the relay refused and closed first: a Mac then says not connected\n'
    '        if e.errno != errno.ENOTCONN:\n'
    '            raise\n'
    '    buf = b""\n'
    '    while True:\n'
    '        chunk = c.recv(65536)\n'
    '        if not chunk:\n'
    '            break\n'
    '        buf += chunk\n'
    '    out[name] = buf.decode()[:200]\n'
    'open(os.environ["DUMP"], "w").write(json.dumps({"out": out, "env": dict(os.environ)}))\n'
)


class ThroughTheLaunch(unittest.TestCase):
    @needs_sockets
    def test_a_launched_run_may_use_its_own_tools_provider_only(self):
        tmp, root = repo_with_origin()
        work = root / '.factory' / 'work' / 'builder-4'
        work.parent.mkdir(parents=True)
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(work))
        tool = Path(tmp) / ('cl' + 'aude')  # named as the tool is: the kit reads which runtime it is from the name
        tool.write_text(TOOL % sys.executable)
        tool.chmod(0o755)
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        Upstream.seen = []
        url = 'http://127.0.0.1:%d' % srv.server_address[1]
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary']['command'] = [str(tool)]
        cfg.update(
            relay=True,
            sandbox={'model_access': 'relay'},
            agent_env=list(cfg['agent_env']) + ['DUMP'],
            relay_providers={'anthropic': {'upstream': url}, 'openai': {'upstream': url}},
        )
        dump = tmp / 'dump.json'
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'))
        with mock.patch.dict(os.environ, dict(ENV, DUMP=str(dump))):
            ok, log = relay.launcher(cfg, root, relay=rl)(cfg, 'builder', 'Build.', work, root / 'runs' / '4')
        self.assertTrue(ok, log.read_text())
        got = json.loads(dump.read_text())
        self.assertIn('403', got['out']['openai'])
        self.assertIn(WORDS, got['out']['openai'])
        self.assertIn('200', got['out']['anthropic'])
        self.assertEqual(set(json.loads(got['env']['FACTORY_RELAY_MODELS'])), {'anthropic'})
        self.assertEqual(len(Upstream.seen), 1)  # only the run's own provider's call reached anything


HEAD = 'a' * 40


class TheFamilyOnTheLine(unittest.TestCase):
    def records(self, **review):
        root = Path(tempfile.mkdtemp())
        cfg = dict(CFG)
        Records(records_dir(cfg, root)).append(
            'review',
            dict(
                {'role': 'reviewer', 'family': 'gpt', 'head': HEAD, 'pr': 9, 'account': 'rev', 'review': 41}, **review
            ),
        )
        return cfg, root

    def test_the_family_is_read_from_the_relays_own_record_of_that_review(self):
        cfg, root = self.records()
        self.assertEqual(hookcanary.stamped(cfg, root, 9, HEAD, 'rev'), {41: 'gpt'})
        self.assertEqual(hookcanary.stamped(cfg, root, 9, HEAD, 'REV'), {41: 'gpt'})

    def test_a_record_of_another_pull_request_head_account_or_with_no_review_or_a_bad_family_names_nothing(self):
        for change in (
            {'pr': 8},
            {'head': 'b' * 40},
            {'account': 'someone'},
            {'review': None},
            {'family': 'a b'},
            {'family': ''},
        ):
            cfg, root = self.records(**change)
            self.assertEqual(hookcanary.stamped(cfg, root, 9, HEAD, 'rev'), {}, change)

    def test_a_record_of_another_kind_names_nothing(self):
        cfg, root = self.records()
        Records(records_dir(cfg, root)).append(
            'other', {'family': 'gpt', 'head': HEAD, 'pr': 9, 'account': 'rev', 'review': 52}
        )
        self.assertEqual(hookcanary.stamped(cfg, root, 9, HEAD, 'rev'), {41: 'gpt'})

    def test_no_record_at_all_names_nothing(self):
        self.assertEqual(hookcanary.stamped(CFG, tempfile.mkdtemp(), 9, HEAD, 'rev'), {})


WAITING = 'waiting for approvals: security: two reviewer accounts'


def marked(role, family=''):
    kind = 'check' if role.endswith('checker') else 'review'
    return 'Factory %s: %s%s\nlooks right' % (kind, role, ' family=' + family if family else '')


def risky():
    feature = manifest('T1', ['src/**'], 'test -f src/feature.txt')
    p = Project(
        {'risk_policy': DEFAULTS['risk_policy'], 'accounts': dict(RULES['accounts'], reviewer2='')}, files=feature
    )
    p.main_commit('manifest', manifest('T1', ['src/**'], 'test -f src/feature.txt', risk=['security']))
    return p, p.pr('T1', {'src/feature.txt': 'done\n'})


def posted(p, pr, who, body, line_family):
    """A review whose text claims one thing and whose runner's line (from the relay's stamp) says another."""
    p.gh.reviews_[pr['number']].append(
        {'user': {'login': who}, 'state': 'APPROVED', 'commit_id': pr['head']['sha'], 'body': body}
    )
    n = 7000 + len(p.gh.reviews_[pr['number']]) - 1
    line = 'Factory: guarded review %d by %s on %s' % (n, who, pr['head']['sha'])
    p.gh.say(pr['number'], p.gh.me, line + (' family=' + line_family if line_family else ''))


class TheMergeJobCountsTheLine(unittest.TestCase):
    def test_a_pair_of_families_the_lines_name_lands(self):
        p, pr = risky()
        posted(p, pr, 'bot-review', marked('build_checker', 'claude'), 'claude')
        posted(p, pr, 'bot-review', marked('reviewer', 'gpt'), 'gpt')
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_a_text_that_claims_a_second_family_the_line_does_not_name_does_not_count(self):
        for check_line, review_line in (('claude', ''), ('', 'gpt'), ('', ''), ('claude', 'claude')):
            p, pr = risky()
            posted(p, pr, 'bot-review', marked('build_checker', 'claude'), check_line)
            posted(p, pr, 'bot-review', marked('reviewer', 'gpt'), review_line)  # claims gpt: the line says otherwise
            self.assertIn(WAITING, p.run()[0][0], (check_line, review_line))

    def test_the_line_decides_over_the_text_both_ways(self):
        p, pr = risky()
        posted(p, pr, 'bot-review', marked('build_checker', 'claude'), 'claude')
        posted(p, pr, 'bot-review', marked('reviewer', 'claude'), 'gpt')  # the text says claude, the relay says gpt
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_a_text_that_brings_two_families_is_not_read_as_the_second_and_the_stamp_alone_counts(self):
        two = 'Factory review: reviewer family=gpt family=claude\nlooks right'
        for check_claim, review_claim, check_line, review_line in (
            (marked('build_checker', 'claude'), two, 'claude', ''),  # the line names none: none counts
            (marked('build_checker', 'claude'), two, 'claude', 'claude'),  # the line names the check's family
            (two.replace('reviewer', 'build_checker').replace('review', 'check', 1), two, '', ''),
        ):
            p, pr = risky()
            posted(p, pr, 'bot-review', check_claim, check_line)
            posted(p, pr, 'bot-review', review_claim, review_line)
            self.assertIn(WAITING, p.run()[0][0], (check_line, review_line))
        p, pr = risky()  # the same text under a line that names the other family: the stamp is what counts
        posted(p, pr, 'bot-review', marked('build_checker', 'claude'), 'claude')
        posted(p, pr, 'bot-review', two, 'gpt')
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_two_lines_for_one_review_that_disagree_count_for_no_family(self):
        p, pr = risky()
        posted(p, pr, 'bot-review', marked('build_checker', 'claude'), 'claude')
        posted(p, pr, 'bot-review', marked('reviewer', 'gpt'), 'gpt')
        n = 7000 + len(p.gh.reviews_[pr['number']]) - 1
        p.gh.say(
            pr['number'],
            p.gh.me,
            'Factory: guarded review %d by bot-review on %s family=claude' % (n, pr['head']['sha']),
        )
        self.assertIn(WAITING, p.run()[0][0])  # a later line naming another family does not win
        p, pr = risky()
        posted(p, pr, 'bot-review', marked('build_checker', 'claude'), 'claude')
        posted(p, pr, 'bot-review', marked('reviewer', 'gpt'), '')  # a line without a family, then one with
        n = 7000 + len(p.gh.reviews_[pr['number']]) - 1
        p.gh.say(
            pr['number'], p.gh.me, 'Factory: guarded review %d by bot-review on %s family=gpt' % (n, pr['head']['sha'])
        )
        self.assertIn(WAITING, p.run()[0][0])

    def test_a_review_with_no_family_still_counts_where_one_family_is_allowed(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('build_checker'))
        self.assertTrue(mergejob.restamped(marked('build_checker'), '').startswith('Factory check: build_checker\n'))

    def test_restamping_keeps_the_rest_of_the_text_and_sets_or_clears_the_family(self):
        text = marked('reviewer', 'gpt') + '\nmore'
        self.assertEqual(mergejob.restamped(text, 'claude').split('\n')[0], 'Factory review: reviewer family=claude')
        self.assertEqual(mergejob.restamped(text, '').split('\n')[0], 'Factory review: reviewer')
        self.assertTrue(mergejob.restamped(text, 'claude').endswith('\nlooks right\nmore'))
        self.assertEqual(mergejob.restamped(None, 'x'), ' family=x')
        self.assertEqual(mergejob.restamped('Factory review: reviewer', 'x'), 'Factory review: reviewer family=x')


class TheRunnersLineCarriesIt(unittest.TestCase):
    def test_the_pattern_of_the_line_reads_the_family_and_the_owners_record_in_either_order(self):
        for tail, fam, rec in (
            ('', '', ''),
            (' family=gpt', 'gpt', ''),
            (" by the owner's record", '', " by the owner's record"),
            (" family=gpt by the owner's record", 'gpt', " by the owner's record"),
        ):
            m = mergejob.GUARDED.findall('Factory: guarded review 7 by rev on %s%s' % (HEAD, tail))
            self.assertEqual(m, [('7', 'rev', HEAD, fam, rec)], tail)

    def test_the_record_count_still_reads_a_line_with_a_family(self):
        gh = mock.Mock()
        gh.comments.return_value = [
            {'body': "Factory: guarded review 7 by rev on %s family=gpt by the owner's record" % HEAD},
            {'body': 'Factory: guarded review 8 by rev on %s family=gpt' % HEAD},
        ]
        self.assertEqual(hookcanary.on_record(gh, 9, HEAD), 1)


if __name__ == '__main__':
    unittest.main()


class FromTheRelaysReviewToTheRunnersLine(unittest.TestCase):
    @needs_sockets
    def test_a_review_the_relay_made_is_named_with_its_family_on_the_line_the_runner_writes(self):
        tmp, root = repo_with_origin()
        cfg = copy.deepcopy(CFG)
        gh = test_relay.FakeGh({5: {'head': {'ref': 'task/5'}}})
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'), gh_run=gh)
        with rl.open(5, 'reviewer', root, 'gpt') as s:
            got = relay.call(s.path, {'op': 'review', 'pr': 5, 'commit_id': HEAD, 'event': 'APPROVE', 'body': 'fine'})
            self.assertTrue(got['ok'], got)
        self.assertEqual(gh.calls[-1][2]['body'].split('\n')[0], review_first_line('reviewer', 'gpt'))  # as dictated
        login = cfg['accounts']['reviewer']
        self.assertEqual(hookcanary.stamped(cfg, root, 5, HEAD, login), {7: 'gpt'})
        posted_ = []
        api = mock.Mock()
        api.reviews.return_value = [
            {'id': 7, 'user': {'login': login}, 'commit_id': HEAD},
            {'id': 8, 'user': {'login': login}, 'commit_id': HEAD},  # made another way: no stamp, no family
        ]
        api.comment.side_effect = lambda n, text: posted_.append(text)
        hookcanary.judge(
            api, cfg, {'number': 5, 'head': HEAD}, {'run': 'reviewer', 'stage': 'x'}, {}, '', None, 0, root
        )
        self.assertEqual(
            posted_,
            [
                'Factory: guarded review 7 by %s on %s family=gpt\nFactory: guarded review 8 by %s on %s'
                % ((login, HEAD) * 2)
            ],
        )


class InRelayMode(unittest.TestCase):
    """The prompt dictates the first line of a review; in relay mode the agent sends its body to the relay, which writes
    that line itself: a body that begins with exactly that line is accepted and the line is written once."""

    def go(self, role, family, body, event='APPROVE'):
        tmp, root = repo_with_origin()
        cfg = copy.deepcopy(CFG)
        gh = test_relay.FakeGh({5: {'head': {'ref': 'task/5'}}})
        rl = relay.Relay(cfg, root, environ=ENV, remote=str(tmp / 'origin.git'), gh_run=gh)
        with rl.open(5, role, root, family) as s:
            got = relay.call(s.path, {'op': 'review', 'pr': 5, 'commit_id': HEAD, 'event': event, 'body': body})
        return got, gh

    @needs_sockets
    def test_the_line_the_prompt_dictates_is_accepted_and_written_once_for_every_role(self):
        for role in agents.REVIEW_ROLES:
            for family in ('claude', 'gpt', ''):
                first = review_first_line(role, family)
                for body in (first + '\nlooks right', first, first + '\n'):
                    got, gh = self.go(role, family, body)
                    self.assertTrue(got['ok'], (role, family, body, got))
                    posted = gh.calls[-1][2]['body']
                    self.assertEqual(posted.split('\n')[0], first, (role, family))
                    self.assertEqual(posted.count('Factory '), 1, posted)  # the marker once, never twice
                    self.assertEqual(posted.partition('\n')[2], body.partition('\n')[2])

    @needs_sockets
    def test_a_body_with_no_marker_still_gets_the_line_and_a_different_marker_is_still_refused(self):
        got, gh = self.go('build_checker', 'claude', 'looks right')
        self.assertEqual(gh.calls[-1][2]['body'], 'Factory check: build_checker family=claude\nlooks right')
        for body in (
            'Factory check: build_checker\nlooks right',  # no family: not the line
            'Factory check: build_checker family=gpt\nlooks right',
            'Factory review: reviewer family=claude\nlooks right',
            review_first_line('build_checker', 'claude') + '\n' + review_first_line('reviewer', 'gpt') + '\nx',
        ):
            got, gh = self.go('build_checker', 'claude', body)
            self.assertFalse(got['ok'], body)
            self.assertIn('writes the first line', got['error'])

    @needs_sockets
    def test_the_posted_first_line_carries_the_family_of_the_run(self):
        for role, family in (('build_checker', 'claude'), ('reviewer', 'gpt'), ('reviewer2', 'gpt')):
            got, gh = self.go(role, family, 'fine')
            first = gh.calls[-1][2]['body'].split('\n')[0]
            self.assertTrue(first.endswith(' family=' + family), first)
            self.assertEqual(first, review_first_line(role, family))
