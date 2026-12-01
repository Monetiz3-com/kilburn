"""W16 AD3: every file the factory writes goes through the project's formatter: the pointer lines of a plan change
and the lessons proposals too. The formatter here appends a marker line, so a file it did not touch shows."""

import copy
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from lessons import propose as learn
from test_page import commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import plan

MARK = '<!-- formatted -->'


def formatter(ok=True):
    script = Path(tempfile.mkdtemp()) / 'fmt.sh'
    script.write_text('#!/bin/sh\n%s\n' % ('for f in "$@"; do echo "%s" >> "$f"; done' % MARK if ok else 'exit 1'))
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script)


class PointerLines(unittest.TestCase):
    def project(self, fmt):
        self.tmp, self.root = repo_with_origin()
        write(self.root, {'README.md': '# Reports\n\nStatus: nothing yet.\n'})
        commit_all(self.root, 'start')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.cfg = copy.deepcopy(CFG, memo={})
        self.cfg.update(main='main', project='existing', page_issue=7, status_docs=['README.md'], format_cmd=fmt)
        self.gh = FakeGitHub()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})

    def test_the_pointer_line_goes_through_the_formatter(self):
        self.project(formatter())
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        git_(self.root, 'fetch', '-q', 'origin')
        text = git_(self.root, 'show', 'origin/task/1.p:README.md')
        self.assertTrue(text.startswith(plan.POINTER), text)
        self.assertIn(MARK, text)

    def test_a_formatter_that_fails_on_the_file_never_stops_the_change_and_the_file_is_written_as_it_is(self):
        self.project(formatter(ok=False))
        said = []
        with mock.patch('builtins.print', lambda *a, **k: said.append(' '.join(map(str, a)))):
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertTrue(any('did not handle README.md' in x for x in said), said)
        self.assertEqual(len(self.gh.created_prs), 1)
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertTrue(git_(self.root, 'show', 'origin/task/1.p:README.md').startswith(plan.POINTER))


class LessonsProposals(unittest.TestCase):
    def propose(self, fmt):
        import copy as _copy

        tmp, root = repo_with_origin()
        cfg = _copy.deepcopy(CFG)
        cfg['format_cmd'] = fmt
        gh = FakeGitHub()
        commit(root, '.factory/lessons.md', '# Lessons\n\n## Spec\n\n## Build\n\n## Review\n', 1_800_000_000)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        for card in (1, 2):  # the same miss on two different cards makes a line
            pr = gh.open_pr(card)
            gh.comments_.setdefault(pr['number'], [])
            gh.say(pr['number'], gh.me, 'Factory merge job refused %s: the tests failed' % ('c' * 12))
        n = learn.open_proposal(root, cfg, gh, out=lambda x: None)
        self.assertTrue(n, 'a proposal was opened')
        git_(root, 'fetch', '-q', 'origin')
        return git_(root, 'show', 'origin/%s:.factory/lessons.md' % gh.created_prs[0]['head'])

    def test_the_proposed_lessons_file_goes_through_the_formatter(self):
        self.assertIn(MARK, self.propose(formatter()))

    def test_a_formatter_that_fails_on_it_never_stops_the_proposal(self):
        self.assertNotIn(MARK, self.propose(formatter(ok=False)))


class TheSettingsFile(unittest.TestCase):
    """The settings file is formatted too (the formatter here re-indents JSON with four spaces; a file it did not
    touch keeps set-up's two)."""

    def test_the_settings_file_in_the_pull_request_is_what_the_formatter_leaves(self):
        import json

        from onboarding import wizard
        from test_wizard import NINE, NineQuestions

        s = NineQuestions('run_')
        s.setUp()
        script = Path(tempfile.mkdtemp()) / 'fmt.py'
        script.write_text(
            'import json, sys\nfor p in sys.argv[1:]:\n'
            '    if p.endswith(".json"):\n'
            '        d = json.load(open(p))\n'
            '        open(p, "w").write(json.dumps(d, indent=4, sort_keys=True) + "\\n")\n'
        )
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        wizard.run(
            s.root,
            out=lambda *_: None,
            answers=dict(NINE, project='new', checks_on='computer', publish='y', format_cmd='python3 %s' % script),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        saved = builder.pushed[builder.created_prs[0]['head']]['.factory/config.json']
        self.assertIn('\n    "', saved)
        self.assertNotIn('\n  "', saved)
        json.loads(saved)


if __name__ == '__main__':
    unittest.main()
