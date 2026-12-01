The help for the factory's commands now avoids words an owner would have to look up: no file formats, setting names,
"hash chain", "halt", "guard" or "monitor". The commands only the kit's maintainers use say so. `health` had no help
at all and the test that holds the help texts could not see it; the test now fails on any command added without one,
and on a help text that names a setting or uses one of those words.
