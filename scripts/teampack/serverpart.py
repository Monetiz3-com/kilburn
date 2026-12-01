"""The servers part of a pack, seen from the pack reader: every command of the recipes, named to the owner. The kit's
own server module (`sfk/servers.py`, which starts them and stays in the core) reads the recipes; the core (`sfk.pack`)
checks them and proves a change by starting, waiting for and stopping what it adds."""

from sfk import servers


def pack_commands(files):
    """[(what, command)] for every start, ready and stop command of the recipes, each to be shown in full."""
    found, _ = servers.parse(files)
    return [
        ('server %s %s' % (name, label), recipe[key])
        for name, recipe in sorted(found.items())
        for key, label in (
            ('start', 'starts with'),
            ('ready', 'is ready when this ends with exit 0'),
            ('stop', 'stops with'),
        )
        if recipe.get(key)
    ]
