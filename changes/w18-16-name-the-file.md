A shell acceptance test that read the build through a variable, a recursive read of the folder or a glob also passed the
check. By one rule now: code under the task's paths may be run and asked for, and any other command that names it, or is
given an argument that does not name its file (a variable, a glob, a dot), is refused with "name the file".
