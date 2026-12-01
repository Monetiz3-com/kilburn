A shell acceptance test could still read the build by spelling its path with quotes or an escape ('sr''c', sr\c): the check
matched the raw text, not the words the shell makes. It now reads each command piece as the shell does.
