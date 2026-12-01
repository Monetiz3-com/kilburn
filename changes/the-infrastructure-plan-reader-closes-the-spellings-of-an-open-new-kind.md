# The infrastructure plan reader closes the spellings of an open new kind of resource

### Changed
- A policy given as a mapping, or under any name holding `policy` or `policies`, is read for a kind of resource the
  reader does not know that a plan makes; a flag given as the text `true`, `1`, `enabled` or `yes` counts as true; names
  holding `external`, `anonymous` or `unauth`, the words `Internet` and `Any`, and a range that is large for the ports
  beside it ask the second yes. The words `endpoint_service` and `ram` join the family words.
- The sentence for a new kind of resource with no cost to bound it now says how to stop it: set the cost command
  (`infra_cost_cmd`) or give the second yes. The owner's page says the same where it describes that command.
