"""A stand-in for the operator's container wrapper, for the tests: `standin_wrapper.py <fresh|kept> <base venv> <work>
<command...>` runs the command in the work folder with the python of a virtual environment first on the path. `fresh`
gives each command its own copy of the base environment (a container started from the image for every command, and
removed after it: what the documented `docker run --rm` prefix does), so a file one command writes into the
interpreter's site-packages is gone for the next. `kept` runs every command in the one environment (a container kept
between commands). Either way the container's environment is its own. Standard library only."""

import os
import shutil
import subprocess
import sys
import tempfile


def main(argv):
    mode, base, work, *cmd = argv
    folder = tempfile.mkdtemp(prefix='image-') if mode == 'fresh' else None
    home = os.path.join(folder, 'venv') if folder else base
    if folder:
        shutil.copytree(base, home, symlinks=True)
    # a container has its own environment: nothing of the caller's reaches it but what the command itself carries
    env = {
        'PATH': os.path.join(home, 'bin') + os.pathsep + '/usr/local/bin:/usr/bin:/bin',
        'HOME': os.environ.get('HOME', '/'),
    }
    exe = (
        shutil.which(cmd[0], path=env['PATH']) or cmd[0]
    )  # found on the image's path, whatever this python's `subprocess` does
    code = subprocess.call([exe] + cmd[1:], cwd=work, env=env)
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
