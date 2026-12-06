"""The walk of a mature project with a JVM build: an adopted project of Scala behind sbt and a React interface
behind npm, two gates, a team pack with a server recipe, a functional specification traced to its code. Every step is
the real command or the real pass, except the question about the remote, which this walk does not switch on; the
build tools are the stand-ins of tests/standin_sbt.py and tests/_paths.py, which
print what the real tools print (recorded under profiles/fixtures/). It borrows the half-built walk's machinery
(tests/walk_old.py): the in-memory GitHub on a local origin, the runner and the machine passes, the scripted agents and
the owner's press; the project, its gates and the steps are its own."""

import json
import os
import re
import stat
import tempfile
from pathlib import Path
from unittest import mock

from test_plan import task, wave
from walk import Failed, check
from walk_old import ANSWERS, Fixture, HalfBuilt, project_files
from walk_owner import a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused

from repo_helpers import git_, write
from sfk import gateprofile

SCALA = {
    'build.sbt': 'name := "ledger"\nscalaVersion := "2.13.14"\n'
    'libraryDependencies += "org.scalatest" %% "scalatest" % "3.2.18" % Test\n',
    'src/main/scala/ledger/Ledger.scala': 'package ledger\n\nobject Ledger {\n'
    '  def total(xs: List[Int]): Int = xs.sum\n}\n',
    'src/main/scala/ledger/Settlement.scala': 'package ledger\n\nobject Settlement {\n'
    '  def close(day: Int): Boolean = day > 0\n}\n',
    'src/test/scala/ledger/LedgerSpec.scala': 'package ledger\n\nimport org.scalatest.funsuite.AnyFunSuite\n\n'
    'class LedgerSpec extends AnyFunSuite {\n  test("sums") { assert(Ledger.total(List(1, 2)) == 3) }\n}\n',
    'src/test/scala/ledger/SettlementSpec.scala': 'package ledger\n\nimport org.scalatest.funsuite.AnyFunSuite\n\n'
    'class SettlementSpec extends AnyFunSuite {\n  test("closes") { assert(Settlement.close(1)) }\n}\n',
}
WEB_DOWN = Path(tempfile.mkdtemp(prefix='walk-web-')) / 'down'  # while this file exists the web service is down
AT_RELEASE = WEB_DOWN.parent / 'at-release'  # present while the walk is at the release step
WEB = {
    'web/package.json': json.dumps({'name': 'web', 'scripts': {'test': 'sh test.sh'}}) + '\n',
    'web/test.sh': 'grep -q "export" src/App.tsx && ! grep -rq "planted fault" src && [ ! -e %s ]\n' % WEB_DOWN,
    'web/src/App.tsx': 'export const App = () => null;\n',
}
FUNCTIONAL = """# Closing a day

## Reopening

- A closed day can be reopened by an auditor within seven days, and not after.
- A day with a negative number cannot be closed.
"""
REQUIREMENT = (
    '# Requirement\n\nAn auditor can reopen a closed day.\n\n'
    '## Goal contract\n- Prohibited outcome: a day reopened after seven days\n- Environment: the ledger service\n'
    '- Final observer: the auditor\n- Deciding observation: the auditor sees the day open within seven days only\n\n'
    '## Decisions made\n- Seven days.\n\n## Open questions\nNone.\n'
)
SETTLEMENT = 'src/main/scala/ledger/Settlement.scala'
SETTLEMENT_LINE = 'def close(day: Int): Boolean = day > 0'  # the line the trace quotes from the code it touches
DOCKER = """#!/bin/sh
# a stand-in for `docker`: a container is a marker file; `run` lives until `stop` removes it, `exec` answers then
state="$(dirname "$0")/.containers"; mkdir -p "$state"; echo "$*" >> "$state/log"
case "$1" in
  run) name=; while [ $# -gt 0 ]; do [ "$1" = --name ] && name=$2; shift; done
       : > "$state/$name"; echo "7f3a1c0de9b2"; while [ -e "$state/$name" ]; do sleep 0.2; done ;;
  exec) [ -e "$state/$2" ] || { echo "Error response from daemon: No such container: $2" >&2; exit 1; }
        echo "/var/run/postgresql:5432 - accepting connections" ;;
  stop) rm -f "$state/$2"; echo "$2" ;;
  *) echo "docker: stand-in knows run, exec and stop" >&2; exit 2 ;;
esac
"""
TOOLS = {'tools/release.py': 'print("release the ledger")\n'}  # a helper script no gate guards


def jvm_files():
    """The half-built project's own files, with the build of a Scala service and a React interface in the place of its
    Python one: the same old CI, instruction file, skills and decisions, and no merge queue of its own."""
    files = dict(project_files())
    for name in ('package.json', 'scripts/test.sh', '.github/workflows/merge-queue.yml', '.factory/config.json'):
        files.pop(name)
    check_sh = files[
        'scripts/check.sh'
    ]  # the project's own tests are its own suites, not the factory's acceptance specs
    files['scripts/check.sh'] = check_sh.replace('sh scripts/test.sh', 'sbt "testOnly ledger.*"')
    files['README.md'] = '# Ledger\n\nA payments ledger: a Scala service and a React interface.\n'
    return dict(files, **SCALA, **WEB, **TOOLS)


class JvmFixture(Fixture):
    def __init__(self):
        super().__init__(jvm_files())


class JvmWalk(HalfBuilt):
    def fixture(self):
        return JvmFixture()

    def should_be_offered(self):
        """What waits for the owner at this step: the pack change, from the moment it is opened until it lands."""
        from sfk import fullrun

        pack = getattr(self, 'pack_pr', None)
        open_ = pack and self.job.pr(pack['number']).get('state') == 'open'
        want = super().should_be_offered()  # the base walk holds a checked lessons pull request of its own already
        mine = ('lessons', pack['head']['sha']) if open_ else None
        want = want + ([mine] if mine and mine not in want else [])
        main = self.main()  # a release waits for the full run of every gate
        return [w for w in want if w[0] != 'release' or fullrun.passed_on(self.job, self.cfg, self.root, main)]

    def run(self, say=lambda *_: None):
        """The walk with a `docker` stand-in first on the path (a pack's server recipe starts a container)."""
        bin_dir = Path(tempfile.mkdtemp(prefix='walk-bin-'))
        (bin_dir / 'docker').write_text(DOCKER)
        (bin_dir / 'docker').chmod((bin_dir / 'docker').stat().st_mode | stat.S_IXUSR)
        self.containers = bin_dir / '.containers'
        with mock.patch.dict(os.environ, {'PATH': str(bin_dir) + os.pathsep + os.environ['PATH']}):
            return super().run(say)

    def set_up_finds_two_gates_and_proves_each_by_a_planted_fault(self):
        from _paths import REAL_CLEAN

        from onboarding import wizard

        asked = []
        answers = dict(ANSWERS, id_pattern='', approval_public_key=str(self.keys[1]))
        with (
            mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN),
            mock.patch.dict(os.environ, {'HOME': str(self.home)}),
        ):
            code = wizard.run(self.root, out=asked.append, answers=answers, env={}, gh=(self.job, self.job))
        self.said = asked
        text = '\n'.join(asked)
        check(code == 0, 'set-up refused its answers: %s' % text[-300:])
        found = [p for p in self.job.prs if p['head']['ref'] == 'factory/setup']
        check(len(found) == 1, 'set-up did not open one settings pull request')
        self.setup_pr = found[0]
        cfg = json.loads(self.show(self.setup_pr['head']['sha'], '.factory/config.json'))
        check([g['name'] for g in cfg.get('gates') or []] == ['sbt', 'npm-web'], 'set-up found %s' % cfg.get('gates'))
        check('Breaking your' in text, 'set-up did not plant a fault to prove the gates')

    def the_owner_gives_the_project_a_staging_command_by_a_settings_change_and_the_factory_lands_it(self):
        from _paths import REAL_CLEAN

        from onboarding import wizard
        from walk import script

        self.staged, self.produced = self.tmp / 'staged', self.tmp / 'produced'
        release = {
            'staging_cmd': script('echo "$FACTORY_RELEASE_SHA" >> "%s"' % self.staged),
            'verify_cmd': script('test -s "%s"' % self.staged),
            'production_cmd': script('echo "$FACTORY_RELEASE_SHA" >> "%s"' % self.produced),
            'deploy_handling': 'the team gates every release',  # a release is a sign: how it is handled is said
        }
        check(not self.cfg.get('staging_cmd'), 'the project had a staging command before the owner agreed')
        before = len(self.job.prs)
        gone = {'old_queue_label': '', 'old_queue_workflow': '', 'old_agent_accounts': '', 'old_queue_handover': 'n'}
        answers = dict(ANSWERS, id_pattern='', approval_public_key=str(self.keys[1]), **release, **gone)
        with (  # the owner runs set-up again, as the documents say: it opens the settings change
            mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN),
            mock.patch.dict(os.environ, {'HOME': str(self.home)}),
        ):
            code = wizard.run(self.root, out=lambda *_: None, answers=answers, env={}, gh=(self.job, self.job))
        check(code == 0, 'set-up refused the staging command')
        found = [p for p in self.job.prs[before:] if p['head']['ref'].startswith('factory/setup')]
        check(len(found) == 1, 'the settings change was not opened as one pull request')
        new = json.loads(self.show(found[0]['head']['sha'], '.factory/config.json'))
        check(
            new.get('staging_cmd') == release['staging_cmd'], 'the change does not give the project a staging command'
        )
        pr = found[0]
        self.until('the page did not offer the settings change', lambda: self.page_has(version=pr['head']['sha']))
        said = self.offer('the settings change', version=pr['head']['sha'])['sentence']
        check("staging_cmd: not set -> '" in said, 'the page does not show the key: %s' % said[:300])
        self.record(self.offer('the settings change', version=pr['head']['sha']), 'approve', '2030-01-02T11:00:00Z')
        self.until('the factory did not land it', lambda: any(m[0] == pr['number'] for m in self.job.merges))
        self.refresh()
        check(self.cfg.get('staging_cmd') == release['staging_cmd'], 'main does not hold the staging command')

    def a_settings_change_that_turns_enforcement_off_is_shown_as_such_and_held_by_the_owner(self):
        from adoption import adopt

        before = len(self.job.prs)
        adopt.write_settings(self.cfg, self.root, self.job, {'adoption': 'observe'}, lambda *_: None)
        found = [p for p in self.job.prs[before:] if p['head']['ref'].startswith('factory/setup')]
        check(len(found) == 1, 'the settings change was not opened as one pull request')
        pr = found[0]
        self.until('the page did not offer the settings change', lambda: self.page_has(version=pr['head']['sha']))
        offer = self.offer('the settings change', version=pr['head']['sha'])
        check(
            offer['sentence'].find("Turns a guard off or widens what runs: adoption: 'enforce' -> 'observe'") >= 0,
            'the page does not say a guard is turned off: %s' % offer['sentence'][:300],
        )
        self.record(offer, 'hold', '2030-01-02T12:00:00Z')
        self.cycle()
        self.refresh()
        check(not any(m[0] == pr['number'] for m in self.job.merges), 'the held settings change was landed')
        check(self.cfg.get('adoption') == 'enforce', 'enforcement is off on main')
        self.job.close_issue(pr['number'])

    def a_settings_file_that_fails_the_rule_check_is_refused_whatever_the_owner_approves(self):
        from adoption import adopt

        before = len(self.job.prs)
        adopt.write_settings(self.cfg, self.root, self.job, {'risk_policy': {'none': 'nobody'}}, lambda *_: None)
        found = [p for p in self.job.prs[before:] if p['head']['ref'].startswith('factory/setup')]
        check(len(found) == 1, 'the settings change was not opened as one pull request')
        pr = found[0]
        self.until('the page did not offer the settings change', lambda: self.page_has(version=pr['head']['sha']))
        self.record(self.offer('the settings change', version=pr['head']['sha']), 'approve', '2030-01-02T13:00:00Z')
        self.cycle()
        said = (self.job.status_of(pr['head']['sha'], 'factory/grader') or {}).get('description', '')
        check('rule check' in said, 'the refusal does not name the rule check: %s' % said)
        check(not any(m[0] == pr['number'] for m in self.job.merges), 'a settings file that fails the check landed')
        self.job.close_issue(pr['number'])

    def a_functional_specification_is_given_ids_and_traced_to_the_code_and_the_plan_check_is_clean(self):
        import re

        from planning import requirement_ids

        from sfk import plan

        template = '- R-1: <describe what the user gets, in a sentence a test can decide>\n'
        write(self.root, {'docs/program/PRD.md': (self.root / 'docs/program/PRD.md').read_text().replace(template, '')})
        given = self.tmp / 'ledger.md'  # the document as the business gave it: kept whole, as given
        given.write_text(FUNCTIONAL)
        requirement_ids.make_ids(self.root, str(given), out=lambda *_: None)
        prd = (self.root / 'docs/program/PRD.md').read_text()
        ids = re.findall(r'^- (R-\d+):', prd, re.M)
        check(len(ids) == 2, 'the functional specification did not give two requirements ids: %s' % ids)
        again = (self.root / 'docs/plan/functional/ledger.ids.json').read_text()
        requirement_ids.make_ids(self.root, str(given), out=lambda *_: None)
        check(again == (self.root / 'docs/plan/functional/ledger.ids.json').read_text(), 'a second run changed the ids')
        for hint, text in (
            (
                '<describe the parts, the data and where it runs, in a few lines>',
                'A Scala service and a React interface.',
            ),
            (
                '<name each outside service the product depends on and what it is for; write None. when there are none>',  # noqa: E501
                'None.',
            ),
            (
                '<what the owner pays each month to run the product, one line each; write None. when there is none>',
                'None.',
            ),
            (
                '<each thing only the owner can do, and by when: `- what: by <date>`; write None. when there is none>',
                'None.',
            ),
            ('- TBD: <name each open question; write None. when there are none>', 'None.'),
        ):
            prd = prd.replace(hint, text)
        prd = re.sub(r'Requirements no task serves yet.*?\n', 'None.\n', prd, count=1)
        trace = {
            ids[0]: {'touches': [{'path': 'src/main/scala/ledger/Settlement.scala', 'quote': SETTLEMENT_LINE}]},
            ids[1]: {'nothing_exists': 'reopen, Reopen, reopened in src/ and web/'},
        }
        reopen = 'src/main/scala/ledger/Reopen.scala'
        write(
            self.root,
            {
                'docs/program/PRD.md': prd,
                'docs/plan/requirement.md': REQUIREMENT,
                'docs/plan/trace.json': json.dumps(trace, indent=2) + '\n',
                'docs/plan/wave-1.json': wave(
                    [
                        task(
                            'reopen-day',
                            ids,
                            title='An auditor can reopen a closed day',
                            goal='A closed day can be reopened within seven days.',
                            acceptance=['a closed day is reopened by an auditor'],
                            paths=['src/main/scala/ledger/Settlement.scala', reopen],
                            creates=[reopen],
                        )
                    ],
                    reqs=ids,
                ),
            },
        )
        self.ids = ids
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            said = []
            check(plan.run(self.root, self.cfg, out=said.append) == 0, 'the plan does not check clean: %s' % said[-3:])

    def a_trace_that_quotes_a_line_the_file_does_not_hold_is_refused(self):
        from sfk import plan

        path = self.root / 'docs/plan/trace.json'
        good = path.read_text()
        invented = good.replace(SETTLEMENT_LINE, 'def close(day: Int): Boolean = day >= 0')  # a line nobody wrote
        path.write_text(invented)
        try:
            with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
                said = []
                code = plan.run(self.root, self.cfg, out=said.append)
        finally:
            path.write_text(good)
        check(
            code != 0 and 'is not in that file' in ' '.join(said), 'the invented quote was not refused: %s' % said[-3:]
        )

    # --- the card of the plan's task, through the scripted agents (they write Scala, as the project's own are)

    def jvm_spec(self, n, stub, changes):
        """The spec of a card: a manifest, a contract with its design part, the acceptance test (Scala, run by sbt) and,
        when `stub` is true, the smallest stub of the class the test names (a compiled language's first rule)."""
        reopen, settlement = 'src/main/scala/ledger/Reopen.scala', 'src/main/scala/ledger/Settlement.scala'
        spec = 'src/test/scala/acceptance/%d/ReopenSpec.scala' % n
        manifest = {
            'id': str(n),
            'parent': '',
            'kind': 'behaviour',
            'paths': [settlement, reopen],
            'accept': gateprofile.test_command(
                self.cfg, spec
            ),  # the project's own command for one test, as its profile has it
            'risk': [],
            'depends': [],
            'wave_task': re.search(r'^Wave task: (\S+)', self.job.issue(n).get('body') or '', re.M).group(1),
        }
        if stub:
            manifest['stubs'] = [reopen]
        design = (
            '## Design\n\n### Changes\n- %s\n\n### Adds\n- %s::Reopen\n\n### Follows\n'
            '- src/main/scala/ledger/Ledger.scala::Ledger\n\n### Data\n- none\n\n### Tests\n- %s\n'
            % (changes, reopen, spec)
        )
        files = {
            'docs/tasks/%d/task.json' % n: json.dumps(manifest) + '\n',
            'docs/tasks/%d/contract.md' % n: '# %d\n\nAn auditor reopens a closed day within seven days.\n\n%s'
            % (n, design),
            spec: 'package acceptance.%d\n\nimport ledger.Reopen\nimport org.scalatest.funsuite.AnyFunSuite\n\n'
            'class ReopenSpec extends AnyFunSuite {\n  test("a day closed three days ago is reopened") {\n'
            '    assert(Reopen.reopen(1, 3))\n  }\n}\n' % n,
        }
        if stub:
            files[reopen] = (
                'package ledger\n\nobject Reopen {\n  def reopen(day: Int, daysSinceClose: Int): Boolean = ???\n}\n'
            )
        return files

    def spec_writer(self, text, cwd):
        n = int(re.search(r'task/(\d+)\.s', text).group(1))
        self.specs[n] = self.specs.get(n, 0) + 1
        try_ = self.specs[n]
        # the first try writes a test against a class that is not there and lands no stub; the second lands the stub
        # but names a class of Changes' file that it does not hold; the third is right
        name = SETTLEMENT + ('::Settlemnt' if try_ == 2 else '::Settlement')  # a name the file does not have
        self.agents._commit_push_open(text, cwd, self.jvm_spec(n, stub=try_ >= 2, changes=name))
        self.bad_specs[try_] = git_(cwd, 'rev-parse', 'HEAD')

    def builder(self, text, cwd):
        n = int(re.search(r'task/(\d+)', text).group(1))
        self.builds[n] = self.builds.get(n, 0) + 1
        reopen = 'package ledger\n\nobject Reopen {\n  def reopen(day: Int, since: Int): Boolean = since <= 7\n}\n'
        settlement = SCALA['src/main/scala/ledger/Settlement.scala'].replace(
            '}\n', '  def closedOn(day: Int): Boolean = close(day)\n}\n'
        )
        self.agents._commit_push_open(text, cwd, {'src/main/scala/ledger/Reopen.scala': reopen, SETTLEMENT: settlement})

    def the_queue_opens_the_card_for_the_functional_requirements_task(self):
        from sfk import queue

        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            queue.run(self.root, self.runner_cfg(), self.gh, out=lambda *_: None)
        cards = self.queue_cards()
        check(
            sorted(cards) == ['wave-1/reopen-day'], 'the queue opened %s, not the one task of the plan' % sorted(cards)
        )
        self.card = cards['wave-1/reopen-day']
        self.work, self.bad_specs = {}, {}
        self.scripted()
        self.cycle()

    def a_spec_with_no_stub_and_a_spec_naming_code_that_is_not_there_are_each_refused(self):
        branch = 'task/%d.s' % self.card

        def refusal(try_):
            """What the merge job said of the try, in full: its comment on the pull request names the head."""
            self.until(
                'spec %d was not graded' % try_,
                lambda: try_ in self.bad_specs and self.gate(self.bad_specs[try_]) == 'failure',
            )
            head = self.bad_specs[try_][:12]
            number = self.job.prs_for_branch(branch)[-1]['number']
            return ' '.join(c['body'] for c in self.job.comments(number) if 'grader failed on %s' % head in c['body'])

        check(
            'list it under "stubs"' in refusal(1),
            'a test against a class that is not there, with no stub, was not refused for that',
        )
        said = refusal(2)
        check(
            '"Settlemnt"' in said and 'the nearest is "Settlement"' in said,
            'the name that is not on main was not refused with the nearest: %s' % said[:300],
        )
        self.until('the spec writer was not asked a third time', lambda: 3 in self.bad_specs)

    def the_spec_is_checked_reviewed_and_lands(self):
        spec = 'task/%d.s' % self.card
        self.until(
            'the spec was not checked and reviewed',
            lambda: self.ran('spec_checker', spec) and self.ran('spec_reviewer', spec),
        )
        self.until('the spec did not land', lambda: '%d.s' % self.card in self.landed())
        self.refresh()

    def a_scala_change_runs_the_sbt_gate_and_not_the_web_gate_and_the_full_run_runs_every_gate(self):
        from sfk import fullrun

        build = self.build_of(self.card)
        merged = [m for m in self.job.merges if m[0] == build['number']]
        check(merged, 'the build was not merged by the factory')
        head = git_(self.root, 'rev-parse', 'origin/main')
        files = git_(self.root, 'diff', '--name-only', head + '^', head).split()
        check(set(files) >= {SETTLEMENT, 'src/main/scala/ledger/Reopen.scala'}, 'the landing holds %s' % files)
        names = [g['name'] for g in gateprofile.touched_gates(self.cfg, self.root, files, head + '^')]
        check(names == ['sbt'], 'a change to Scala ran the gates %s, not the sbt gate alone' % names)
        check(fullrun.needed(self.cfg), 'with two gates a grade runs what it reaches, so the full run must be in force')
        self.until(
            'the full run never ran on main', lambda: bool(fullrun.state(self.gh, self.cfg, self.root).get('passed_at'))
        )
        every = [g['name'] for g in gateprofile.gates_of(self.cfg)]
        check(every == ['sbt', 'npm-web'], 'the project has the gates %s' % every)

    def main(self):
        git_(self.root, 'fetch', '-q', 'origin')
        return git_(self.root, 'rev-parse', 'origin/main')

    def a_gate_whose_command_never_runs_the_code_is_named_unproven(self):
        from sfk import gates

        mine = [dict(g) for g in self.cfg['gates']]
        mine[1]['cmd'] = 'true'  # the web gate's command runs nothing of the web code
        said = gates.prove_gate(self.root, dict(self.cfg, gates=mine, test_cmd='true'), out=lambda *_: None)
        check(len(said) == 1 and 'npm-web' in said[0], 'the gate that proves nothing was not named alone: %s' % said)
        check('on purpose' in said[0], 'what was done to prove it is not said: %s' % said[0])
        broken = git_(self.root, 'status', '--short')
        check(broken == '', 'the proof left the project changed: %s' % broken)

    def the_owner_adds_the_jvm_pack_and_the_page_shows_its_commands_and_that_its_server_came_up(self):
        from teampack import packcmd

        card, number = packcmd.add(self.root, self.cfg, self.gh, 'jvm-sbt', out=lambda *_: None)
        self.pack_card, self.pack_pr = card, self.job.pr(number)
        changed = git_(self.root, 'diff', '--name-only', 'main', self.pack_pr['head']['sha']).split()
        check(
            changed and all(f.startswith('.factory/packs/jvm-sbt/') for f in changed),
            'the pack change holds %s' % changed,
        )
        head = self.pack_pr['head']['sha']
        self.until('the page did not offer the pack change', lambda: self.page_has(version=head))
        offer = self.offer('the pack change', version=head)
        check(
            'have not been run yet' in offer['sentence'],
            'the page does not say the commands have not run: %s' % offer['sentence'][:200],
        )
        shown = json.dumps(offer.get('screen') or offer)
        check(
            'docker run' in shown and 'pg_isready' in shown and 'docker stop' in shown,
            'the commands are not shown in full',
        )
        check(
            self.gate(head) != 'failure',
            'the pack change failed its grade: %s' % self.job.status_of(head, 'factory/grader'),
        )
        check(
            'jvm-sbt' not in self.show('main', '.factory/packs/jvm-sbt/pack.json'),
            'the pack landed before the owner approved',
        )
        self.pack_offer = offer
        check(not (self.containers / 'log').exists(), 'a command of the pack ran before the owner approved')

    def the_owner_approves_the_pack_and_it_lands_on_main(self):
        card = self.pack_card
        self.record(self.pack_offer, 'approve', '2030-01-01T11:00:00Z')
        self.until('the pack did not land', lambda: '%d.l' % card in self.landed())
        self.refresh()
        check(self.show('main', '.factory/packs/jvm-sbt/pack.json'), 'the pack is not on main')
        log = (self.containers / 'log').read_text().splitlines()
        ran = [x.split()[0] for x in log]
        check(
            {'run', 'exec'} <= set(ran) and ran[-1] == 'stop',  # (the first check may come before `run` is logged)
            'the landing did not start, check and stop the server: %s' % ran,
        )
        left = [p.name for p in self.containers.iterdir() if p.name != 'log']
        check(not left, 'a server was left running after the landing: %s' % left)

    def a_release_waits_for_the_full_run_and_a_failing_web_gate_stops_it_with_its_reason_on_the_page(self):
        from sfk import approvals, fullrun, release

        main = self.main()
        AT_RELEASE.write_text('')
        release.pass_once(self.job, self.cfg, self.root, records=[], out=lambda *_: None)  # staged, before the full run
        check(main in self.staged.read_text(), 'the newest main version was not staged')
        check(not fullrun.passed_on(self.job, self.cfg, self.root, main), 'the full run had passed before it ran')
        check(not release.offers(self.job, self.cfg, self.root), 'a release is offered before the full run passed')
        rec = {
            'version': main,
            'value': 'promote',
            'item': approvals.item('release', main[:12], release.rollbacks(self.job, main, self.cfg)),
        }
        for scope in ('all', 'affected'):  # turning the scope to `affected` does not skip it
            try:
                release.promote(self.job, dict(self.cfg, accept_scope=scope), self.root, rec, out=lambda *_: None)
            except release.Refused as e:
                check('full run' in str(e), 'the release was refused for another reason: %s' % e)
            else:
                raise Failed('a release went out before the full run passed (accept_scope %s)' % scope)
        WEB_DOWN.write_text('')  # the web service goes down: the web gate fails, and nothing can be released
        self.cycle()
        self.refresh()
        why = (self.job.status_of(main, 'factory/main') or {}).get('description', '')
        check('npm-web' in why, 'main does not say which gate failed: %s' % why)
        first = ' '.join(self.page_data()['first'])
        check('failing its own tests' in first, 'the page does not say main is failing: %s' % first)
        check(not self.page_has(version=main), 'the page offers a release of a version that fails its gate')
        check(not self.produced.exists(), 'production moved while the web gate failed')
        WEB_DOWN.unlink()  # the service is back: the next pass runs the full run, and only then is it offered
        self.until('the full run did not pass', lambda: fullrun.passed_on(self.job, self.cfg, self.root, main))
        self.until('the release was not offered', lambda: self.page_has(version=main))

    STEPS = [
        (HalfBuilt.install_leaves_the_instruction_file_the_old_skills_and_the_checks_alone, ''),
        (set_up_finds_two_gates_and_proves_each_by_a_planted_fault, ''),
        (HalfBuilt.the_owner_merges_the_settings_pull_request_and_main_stays_green, ''),
        (a_gate_whose_command_never_runs_the_code_is_named_unproven, ''),
        (HalfBuilt.adopt_writes_the_project_facts_and_proposes_what_it_measured_through_a_pull_request, ''),
        (HalfBuilt.the_owner_merges_the_adoption_settings_and_main_stays_green, ''),
        (HalfBuilt.the_cut_over_starts_and_stops_at_the_step_the_owner_must_do, ''),
        (HalfBuilt.the_owner_takes_the_old_checks_out_of_the_protection_and_the_cut_over_goes_on, ''),
        (HalfBuilt.the_cut_over_opens_the_settings_change_that_makes_the_factory_the_lander, ''),
        (HalfBuilt.the_owner_merges_the_settings_change_the_cut_over_opened, ''),
        (HalfBuilt.the_owner_protects_main_with_the_command_and_the_cut_over_ends, ''),
        (HalfBuilt.the_owner_approves_the_settings_change_the_cut_over_opened_and_the_factory_lands_it, ''),
        (the_owner_gives_the_project_a_staging_command_by_a_settings_change_and_the_factory_lands_it, ''),
        (a_settings_change_that_turns_enforcement_off_is_shown_as_such_and_held_by_the_owner, ''),
        (a_settings_file_that_fails_the_rule_check_is_refused_whatever_the_owner_approves, ''),
        (a_functional_specification_is_given_ids_and_traced_to_the_code_and_the_plan_check_is_clean, ''),
        (a_trace_that_quotes_a_line_the_file_does_not_hold_is_refused, ''),
        (HalfBuilt.plan_open_makes_one_pull_request_and_touches_no_document_of_the_project, ''),
        (HalfBuilt.the_plan_checker_reads_it_and_the_owner_approves_it_on_the_page, ''),
        (HalfBuilt.the_factory_lands_the_plan_while_the_old_process_lands_everything_else, ''),
        (the_queue_opens_the_card_for_the_functional_requirements_task, ''),
        (a_spec_with_no_stub_and_a_spec_naming_code_that_is_not_there_are_each_refused, ''),
        (the_spec_is_checked_reviewed_and_lands, ''),
        (HalfBuilt.the_build_is_built_gated_and_checked, ''),
        (HalfBuilt.the_owner_approves_the_build_on_the_page, ''),
        (HalfBuilt.the_factory_lands_the_approved_change_and_the_projects_checks_stay_green, ''),
        (a_scala_change_runs_the_sbt_gate_and_not_the_web_gate_and_the_full_run_runs_every_gate, ''),
        (the_owner_adds_the_jvm_pack_and_the_page_shows_its_commands_and_that_its_server_came_up, ''),
        (the_owner_approves_the_pack_and_it_lands_on_main, ''),
        (a_release_waits_for_the_full_run_and_a_failing_web_gate_stops_it_with_its_reason_on_the_page, ''),
        (a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused, ''),
    ]


def __getattr__(name):
    raise AttributeError(name)
