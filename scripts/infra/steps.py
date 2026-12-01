"""What the checks machine still lacks, in plain words, for `factory doctor` on that machine: the container tool, the
image the wrapper runs, the kit at a pinned version, and the landing token. (The wrapper itself is `probe`'s.) Each
sentence is the one fix. Read from this computer's own state only; nothing is changed here."""

import shutil

from sfk.common import run

TOOLS = ('docker', 'podman')


def image_of(wrapper):
    """The image a wrapper runs: its last word (a container command ends with the image)."""
    return wrapper[-1] if wrapper else ''


def missing(env, root, wrapper):
    """[sentence] for each step the template does at start-up that this machine has not got."""
    out = []
    tool = next((t for t in TOOLS if shutil.which(t)), '')
    if not tool:
        out.append(
            'This machine has no container tool (docker or podman), so the tests of a change cannot run in a '
            'container. Install one, then run doctor again'
        )
    elif wrapper and run([tool, 'image', 'inspect', image_of(wrapper)], timeout=30).returncode != 0:
        out.append(
            'The image the container wrapper runs is not on this machine. Pull or build it (%s pull <image>), then run '
            'doctor again' % tool
        )
    if run(['git', '-C', str(root), 'symbolic-ref', '-q', 'HEAD'], timeout=30).returncode == 0:
        out.append(
            'The kit on this machine follows a branch, not a version you pinned. Check out one tag or commit, then run '
            'doctor again'
        )
    if not (env.get('GH_TOKEN') or env.get('GITHUB_TOKEN')):
        out.append(
            "The landing token is not in this machine's environment, so nothing can land. Start the machine "
            'with the token read from your secret store by name at each start, then run doctor again'
        )
    return out
