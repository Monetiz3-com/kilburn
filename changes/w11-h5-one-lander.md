### Changed
- One lock for everything that grades or lands: the machine pass and the stand-alone merge-job loop both take
  `.factory/lander.lock`, so one cannot start beside the other.
- A new setting `lander_kind` (read from main): `machine` (also the default when empty), `merge-job`, `hosted` or
  `train`. The merge-job loop, the hosted merge and the merge train refuse to start unless it names them; the machine
  pass refuses when it names another. It names one lander, never two.
- `factory init --train` writes the train workflow without a timer. The ten-minute timer comes only with
  `--train-timer-costs-money`, which says what it costs (about 4,320 runs and at least 4,320 Actions minutes a month).
- `factory doctor` lists every workflow with a timer as a problem, with the runs and minutes it would use in a month.
- The shipped workflow templates carry no timer: the hosted merge workflow is started by a finished grading run or by
  hand, and the train's ten-minute timer is written only by `factory init --train --train-timer-costs-money`. `doctor`
  finds the project from the same place every other command does (`FACTORY_ROOT`), not from the working folder.
