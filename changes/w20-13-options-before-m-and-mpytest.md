The pytest stand-in is found whatever stands before -m in an interpreter call (python3 -B -m pytest, -I, -X dev) and when -m is
glued to the module (python3 -mpytest); the guard against a fixture reaching the installed pytest reads the same forms.
