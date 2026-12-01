A server never gets a secret name from its recipe

A recipe's `env` can no longer set a variable that holds a credential the runner uses: the role tokens, the model keys
and every outside service's secret, the one list an agent's own environment is cleaned with. A server's environment
was already built from the short list of ordinary variables; this closes the one way a name could be added to it.
