In real work the runner now asks the container tool (Docker or Podman) whether it answers before it starts any
agent. When it does not, the tick says so in plain words and starts nothing: no card is blamed, no attempt is used,
and the work goes on by itself once the tool is running again.
