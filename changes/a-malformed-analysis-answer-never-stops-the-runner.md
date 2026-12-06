### Fixed
- An analysis answer from the model that names a file in the wrong shape (a list where a file's path belongs) is
  dropped as naming no file it was given, instead of stopping the runner; and any other fault in the analysis's step
  (when the analysis is chosen at set-up) is said and the pass goes on, since the analysis only orients.
