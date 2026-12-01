# The judge's environment travels in its command, and its tests run on Python 3.9 to 3.13

A container started by a wrapper has an environment of its own, so the variables the pytest judge relies on (the switch
that stops plug-ins found by themselves, the plug-ins main names) are now part of the command (`env NAME=value ...`),
not of the process that starts the container; the stand-in wrapper of the tests gives its commands an environment of
their own to show it. The tests that make virtual environments make them through the interpreter's real path, so a
relocatable Python build (uv's) works, and the judge's tests for the unittest profile ran on Python 3.9, 3.10, 3.11,
3.12 and 3.13, and on pytest 7.0.1, 8.2.0 and 9.1.1 for the pytest profile.
