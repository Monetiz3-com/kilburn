The tests now fail on any Python warning raised from the kit's own code or tests (the standard library's own are left
alone), in the fast set and the full set; a resource left open (a socket, a file) fails the run and says where. The
two warnings the full set printed are fixed at their cause: a helper named like a test that returned a value, and
servers whose sockets were stopped but never closed.
