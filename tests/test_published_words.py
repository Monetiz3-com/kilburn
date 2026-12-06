"""A published document says things in words: no build ticket id (FK-123, S-P20, W18-57 style) in the README, the
change log, the threat model, the security policy or docs/*.md. The history and the programme's own records
(docs/history, docs/program), the plan rows (docs/plan) and the change notes (changes/) are the places those ids
belong: each is the build's own record, and a note already on main may not be edited."""

import ast
import io
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import released
from chatstart import releasewords
from kitkeeping.publishcheck import size_paragraphs as paragraphs_giving_the_size  # one rule, two users

KIT = Path(__file__).resolve().parent.parent
TICKET = releasewords.TICKET  # one pattern for this test and for the publishing check that refuses them


class NoTicketIdInAPublishedDocument(unittest.TestCase):
    def test_no_published_document_names_a_build_ticket(self):
        # CHANGELOG.md is not here: only a release change may edit it (`factory fragments check` refuses any other),
        # so its old ticket ids are taken out by the release change that makes the first public version.
        docs = [KIT / n for n in ('README.md', 'THREAT_MODEL.md', 'SECURITY.md', 'CONTRIBUTING.md')] + sorted(
            (KIT / 'docs').glob('*.md')
        )
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for p in docs
            if p.exists()
            for n, line in enumerate(p.read_text().splitlines(), 1)
            for m in TICKET.finditer(line)
        ]
        self.assertEqual(found, [])

    def test_the_pattern_names_every_style_of_the_builds_ids(self):
        for text in (
            'FK-413',
            'FS-15',
            'FS-44b',
            'S-P20',
            'G3-12',
            'W18-57',
            'W21-P2',
            'W19-M6b',
            'X10-R1',
            'R2-30',
            'A-5',
            'B-3',
            'C-9',
        ):
            self.assertTrue(TICKET.search('see (%s) here' % text), text)
        for text in ('R-1', 'A-', 'AKIA-123', 'W21', 'T4', 'RT-01'):  # the kit's own words and shapes are not ids
            self.assertIsNone(TICKET.search('see (%s) here' % text), text)

    def test_no_comment_or_docstring_of_the_code_its_tests_or_its_examples_names_one(self):
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for d in ('tests', 'scripts', 'skills', 'cloud', 'templates', 'examples')
            for p in sorted((KIT / d).rglob('*.py'))
            if p.name != Path(__file__).name and '__pycache__' not in p.parts
            for n, text in words_of_the_code(p)
            for m in TICKET.finditer(text)
        ]
        self.assertEqual(found, [])

    def test_no_text_file_shipped_beside_the_code_names_one(self):
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for d in ('scripts', 'skills', 'cloud', 'templates', 'examples')
            for p in sorted((KIT / d).rglob('*'))
            if p.is_file() and p.suffix in ('.md', '.txt', '.json') and '__pycache__' not in p.parts
            for n, line in enumerate(p.read_text().splitlines(), 1)
            for m in TICKET.finditer(line)
        ]
        self.assertEqual(found, [])


class TheChangeLogIsCleanedAtTheReleaseThatMakesTheFirstPublicVersion(unittest.TestCase):
    """CHANGELOG.md is edited only by a release, so its ticket ids go at 0.9.0: docs/PUBLISHING.md says so, and the
    cleaned text waits in docs/program/CHANGELOG-for-0.9.0.md."""

    def test_the_publishing_steps_name_the_cleaning_and_the_cleaned_text_is_clean_and_current(self):
        steps = ' '.join((KIT / 'docs' / 'PUBLISHING.md').read_text().split())
        for needle in ('take every build ticket id and build phrase out of `CHANGELOG.md`', 'CHANGELOG-for-0.9.0.md'):
            self.assertIn(needle, steps)
        learnings = (KIT / 'docs' / 'LEARNINGS.md').read_text()  # edited by a release only: the words wait in the step
        for old, new in releasewords.LEARNINGS:
            self.assertIn(old, learnings + steps)  # still in the page, or already replaced by the release
            self.assertIn('"%s" with "%s"' % (old, new), steps)
        cleaned = (KIT / 'docs' / 'program' / 'CHANGELOG-for-0.9.0.md').read_text()
        self.assertEqual(TICKET.findall(cleaned), [])
        for phrase in releasewords.BUILD_PHRASES:
            self.assertNotIn(phrase, cleaned)
        heads = lambda text: re.findall(r'(?m)^## \[.*$', text)  # noqa: E731
        log = (KIT / 'CHANGELOG.md').read_text()
        self.assertTrue(
            released.changelog_is_cleaned_and_current(heads(cleaned), heads(log)), 'a new release: clean it again'
        )
        self.assertEqual(len(re.findall(r'(?m)^## \[Unreleased\]', cleaned)), 1)  # the text the release copies
        if re.search(r'(?m)^## \[0\.9\.0\]', log):  # a released tree: `[Unreleased]` once, nothing of the build in it
            self.assertEqual(len(re.findall(r'(?m)^## \[Unreleased\]', log)), 1)
            self.assertEqual(TICKET.findall(log), [])
            self.assertEqual([x for x in releasewords.BUILD_PHRASES if x in log], [])
            self.assertEqual([old for old, _ in releasewords.LEARNINGS if old in learnings], [])


BUILD_PEOPLE = re.compile(r'\b(?:builder|reviewer|writer) \d|\bbuilders? [A-C]\b|\bcoordinator\b|\bauditor\b', re.I)


def words_of_the_code(path):
    """[(line, text)] of every comment and every docstring in a Python file."""
    src = path.read_text()
    out = [
        (t.start[0], t.string)
        for t in tokenize.generate_tokens(io.StringIO(src).readline)
        if t.type == tokenize.COMMENT
    ]
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                out.append((node.body[0].lineno, doc))
    return out


BUILD_STAGES = re.compile(r'\b(?:in|of|by|from|after) (?:the )?wave \d+|\bwave \d+ of the build|\bround \d+\b', re.I)


MACHINE_MARKS = ('<!-- flow-table -->', '<!-- /flow-table -->')  # docs/FLOW.md: the table `factory flow-table` writes
CODE = re.compile(r'(?s)```.*?```|`[^`\n]*`')


def html_comments(text):
    """[(line, the comment)] outside code blocks and code spans: what a reader of the page never sees."""
    out = []
    for m in re.finditer(r'<!--.*?-->', CODE.sub(lambda c: re.sub(r'[^\n]', ' ', c.group(0)), text), re.S):
        if m.group(0) not in MACHINE_MARKS:
            out.append((text.count('\n', 0, m.start()) + 1, m.group(0)[:60]))
    return out


class NoHtmlCommentIsShippedInAPublishedDocument(unittest.TestCase):
    """A comment in a document's source is read by no one who reads the page, and ships all the same. The README, the
    threat model, the security policy, the contribution guide and docs/*.md hold none (the two marks of the table the
    flow command writes, and a comment written in a code span or a code block as an example, are not comments)."""

    def test_no_published_document_holds_one(self):
        docs = [KIT / n for n in ('README.md', 'THREAT_MODEL.md', 'SECURITY.md', 'CONTRIBUTING.md')]
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, c)
            for p in docs + sorted((KIT / 'docs').glob('*.md'))
            if p.exists()
            for n, c in html_comments(p.read_text())
        ]
        self.assertEqual(found, [])

    def test_the_rule_sees_a_comment_and_leaves_examples_and_the_flow_marks(self):
        self.assertEqual(html_comments('a\n<!-- gap: x -->\nb'), [(2, '<!-- gap: x -->')])
        self.assertEqual(html_comments('text <!-- inline --> more'), [(1, '<!-- inline -->')])
        self.assertEqual(html_comments('multi <!-- a\nb --> end')[0][0], 1)
        self.assertEqual(html_comments('`<!-- in a code span -->` and\n```\n<!-- in a block -->\n```\n'), [])
        self.assertEqual(html_comments('<!-- flow-table -->\nrows\n<!-- /flow-table -->'), [])


class NoSizeOfThePrivateProjectIsGiven(unittest.TestCase):
    """The code map was measured on a private project, and no published file says how large it is: a paragraph that
    names a private project does not also give a size in millions, in that sentence or the next. The kit's own design
    targets and the sizes of the repositories the tests generate are not that project and do not name it."""

    def test_no_paragraph_names_the_private_project_and_a_size_in_millions(self):
        files = [p for p in (KIT / 'README.md', KIT / 'CONTRIBUTING.md') if p.exists()]
        files += sorted((KIT / 'docs').glob('*.md')) + sorted((KIT / 'docs' / 'program').glob('*.md'))
        files += sorted((KIT / 'scripts').rglob('*.md'))
        found = ['%s: %s' % (p.relative_to(KIT), s) for p in files for s in paragraphs_giving_the_size(p.read_text())]
        self.assertEqual(found, [])

    def test_the_rule_sees_the_size_in_the_same_sentence_and_in_the_next(self):
        for text in (
            'It was measured twice on a private project of about 9 million lines of code.',
            'The reader was measured on a private project. It has about 9 million lines.',
        ):
            self.assertEqual(len(paragraphs_giving_the_size(text)), 1, text)
        self.assertEqual(paragraphs_giving_the_size('A private project.\n\nA test of 9 million rows.'), [])


class TheReleaseTakesTheFiguresOfThePrivateRunOutOfTheOldNotes(unittest.TestCase):
    """A note already on main is not edited on a working branch, and some of them give a figure from a run on a private
    project (its size, a build's time, its memory). docs/PUBLISHING.md step 3 holds the command that edits them, reading
    the list in scripts/maintainers/private_figures.json: this runs that very command on copies of the notes and
    requires each note to change and no listed phrase to remain."""

    def test_the_command_on_the_page_changes_every_listed_note_and_leaves_no_figure(self):
        import json

        page = (KIT / 'docs' / 'PUBLISHING.md').read_text()
        command = re.search(r"python3 - <<'EOF'\n(.*?)\nEOF\n", page, re.S).group(1)
        listed = json.loads((KIT / 'scripts' / 'maintainers' / 'private_figures.json').read_text())
        self.assertEqual(
            len(listed), 18
        )  # the notes that lose a figure at the release, and the phrases of the pages reworded by hand
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'scripts' / 'maintainers').mkdir(parents=True)
            shutil.copy(KIT / 'scripts' / 'maintainers' / 'private_figures.json', Path(tmp) / 'scripts' / 'maintainers')
            before = released.notes_before_the_release(listed, lambda note: (KIT / note).read_text())
            for note, text in before.items():
                (Path(tmp) / note).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / note).write_text(text)
            for item in listed:
                self.assertEqual(len(re.findall(item['old'], before[item['note']])), 1, item['old'])
            run = subprocess.run([sys.executable, '-c', command], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            for item in listed:
                self.assertIn('%s changed' % item['note'], run.stdout)
                text = (Path(tmp) / item['note']).read_text()
                self.assertEqual(re.findall(item['old'], text), [], item['note'])
                self.assertEqual(paragraphs_giving_the_size(text), [], item['note'])  # and no size in millions remains

    def test_a_note_whose_figure_an_earlier_release_took_out_is_said_to_be_already_removed(self):
        import json

        page = (KIT / 'docs' / 'PUBLISHING.md').read_text()
        command = re.search(r"python3 - <<'EOF'\n(.*?)\nEOF\n", page, re.S).group(1)
        listed = json.loads((KIT / 'scripts' / 'maintainers' / 'private_figures.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'scripts' / 'maintainers').mkdir(parents=True)
            shutil.copy(KIT / 'scripts' / 'maintainers' / 'private_figures.json', Path(tmp) / 'scripts' / 'maintainers')
            for note in dict.fromkeys(item['note'] for item in listed):
                (Path(tmp) / note).parent.mkdir(parents=True, exist_ok=True)
                said = ' / '.join(item['new'] for item in listed if item['note'] == note)
                (Path(tmp) / note).write_text('A note that says %s.\n' % said)  # as a release leaves it
            run = subprocess.run([sys.executable, '-c', command], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            for item in listed:
                self.assertIn('%s already removed' % item['note'], run.stdout)
            self.assertNotIn('NOT CHANGED', run.stdout)
            (Path(tmp) / listed[0]['note']).write_text(
                'A note with no figure and no sentence.\n'
            )  # not the listed text
            run = subprocess.run([sys.executable, '-c', command], cwd=tmp, capture_output=True, text=True)
            self.assertIn('%s NOT CHANGED' % listed[0]['note'], run.stdout)  # still said where it cannot tell


class NoWaveOrRoundNumberIsNamedInAPublishedFile(unittest.TestCase):
    """A wave or a round of the build means nothing to a public reader. The README, the threat model, the security
    policy, the contribution guide, docs/*.md and every text file under scripts/, skills/, cloud/, templates/ and
    examples/ say what happened without them; docs/program, docs/history and changes/ keep them. A wave of a plan
    (`factory report --wave 1`) is the kit's own word and is not what this looks for."""

    def test_no_published_file_names_one(self):
        files = [KIT / n for n in ('README.md', 'THREAT_MODEL.md', 'SECURITY.md', 'CONTRIBUTING.md')]
        files += sorted((KIT / 'docs').glob('*.md'))
        files += [
            p
            for d in ('scripts', 'skills', 'cloud', 'templates', 'examples')
            for p in sorted((KIT / d).rglob('*'))
            if p.is_file() and p.suffix in ('.md', '.txt', '.json') and '__pycache__' not in p.parts
        ]
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for p in files
            for n, line in enumerate(p.read_text().splitlines(), 1)
            for m in BUILD_STAGES.finditer(line)
        ]
        code = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for d in ('scripts', 'skills', 'cloud', 'templates', 'examples')
            for p in sorted((KIT / d).rglob('*.py'))
            for n, text in words_of_the_code(p)
            for m in BUILD_STAGES.finditer(text)
        ]
        self.assertEqual(found + code, [])


class NoOneOfTheBuildIsNamedInTheCode(unittest.TestCase):
    """The code, its tests and its examples ship: what they say about why a line is there does not name the people
    of the build (a numbered builder, a numbered reviewer, the coordinator, an auditor)."""

    def test_no_comment_or_docstring_names_one(self):
        found = [
            '%s:%d %s' % (p.relative_to(KIT), n, m.group(0))
            for d in ('tests', 'scripts', 'skills', 'cloud', 'templates', 'examples')
            for p in sorted((KIT / d).rglob('*.py'))
            if p.name != Path(__file__).name
            for n, text in words_of_the_code(p)
            for m in BUILD_PEOPLE.finditer(text)
        ]
        self.assertEqual(found, [])


class NoPageSaysMoreThanWasMeasured(unittest.TestCase):
    """A claim the build cannot show is cut from every page the owner meets: each phrase below said more than a test
    or a run holds, and a restored phrase fails here. A line that hides files from the kit's agents also says the chat
    the owner opens still sees them."""

    CUT = (  # patterns, matched on the page with case and white space folded
        r'which kilburn treats the same',
        r'(?:github.s )?hosted checks are free',
        r'(?:each )?held by code and (?:by )?tests',
        r'approval is (?:always a button|a button,? always)\b',
        r'an agent account can never be an owner',
        r'agents never merge',
    )
    SAYS = {  # a restored phrase, as it may come back
        CUT[0]: 'Which Kilburn treats the same',
        CUT[1]: 'Hosted checks are free. Held by code and tests.',
        CUT[2]: 'Each held by code and tests',
        CUT[3]: 'Approval is a button always',
        CUT[4]: 'An agent account can NEVER be an owner',
        CUT[5]: 'AGENTS  never\nmerge',
    }
    HIDDEN = re.compile(r"hidden from the kit's agents(?! \(not from the chat you open\))")

    @staticmethod
    def pages():
        top = [KIT / n for n in ('README.md', 'INSTALL-FOR-CHATS.md', 'THREAT_MODEL.md', 'SECURITY.md', 'CHANGELOG.md')]
        out = top + sorted((KIT / 'docs').glob('*.md'))
        return [p for p in out + sorted((KIT / 'skills' / 'flow').glob('*.md')) if p.exists()]

    @classmethod
    def found(cls, text):
        flat = ' '.join(text.split())
        return [c for c in cls.CUT if re.search(c, flat, re.I)] + cls.HIDDEN.findall(flat)

    def test_no_page_holds_a_cut_claim(self):
        self.assertEqual([(p.name, f) for p in self.pages() for f in self.found(p.read_text())], [])

    def test_a_restored_claim_is_seen(self):
        for claim, said in self.SAYS.items():
            self.assertIn(claim, self.found('text ' + said + ' text'), said)
        self.assertEqual(sorted(self.SAYS), sorted(self.CUT))
        self.assertTrue(self.found("files hidden from the kit's agents, and the rest"))
        self.assertEqual(self.found("hidden from the kit's agents (not from the chat you open)"), [])


if __name__ == '__main__':
    unittest.main()
