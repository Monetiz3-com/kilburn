No test can reach the network: every proxy variable of a test process points at a closed local port, so a connection to
any outside host (git against a made-up address was one) is refused at once and fails the test loudly; this computer
alone is exempt. A test in the suite split checks it.
