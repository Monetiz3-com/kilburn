"""A scripted agent for the runtime adapter conformance tests: it reads its prompt (stdin by default, or
--prompt-file F, or --prompt P), then runs one instruction per prompt line. It stands in for any agent CLI."""

import json
import os
import subprocess
import sys
import time


def main(argv):
    prompt = None
    for i, a in enumerate(argv):
        if a == '--prompt-file':
            with open(argv[i + 1], encoding='utf-8') as f:
                prompt = f.read()
        elif a == '--prompt':
            prompt = argv[i + 1]
    if prompt is None:
        prompt = sys.stdin.read()
    for line in prompt.splitlines():
        op, _, arg = line.partition(' ')
        if op == 'write':
            with open(arg, 'w', encoding='utf-8') as f:
                f.write(prompt)
        elif op == 'env':
            with open(arg, 'w', encoding='utf-8') as f:
                json.dump(dict(os.environ), f)
        elif op == 'print':
            print(arg, flush=True)
        elif op == 'bytes':
            sys.stdout.buffer.write(b'\xff\xfe ok\n')
            sys.stdout.flush()
        elif op == 'child':
            p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
            with open(arg, 'w', encoding='utf-8') as f:
                f.write(str(p.pid))
        elif op == 'stubborn':  # a child that ignores SIGTERM
            code = 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)'
            p = subprocess.Popen([sys.executable, '-c', code])
            with open(arg, 'w', encoding='utf-8') as f:
                f.write(str(p.pid))
            time.sleep(0.3)  # let it install the handler
        elif op == 'sleep':
            time.sleep(float(arg))
        elif op == 'exit':
            return int(arg)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
