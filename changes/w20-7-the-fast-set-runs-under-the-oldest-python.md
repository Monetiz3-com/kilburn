`python3 tests/fast.py --python python3.9` runs the fast set under another interpreter, with a folder first on the PATH
in which `python3` and `python` are that interpreter, so every process a test starts uses it too; the closing line
names the Python it ran on. `tests/push.py` runs the fast set a second time under Python 3.9 when it is installed
(it says how to get it when it is not) and refuses the push if that run fails. The contribution rules say so.
