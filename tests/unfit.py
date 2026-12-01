"""What an owner never meets in a message: the oracle the wording tests hold every owner-facing text to."""

import re

# what an owner never meets in a message: a command, a hash, a setting's or label's name outside brackets, and a
# send to GitHub to read raw text
COMMANDS = (  # the terminal commands of the kit, as the owner would meet them after `factory`
    'adopt|approve-local|change|cutover|demo|deploy-check|doctor|fragments|health|hidden|init|install|learn|machine|'
    'merge-job|page|plan|prd-table|protect|publish-check|queue|records|release-card|report|resume|review-run|run|'
    'scan|scan-diff|setup|status|summary|task-lint'
)
UNFIT = (
    ('a command or code in backticks', r'`'),
    ('a command flag', r'(?<![\w-])--[a-z][a-z-]+'),
    ('a hash', r'(?<![\w/.-])[0-9a-f]{7,40}(?![\w-])'),
    ('a label name', r'\b(?:stage|risk|kind)/[a-z][\w-]*'),
    ('a command', r'(?<![Tt]he )\bfactory (?:%s)\b(?! (?:will|is|has|does|can|cannot|carries|needs))' % COMMANDS),
    ('a command', r'\b(?:git|gh) (?:commit|push|pull|checkout|merge|fetch|rebase|reset|branch|pr|api|issue|auth)\b'),
    (
        'a send to GitHub',
        r'(?i)\b(?:open|read|look at|check|approve|merge|review|press|click|visit|go to)\b[^.]{0,40}'
        r'\b(?:on github|last comment|pull request)\b',
    ),
    (
        'a send to GitHub',
        r'(?i)\b(?:open|read|look at|check|approve|merge|review|press|click|visit|go to)\b[^.]{0,40}'
        r'(?:\bPRs?\b|\bGitHub\b|github\.com/)',
    ),
    ('a send to GitHub', r'github\.com/[\w.-]+/[\w.-]+/(?:pull|issues)/\d+'),
    ('a raw command line', r'(?:^|[\s(])(?:python3?|sh|bash) [\w./-]*(?:factory|\.py|\.sh)\b'),
    ('a raw command line', r'(?:^|\s)\./[\w./-]+|\$ [a-z]'),
    (
        'a word of the build',
        r'(?i)\bcredential relay\b|\bpre-tool\b|\bnot yet seen working\b|\bthe tests never use\b'
        r'|\bone of the steps above\b|^later\b|\bisolation: none\b|\b(?:merge_mode|approval_source): \w+'
        r'|(?-i:\bNOT SET\b)',
    ),
    (
        'a settings edit',
        r'(?i)\b(?:edit|change|update|correct|fix|set(?!-up)|put|add|write)\b[^.:]{0,60}\b(?:settings|config)\b'
        r'|\bsettings file\b|\.factory/config'
        r'|\b(?:edit|change|fix|set(?!-up)|put|add|write|turn on)\b[^.:(]{0,40}'
        r'\b(?:[a-z]+_[a-z0-9_]+|(?:accounts|models|sandbox|agent_budget)\.\w+|owners)\b'
        r'|\b(?:change|fix)\b[^.:(]{0,40}\([a-z]+_[a-z0-9_]+\)'
        r'|\bset it to\b|\bset the label\b',  # a verb, then a setting's name
    ),
)
SETTING = r'\b[a-z]+(?:_[a-z0-9]+)+\b'


def unfit(text):
    """The ways one owner-facing text breaks the rule: what is in it that an owner should never meet. A setting's or
    variable's name or a version may follow in brackets or parentheses; anything else is listed. Empty is fit."""
    plain = re.sub(r'[\[(][^\])]*[\])]', '', str(text))  # what is in brackets is a reference, not the message
    found = [
        why
        for why, pattern in UNFIT
        if re.search(
            pattern, str(text) if pattern == '`' or why in ('a settings edit', 'a word of the build') else plain
        )
    ]  # an instruction in brackets is still an instruction
    if re.search(SETTING, plain):
        found.append("a setting's name outside brackets")
    return found
