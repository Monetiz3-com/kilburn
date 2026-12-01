# Doctor tells "signed in and answered" from "started but did not answer"

Doctor sends each model tool one short request, "Reply with the word ok.". It used to print "signed in" whenever the tool
exited 0, even when the tool could not reach its service (two simulations saw it with the network pointed at a closed port).
Now a tool is "signed in and answered" only when it exits 0 and its output has what that tool's answer looks like (data on
the tool's adapter, `answered`; the same word for the two tools the kit ships). A tool that exits 0 with an error or nothing,
or hangs past its limit, is "started but did not answer", with what to do: run it by hand, check the network and its
sign-in. A tool that says it is signed out is still "installed but not signed in", and a tool that is not installed is
still said once as not installed. Tests use stand-in tools for each case, and each stand-in that stood for a working tool
now prints `ok`.
