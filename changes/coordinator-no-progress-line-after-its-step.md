# No progress line after its step

The uninstall look and the deploy scan say every few seconds that they are still working, from a helper thread. When
the step ended, the thread was told to stop but not waited for, so on a busy machine one last "still looking" or
"still reading" line could come out after the step's result. Both now wait for their thread before they return. Found
by a test that failed under load; a test with a deliberately slow line now proves both.
