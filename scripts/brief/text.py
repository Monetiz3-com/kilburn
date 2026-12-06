"""The card's text as the roles read it: sections that a code fence does not split, and the normal form a signature
is taken of (prose is made plain, code is kept byte for byte)."""

import re

FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')  # four spaces in is an indented code block, not a fence
HEAD = re.compile(r'^##\s+(.+?)\s*$')
MARKER = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+')


def _lines(body):
    return re.sub(r'<!--.*?-->', '', body or '', flags=re.S).splitlines()


def _fence_after(ln, fence):
    """The fence open after this line (CommonMark): a fence line opens one (a backtick fence's info holds no backtick);
    the open one is closed by a line of its own mark, as long as it, with nothing after it."""
    m = FENCE.match(ln)
    if not m:
        return fence
    mark, rest = m.groups()
    if fence is None:
        return None if mark[0] == '`' and '`' in rest else mark
    return None if mark[0] == fence[0] and len(mark) >= len(fence) and not rest.strip() else fence


def sections(body):
    """{lowercase heading: text}: a heading inside a code fence starts no section, and fenced lines stay in the section
    they are under. An empty section (no word in it) reads as ''."""
    out, cur, fence = {}, None, None
    for ln in _lines(body):
        m = None if fence else HEAD.match(ln)
        if m:
            cur = m.group(1).strip().lower()
            out[cur] = []
        elif cur:
            out[cur].append(ln)
        fence = _fence_after(ln, fence)
    text = {k: '\n'.join(v).strip() for k, v in out.items()}
    return {k: (v if re.search(r'\w', v) else '') for k, v in text.items()}


def open_fence(body):
    """True when the text ends inside a code fence that was never closed: what follows it is fenced, so no section
    starts there, and the card's problems say so."""
    fence = None
    for ln in _lines(body):
        fence = _fence_after(ln, fence)
    return fence is not None


def _prose(ln):
    ln = MARKER.sub('', ln.rstrip())
    return '`'.join(s if i % 2 else re.sub(r'[ \t]+', ' ', s) for i, s in enumerate(ln.split('`')))


def normal(text):
    """The text with its prose made plain: trailing space gone, one leading list mark gone, spaces and blank lines
    collapsed. Whatever is inside a code fence or backticks stays as it is, and case and punctuation always do."""
    out, fence = [], None
    for ln in (text or '').splitlines():
        inside = fence is not None or FENCE.match(ln)
        fence = _fence_after(ln, fence)
        if inside:
            out.append(ln)
        elif _prose(ln) or (out and out[-1] != ''):
            out.append(_prose(ln))
    while out and out[-1] == '':
        out.pop()
    return '\n'.join(out)


META = re.compile(
    r'^(?:Paths it may change:|Wave task:)'
)  # lines that trail the last section: kept where a reply replaces it


def resolved(body, replies):
    """The card's text with each section a trusted reply supplied standing where the body's own was (a later reply
    having replaced an earlier one), added at the end when the body has none: the text a builder is shown, so that it
    reads what the reviewers read. `replies` is the `## <name>` blocks of `flow.replied_sections`."""
    got = sections(replies) if replies else {}
    out, trailing, skip, fence, put = [], [], False, None, set()
    for ln in _lines(body):
        m = None if fence else HEAD.match(ln)
        if m:
            out += trailing
            trailing = []
            name = m.group(1).strip().lower()
            skip = name in got
            if not skip:
                out.append(ln)
            elif name not in put:
                put.add(name)
                out += [ln, got[name], '']
            continue
        if not skip:
            out.append(ln)
        elif META.match(ln):
            trailing.append(ln)
        fence = _fence_after(ln, fence)
    out += [''] * bool(trailing) + trailing
    for k, v in got.items():
        if k not in put and v:
            put.add(k)
            out += ['', '## %s' % k.title(), v]
    text = '\n'.join(out).strip()
    if put:
        text = (
            "(A section below that a person with write access supplied in a reply is theirs, not the author's.)\n\n"
            + text
        )
    return text
