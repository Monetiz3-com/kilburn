A test command with quotes, the natural form for sbt (`sbt -batch "testOnly *Spec -- -Dspec={path}"`), is read. `{path}`
and `{class}` may stand inside single or double quotes, and a file name with a space or a quote is still one word. A
`acceptance_test_cmd` whose quotes are never closed is refused at the settings check with the words "cannot be read as a
command", where the judge once raised an uncaught error.
