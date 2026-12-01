"""`factory model`: each job's level in words, the probe's answers, and `set` that prepares and changes nothing. The
settings of a job can name a level only from the three; `jobs` is read from main, so a change of it by a pull request
does not take effect."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from modelchoice import command, probe

from fake import CFG
from sfk import common, mergejob

BASE = common.merge(common.DEFAULTS, copy.deepcopy(CFG))


def jobs(**tier):
    c = copy.deepcopy(BASE)
    for job, level in tier.items():
        c['jobs'][job]['tier'] = level
    return c


def said(words, cfg, root):
    out = []
    code = command.show(words, root, cfg, out.append)
    return code, '\n'.join(out)


class ModelCommand(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def probed(self, tool, **answers):
        path = Path(self.root, probe.FILE)
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'tools': {tool: answers}}))

    def test_no_level_says_the_tools_own_model_runs(self):
        code, text = said([], jobs(), self.root)
        self.assertEqual(code, 0)
        self.assertIn("no level set: the tool's own model", text)

    def test_a_level_not_asked_says_so_and_a_refused_one_says_what_the_tool_answered(self):
        tool = command.tool_of(BASE, BASE['jobs']['builder'])
        self.assertIn('not asked yet: run `factory model probe`', said([], jobs(builder='standard'), self.root)[1])
        self.probed(tool, standard={'answer': 'not on this plan', 'model': 'x', 'day': '2026-11-27'})
        text = said([], jobs(builder='standard'), self.root)[1]
        self.assertIn("asked: 'not on this plan'", text)
        self.assertIn("so the tool's own model is used", text)

    def test_a_working_level_is_shown_with_the_name_the_tool_answered_for(self):
        tool = command.tool_of(BASE, BASE['jobs']['builder'])
        self.probed(tool, standard={'answer': 'works', 'model': 'the-answered-name', 'day': '2026-11-27'})
        self.assertIn('level standard = the-answered-name', said([], jobs(builder='standard'), self.root)[1])

    def test_set_prepares_the_change_and_changes_nothing(self):
        cfg = jobs()
        before = json.dumps(cfg, sort_keys=True)
        code, text = said(['set', 'builder', 'strongest'], cfg, self.root)
        self.assertEqual(code, 0)
        self.assertIn('"jobs": {"builder": {"tier": "strongest"}}', text)
        self.assertIn('Nothing has changed', text)
        self.assertEqual(json.dumps(cfg, sort_keys=True), before)
        self.assertFalse(Path(self.root, probe.FILE).exists())

    def test_words_it_does_not_know_are_refused(self):
        for words in (['set', 'builder', 'huge'], ['set', 'nobody', 'quick'], ['go'], ['set']):
            self.assertEqual(said(words, jobs(), self.root)[0], 2, words)

    def test_jobs_are_a_rule_read_from_main_so_a_pull_request_cannot_raise_its_own_level(self):
        self.assertIn('jobs', mergejob.RULE_KEYS)


if __name__ == '__main__':
    unittest.main()
