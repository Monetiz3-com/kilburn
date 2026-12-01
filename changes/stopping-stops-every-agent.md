### Fixed
- Stopping the runner now stops every agent it started. An agent runs in a process group of its own, so Ctrl-C never reached it and an agent outlived its runner. The runner now catches the interrupt and the terminate signal, ends every agent's process group (containers' clients included), says how many it stopped in one line, and a second interrupt kills at once.
- A run that a stop ended is not an attempt: the card keeps its count (the attempt posted before the run is voided), and in real mode the container is ended by its name as well as its client.
