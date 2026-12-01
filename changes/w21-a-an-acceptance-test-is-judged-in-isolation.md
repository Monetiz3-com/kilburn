# An acceptance test is judged in isolation (Python profiles)

The two Python profiles carry a `judge_cmd`. The merge job puts main's files in a folder beside the tree (and, at the
spec stage, the files the spec adds under the acceptance paths), and runs the acceptance test there with an interpreter
found outside the tree that reads neither the environment nor the working folder, with main's settings file (or an
empty one) and no plug-in found by itself. The tree is only where the product is: the test starts it by its relative
path, in a process of its own. No file of the change is loaded by the runner, so a `conftest.py`, a `.pytest.ini`, a
`pytest.toml`, a `tests/__init__.py`, a module named like the runner or one of its dependencies, a
`sitecustomize.py` or a plug-in a build plants cannot fake a pass or break the judge. The lists of files a runner
loads by themselves no longer apply to a profile judged this way. A judge whose interpreter reads the tree (an
install of the change into its environment) is not used. JavaScript, TypeScript and JVM profiles keep their lists
(`runner_files`, `runner_lines`) and the threat model says what they do not close.
