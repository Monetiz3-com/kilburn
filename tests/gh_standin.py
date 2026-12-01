"""A stand-in for the `gh` CLI that an agent process calls, for tests with no network. It understands the two
writes the factory's prompts ask of an agent, `gh pr create` and `gh api .../reviews -f ...`, and records each as
one JSON line (with the token it acted with) for the test to apply to its in-memory GitHub; `gh pr diff` is read
from the local origin. Anything else fails loudly, so a prompt that starts asking for more shows up here."""

import json
import os
import re
import subprocess
import sys


def main(log, argv):
    rec = {'token': os.environ.get('GH_TOKEN', '')}
    if argv[:2] == ['pr', 'create']:
        opts = dict(zip(argv[2::2], argv[3::2]))
        with open(opts['--body-file']) as f:
            body = f.read()
        rec.update(cmd='pr_create', head=opts['--head'], base=opts['--base'], title=opts['--title'], body=body)
    elif argv[:1] == ['api'] and re.fullmatch(r'repos/[^/]+/[^/]+/pulls/\d+/reviews', argv[1]):
        fields = dict(a.split('=', 1) for a in argv[3::2])
        rec.update(cmd='review', pr=int(argv[1].split('/')[-2]), **fields)
    elif argv[:2] == ['pr', 'diff']:
        print(subprocess.run(['git', 'diff', 'origin/main...HEAD'], capture_output=True, text=True).stdout)
        return 0
    else:
        print('gh stand-in: unsupported call %r' % (argv,), file=sys.stderr)
        return 1
    with open(log, 'a') as f:
        f.write(json.dumps(rec) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2:]))
