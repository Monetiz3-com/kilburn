The escape that keeps a string in untrusted data from closing its fence (every string on one line, a backtick written
as ```) is one function in the core, `agents.fenced`; the words round that data, laid out in
`scripts/prompting/layout.py`, call it. What the agent is shown is unchanged.
