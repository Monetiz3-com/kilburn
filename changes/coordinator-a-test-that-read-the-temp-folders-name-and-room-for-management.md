# A test that read the temp folder's name, and room for management

A test of the look's list of folders refused the letters `f6` anywhere in the output, and the output holds the temp
folder's path, whose random name sometimes holds them: the test failed about once in a few hundred runs and stopped
uploads. It now looks at the list itself.

The management package may hold 2,400 lines: an upload that passed every test waits on that line.
