# A helper process ends quietly

The code map and the look read a large project with a pool of helper processes, forked while set-up or the runner holds
the handler that stops the kit's agents on an interrupt or a terminate signal. When a pool ended its helpers with that
signal, each helper ran the inherited handler: set-up, which had finished well, printed a traceback for each helper,
and under load a helper could fail to end at all, so set-up waited for it until its time limit. Every helper now starts
with the default ending, as in any process, and only the process that set the handler acts on it. Found by a walk of a
large adoption; under load, before the fix, seven of twelve runs of a guarded pool hung, and none does after it.
