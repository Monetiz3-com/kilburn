Each agent run has a tool folder of its own, in every mode. An agent's home no longer links the owner's model-tool
folders whole, so an old conversation's settings, hooks and remembered rules on the owner's
computer do not reach the agent. The run is given a folder of its own holding the sign-in of the one tool its role runs
(a copy without its refresh token), named by that tool's own variable, and the owner's tool-folder variable is no longer passed
on unchanged. A setting `signin_dirs` names a sign-in folder for each side; the agent's copy and the probe of the model
tool read the same one. The check of what an agent could read now also names another tool's sign-in file in the run's
folders and any small file in its home that holds a secret.
