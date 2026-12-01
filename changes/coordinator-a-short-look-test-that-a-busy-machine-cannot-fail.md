# A short-look test that a busy machine cannot fail

The uninstall test that checks a short look prints no "still looking" line used the real three-second interval, so on
a loaded machine the look took longer than three seconds and the test failed. It now sets a long interval for that
part, so it checks what it means to check: a look shorter than the interval says nothing.
