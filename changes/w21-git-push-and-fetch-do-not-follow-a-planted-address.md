## Changed
- The render of change notes, a pack change and a plan or lessons change read and write their files without following a link.
- The release and plan pushes are made from a throwaway repository that reads the project's objects but none of its git settings, so a rewrite of the remote's address planted in the project cannot send a push elsewhere; before staging or promoting, the release compares what was fetched as main (and prod) with what GitHub says and refuses, naming both, when they differ.
