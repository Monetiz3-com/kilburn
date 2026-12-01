"""How many agents the factory runs at once and why, for the owner. How the number is worked out (`capacity`) stays in
`sfk/budget.py`, which decides it; this says it."""

from sfk import budget


def sentence(cfg, h, facts):
    """For the owner: how many agents the factory runs at once, of how many it is allowed, and the one reason that
    holds the number lowest. `facts` are the ones `Budget.new_tick` takes."""
    from pace import words

    n, caps, _ = budget.capacity(cfg, h, facts.get('waiting'), facts.get('pace'))
    reason = {
        'memory': 'the computer has memory free for only %d right now' % n,
        'cpus': 'the computer has only %d processors for them' % n,
        'disk': 'the computer has disk space free for only %d' % n,
        'work': 'only %d card%s wait%s' % (n, '' if n == 1 else 's', 's' * (n == 1))
        if facts.get('waiting')
        else 'no card waits for an agent',
    }.get(min(caps, key=lambda k: (caps[k], k == 'parallel')), 'that is the most you allow')
    if h['memory_mb'] == 0 and caps['memory'] == n:
        reason = 'the free memory cannot be read, so the least you allow is used'
    out = '%d agent%s can run at once of the %d allowed: %s.' % (n, '' if n == 1 else 's', caps['parallel'], reason)
    pause = int(cfg['build_pause_reviews'])
    if facts.get('reviews', 0) >= pause:
        out += ' No new build starts until fewer than %d reviews wait.' % pause
    for side in sorted(facts.get('probing', ())):
        out += ' The %s side hit its usage limit lately, so it runs %d at a time.' % (
            side,
            max(1, int(cfg['agents_least'])),
        )
    return out + words.line(n, caps, facts)
