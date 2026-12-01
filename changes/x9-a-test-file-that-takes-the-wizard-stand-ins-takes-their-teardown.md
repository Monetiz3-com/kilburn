A test file that takes another file's module set-up takes its tear-down too. Four files imported the wizard tests'
`setUpModule` and not their `tearDownModule`; on Python 3.9.6, the one a Mac ships, a module's cleanups run only when the
module has a `tearDownModule`, so the stand-ins for publishing, the gate proof and the label check stayed on for the
files after them (12 tests failed in company, and the leak pass named three settings changed). The four files now take
both, and a test fails any file that takes the one and not the other.
