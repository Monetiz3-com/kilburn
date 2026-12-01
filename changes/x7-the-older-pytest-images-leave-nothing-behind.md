The test that builds throwaway environments for older pytests gives each child it starts (the environment's creation,
pip, pytest) a temporary folder of its own, removed by the test. Under Python 3.9, pip unpacks a certificate bundle into
the temporary folder and left it there; a full run of that file under 3.9 now leaves nothing.
