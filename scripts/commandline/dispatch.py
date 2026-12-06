"""What each command does once the core has decided it may go on: the parsed arguments mapped to the calls that carry
them out, and the lines printed. Nothing here decides whether a command is allowed. The core's `main` refuses first (a
command the owner alone may run, settings that cannot be used, a repository that is not set) and passes the account
choices in (`ready`, `runner_gh`, `merge_gh`); an exit code is whatever its branch returns."""

import collections
import json
import sys
from importlib import import_module
from pathlib import Path

import secretshapes
from adoption import adopt, cutover
from chatstart import handoff, namefold, planconvert
from hostos import procs
from hostos import refusal as host_refusal
from kitkeeping import flowtable, fragments, publishcheck
from lessons import propose as learn
from maintainers import ceilings, demo
from monitoring import review
from onboarding import choose, install, setup, steady, wizard
from reporting import health, pagerender, report_wave, slotlines, summary
from teampack import brief, packcmd

from commandline.parser import PACKAGES
from sfk import (
    adapters,
    approvals,
    halts,
    hidden,
    leaks,
    machine,
    mergejob,
    page,
    plan,
    queue,
    records,
    runner,
    tasks,
)
from sfk.common import FactoryError, config_path, git, merge_halted
from sfk.github import GitHub


def early(a, root):
    """The commands that need no settings: their exit code, or None when `a.cmd` is not one of them."""
    if a.cmd in ('run', 'machine') and (why := host_refusal.agents_refused()):  # first, before any settings are read
        raise FactoryError(why)
    if a.cmd == 'demo':
        return demo.run()
    if a.cmd == 'init':
        setup.init(root, a.apply, a.labels)
        return 0
    if a.cmd == 'flow-table':
        if a.write:
            flowtable.write(root, run=not a.no_run)
            return 0
        if a.check:
            return 1 if flowtable.check(root, run=not a.no_run) else 0
        print(flowtable.flow_table(root))
        return 0
    if a.cmd == 'publish-check':
        return 1 if publishcheck.run(root, terms_from=a.terms_from, public=a.public) else 0
    if a.cmd == 'ceilings':
        return ceilings.run(root, a.ref, a.write, a.check)
    if a.cmd == 'setup':
        kept, wizard.WRITING['on'] = False, False
        try:  # the answers file is read inside the try that ends by saying what became of it, deleted or left
            answers = None
            if a.answers:
                try:
                    answers = json.loads(Path(a.answers).read_text(encoding='utf-8'))
                except (OSError, ValueError) as e:
                    raise FactoryError('setup: cannot read answers %s: %s' % (a.answers, e)) from None
                if not isinstance(answers, dict):
                    raise FactoryError('setup: answers must be a JSON object')
            return 1 if wizard.run(root, answers=answers, file=True) else 0
        except FactoryError:
            kept = not wizard.WRITING['on']  # refused before it wrote anything: the file stays, one answer to correct
            raise
        finally:
            a.answers and (secretshapes.answers_left(a.answers, kept), kept or handoff.forget_draft(root))
    if a.cmd == 'scan':
        unread = []
        try:
            found = leaks.scan_paths(
                a.paths, root, progress=print, resume=a.resume, tree=True, unread=unread, owner=True
            )
            stopped = ''
        except leaks.ScanStopped as e:  # what it had is still said
            found, stopped = e.found, 'scan: %s\n' % e
        ranked = sorted(found.items(), key=lambda kv: ('secret' not in {k for k, _ in kv[1]}, kv[0]))
        if len(found) > 20:  # a long list: how many of each kind first, then the files with secrets, then the rest
            kinds = collections.Counter(k for hits in found.values() for k, _ in hits)
            print('scan: hits by kind: %s' % ', '.join('%s %d' % kv for kv in sorted(kinds.items())))
        sums, shown = namefold.condense(found, leaks.listed_terms(root))  # the machine's own names: one line each
        print(*sums, sep='\n') if sums else None
        ranked = [kv for kv in ranked if kv[0] in shown]
        for f, _ in ranked[:200]:
            print('%s: %s' % (f, ', '.join(leaks.redact(h) for h in shown[f])))
        if len(ranked) > 200:
            print('scan: %d more file(s) with hits are not listed (secrets come first)' % (len(ranked) - 200))
        print(
            stopped
            + 'scan: %d file(s) with hits%s'
            % (
                len(found),
                ' in what could be read; %d paths were not scanned (named above)' % len(unread) if unread else '',
            ),
            flush=True,
        )
        old = leaks.scan_history(root, a.history, progress=print) if a.history and not stopped else ([], 0, '')
        for sha, kind, value in old[0]:
            print('history: %s: %s' % (sha, leaks.redact((kind, value))))
        if a.history:
            print('history: %d commit(s) read, %d hit(s)%s' % (old[1], len(old[0]), '; ' + old[2] if old[2] else ''))
        return leaks.verdict(found, old[0], stopped or old[2], unread)
    if a.cmd == 'scan-diff':
        status, hits = leaks.scan_diff(a.base, a.head, root, owner=True)
        for h in hits:
            print(leaks.redact(h))
        print('scan-diff: %s, %d hit(s)' % (status, len(hits)))
        return 1 if hits else 0
    return None


def run(a, root, cfg, ready, runner_gh, merge_gh):
    """The command's exit code, or None when `a.cmd` has no branch here."""
    if a.cmd == 'protect':
        setup.protect(
            ready(cfg), a.apply, root=root, replace=a.replace_existing, knowing=a.keep_blocking, as_json=a.json
        )
        return 0
    if a.cmd == 'release-card':
        print(runner.release(runner_gh(ready(cfg)), cfg, a.issue, a.choice, runner.manifest_reader(root, cfg)))
        return 0
    if a.cmd in ('run', 'machine') and (said := runner.ci_refused()):
        raise FactoryError(said)
    if a.cmd == 'run':
        if hasattr(sys.stdout, 'reconfigure'):  # as the machine's: each line reaches a pipe when the runner says it
            sys.stdout.reconfigure(line_buffering=True)
        runner.loop(runner_gh(ready(cfg)), cfg, root, interval=cfg['runner_interval_seconds'], once=a.once, card=a.card)
        return 0
    rec = records.Records(records.records_dir(cfg, root))
    if a.cmd == 'review-run':
        records.verify_or_raise(rec)
        flags = review.replay(rec, a.id, cfg)
        for f in flags:
            print('FLAG %s %s: %s' % (f['rule'], f['source'], f['excerpt']))
        print('review-run %s: %d record(s), %d flag(s)' % (a.id, len(rec.entries(run=a.id)), len(flags)))
        return 1 if flags else 0
    if a.cmd == 'status':
        why = runner.halted(root)
        if why:
            print('HALTED: %s (an owner runs `factory resume`)' % why)
        with steady.working('status', 'reading the cards and the page (still going)', root):
            health.status(runner_gh(ready(cfg)), cfg, root=root)
            for line in slotlines.report(cfg, root):
                print(line)
        return 0
    if a.cmd == 'machine':  # the machine starts test servers around a grade: a stop ends them, as the runner's does
        if hasattr(sys.stdout, 'reconfigure'):  # a line reaches a pipe when it is said, not when the buffer fills
            sys.stdout.reconfigure(line_buffering=True)
        with adapters.guard():
            if a.loop:
                machine.loop(merge_gh(cfg, False), cfg, root)
            else:
                for line in mergejob.machine_once(merge_gh(cfg, False), cfg, root):
                    print(line)
        return 0
    if a.cmd == 'report':
        report_wave.run(root, cfg, runner_gh(ready(cfg)), a.wave, records.Records(records.records_dir(cfg, root)))
        return 0
    if a.cmd == 'approve-local':
        name = approvals.write_local(cfg, root, a.item, a.version, a.value, a.who)
        print(
            'Recorded: your "%s" on %s, as the record %s. It counts from the next pass of the factory, and the page '
            'then shows it.' % (a.value, a.item, name)
        )
        return 0
    if a.cmd == 'cutover':
        if a.back:
            cutover.back(
                runner_gh(ready(cfg)), cfg, root, builder=GitHub(cfg['repo'], cfg['tokens'].get('builder', ''))
            )
            return 0
        if a.none:
            cutover.say_none(runner_gh(ready(cfg)), cfg, root, a.none)
            return 0
        builder = GitHub(cfg['repo'], cfg['tokens'].get('builder', ''))
        cutover.run(runner_gh(ready(cfg)), cfg, root, a.step, builder=builder, through=True)
        return 0
    if a.cmd == 'choose':
        return choose.run(root, cfg, GitHub(cfg['repo'], cfg['tokens'].get('builder', '')), a.place)
    if a.cmd == 'adopt':
        with (
            adapters.guard(also=(procs.HANGUP,)),  # its gate runs start servers: a stop ends them and its commands
            steady.working('adopt', 'reading the project and its history (still going)', root),
        ):
            adopt.run(root, cfg, runner_gh(ready(cfg)), builder=GitHub(cfg['repo'], cfg['tokens'].get('builder', '')))
        return 0
    if a.cmd == 'learn':
        learn.run(root, cfg, runner_gh(ready(cfg)), to=a.out)
        return 0
    if a.cmd == 'summary':
        summary.run(root, cfg, runner_gh(ready(cfg)))
        return 0
    if a.cmd == 'install':
        install.install(
            root, cfg, a.tool, a.force, take_over=a.take_over, set_up=config_path().is_file() or a.before_set_up
        )
        return 0
    if a.cmd == 'hidden':
        hidden.make_folder(root, cfg) if a.action == 'init' else hidden.sync(root, cfg, a.source)
        return 0
    if a.cmd == 'plan':
        if a.action == 'brief':
            print('\n'.join(brief.build(root, cfg, a.requirements)))
            return 0
        if a.action == 'ids':
            planconvert.ids(root, cfg, (a.requirements or [None])[0], a.yes)
            return 0
        if a.action != 'check':
            plan.open_change(root, cfg, runner_gh(ready(cfg)), 'plan' if a.action == 'open' else 'lessons')
            return 0
        return 1 if plan.run(root, cfg, contract=True) else 0
    if a.cmd == 'pack':
        gh = runner_gh(ready(cfg)) if a.action in ('add', 'open') else None
        return 1 if packcmd.run(root, cfg, a.action, a.name, gh) else 0
    if a.cmd == 'change':
        plan.impact(root, cfg, runner_gh(ready(cfg)))
        return 0
    if a.cmd == 'queue':
        queue.run(root, cfg, runner_gh(ready(cfg)))
        return 0
    if a.cmd == 'page':
        if a.out:
            names = pagerender.write_files(root, cfg, runner_gh(ready(cfg)), a.out)
            print('page: wrote %s' % ', '.join(names) if names else 'page: unchanged')
            return 0
        page.post(root, cfg, runner_gh(ready(cfg)))
        return 0
    if a.cmd == 'health':
        gh = runner_gh(cfg) if '/' in str(cfg.get('repo', '')) else None
        r = health.readings(root, cfg['main'], gh, cfg)
        if a.post:
            page.post(root, cfg, gh, readings=r)
        else:
            print(json.dumps(r, indent=2))
        return 0 if r['ok'] else 1
    if a.cmd == 'task-lint':
        return 1 if tasks.lint(root, a.dirs, cfg=cfg) else 0
    if a.cmd == 'merge-job':
        if not a.clear:
            raise FactoryError(
                'the merge-job loop is gone: `factory machine --loop` lands changes; `--clear` lifts a halt'
            )
        why = merge_halted(root)
        if not halts.lift(runner_gh(cfg), cfg, root, 'lander'):
            print('GitHub could not be read, so its mark of the halt stands and the halt comes back at the next tick')
        print('merge-job: %s' % ('cleared: ' + why if why else 'was not halted'))
        return 0
    if a.cmd == 'takeover':
        halts.take_over(runner_gh(ready(cfg)), cfg, root)
        print('takeover: the runner mark is free; a runner started now holds the project, and the old one stops')
        return 0
    if a.cmd == 'prd-table':
        git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2))
        table = tasks.prd_table(root, 'refs/remotes/origin/' + cfg['main'])
        if a.check:
            if tasks.check_table(Path(a.check).read_text(encoding='utf-8'), table):
                print('prd-table: %s matches main' % a.check)
                return 0
            print('prd-table: %s does not match main; the table from main is:\n%s' % (a.check, table))
            return 1
        print(table, end='')
        return 0
    if a.cmd == 'fragments':
        if a.action == 'table':
            if not a.dir:
                raise FactoryError('fragments table needs a folder')
            print(fragments.table(root, a.dir), end='')
            return 0
        if a.action == 'render':
            fragments.render(root, cfg)
            return 0
        bad = fragments.check(root, cfg, a.base or 'refs/remotes/origin/' + cfg['main'], a.head)
        for b in bad:
            print('PROBLEM ' + b)
        print('fragments: %s' % ('refused' if bad else 'ok, no shared file edited'))
        return 1 if bad else 0
    if a.cmd == 'deploy-check':
        gh = runner_gh(cfg) if '/' in str(cfg.get('repo', '')) else None
        sha = mergejob.deploy_check(gh, root, cfg['main'], a.sha)
        print('deploy-check: %s is on protected %s' % (sha[:12], cfg['main']))
        return 0
    for package in PACKAGES:  # a command a package carries: its run says None for another's
        done = import_module(package + '.command').run(a, root, cfg, ready, runner_gh, merge_gh)
        if done is not None:
            return done
    return None
