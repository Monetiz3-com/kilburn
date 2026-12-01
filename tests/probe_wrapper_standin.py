"""A stand-in for the operator's container wrapper when the kit asks it for the mount probe, for the tests. `write` puts
the stand-in, a report and the files that steer it into a folder and gives back the wrapper setting
(`FACTORY_GRADE_WRAPPER`, a JSON list) that starts it. The kit runs the wrapper with a clean environment, so nothing
here is steered by a variable: the stand-in reads files beside it.

The stand-in is started as a wrapper is, `<its words> sh -c <program>` (its first word after the script is the folder
the kit made for `{work}`, the second the one for `{home}` when there is one), and prints the lines of its `report` file
(a line that starts with `#` is a comment and is not printed; `{work}` and `{home}` in it become the folders it was
given) and then `nonce <token>`, the token read from the program's own final `echo "nonce <token>"`. Next to it:
- `calls`: one line per call, the checksum of the program text and the words before `sh -c`;
- `nonce`, when it holds `wrong` (a token that is not the program's) or `none` (no nonce line);
- `exit`, when it holds a status the stand-in ends with before printing anything (a wrapper that does not start).
It recognises nothing of the real probe. Standard library only."""

import json
import os
import stat
from pathlib import Path

REPORTS = Path(__file__).resolve().parent / 'fixtures' / 'probe'

SCRIPT = r"""#!/bin/sh
here=$(dirname "$0")
prog=
for a; do prog=$a; done
words=
n=$(($# - 3))
i=0
for a; do
  i=$((i + 1))
  [ "$i" -le "$n" ] && words="$words $a"
done
work=$1
home=/nonexistent
[ "$#" -gt 4 ] && home=$2
printf '%s%s\n' "$(printf %s "$prog" | cksum | cut -d' ' -f1)" "$words" >> "$here/calls"
[ -f "$here/exit" ] && exit "$(cat "$here/exit")"
token=$(printf '%s\n' "$prog" | sed -n 's/.*echo "nonce \([0-9a-f]*\)"[[:space:]]*$/\1/p' | tail -1)
sed -e '/^#/d' -e "s#{work}#$work#g" -e "s#{home}#$home#g" "$here/report"
case $(cat "$here/nonce" 2>/dev/null) in
  none) ;;
  wrong) echo "nonce 00000000000000000000000000000000" ;;
  *) echo "nonce $token" ;;
esac
"""


def write(folder, shape, with_home=False):
    """The wrapper setting (JSON) of a stand-in in `folder` that reports `shape`, a file of `fixtures/probe/` by its
    name without `.txt`; `with_home` gives it a second folder word, as the kit does when it has a cache folder."""
    folder = Path(folder)
    script = folder / 'wrapper.sh'
    script.write_text(SCRIPT)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    (folder / 'report').write_text((REPORTS / (shape + '.txt')).read_text())
    (folder / 'calls').touch()
    return json.dumps([str(script), '{work}'] + (['{home}'] if with_home else []))


def calls(folder):
    """[(program checksum, the words before `sh -c`)] of every call so far."""
    return [
        tuple(x.split(' ', 1)) + ('',) * (x.count(' ') == 0) for x in Path(folder, 'calls').read_text().splitlines()
    ]


def set_file(folder, name, text):
    Path(folder, name).write_text(text)
    return os.path.join(folder, name)
