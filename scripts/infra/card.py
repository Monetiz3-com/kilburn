"""The infrastructure card: what marks one, what an agent on it is never handed, and what the card says when it starts
where the agent has the reach of the owner's account. Nothing here decides a verdict: `risk/infra` and the policy for
it are data in the settings (`common.DEFAULTS`), read by the same code as every other risk label; the folder is the
setting `infra_dir`."""


def is_infra(paths, cfg):
    """True when a task's paths are under the project's infrastructure folder (`infra_dir`)."""
    top = cfg.get('infra_dir', 'infra').strip('/') + '/'
    return any(str(p).lstrip('./').startswith(top) for p in paths or [])


def start_line(cfg, paths):
    """What an infrastructure card says when its agent starts, where agents run on this computer ('' elsewhere: in a
    container the agent has no provider sign-in to name): the placement sentence and what it means for a provider."""
    from reporting import placement  # not at the top: this module is read by the core, which placement reads

    from sfk import sandbox

    if not is_infra(paths, cfg) or not sandbox.on_this_computer(cfg):
        return ''
    first = placement.sentences(cfg)[0].rstrip('.')
    return '%s, including any provider sign-in on this computer.' % first
