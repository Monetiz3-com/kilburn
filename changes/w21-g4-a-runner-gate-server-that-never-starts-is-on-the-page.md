A server that never starts in the runner's own gate reaches the page after the same deadline

The checks machine already put "the test servers do not start" first on the page once its grade had been "not run" for
that reason longer than `gate_servers_deadline_minutes`. The runner's own gate now does the same, from the same setting
and in the same words, instead of waiting quietly and retrying for ever.
