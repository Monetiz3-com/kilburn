No test can start a real model tool: the commands of the model tools are stand-ins that never start, first on the path
of every test process (as the never-signed-in `gh` is), and a test checks it. The folders the real tool left in the
temporary folder are gone, and so is the exception for them in the fast run; `npm test` in a test project runs the
project's own test script without starting node.
