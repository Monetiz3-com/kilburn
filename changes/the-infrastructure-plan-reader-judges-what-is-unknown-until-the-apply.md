# The infrastructure plan reader judges what is unknown until the apply

### Changed
- An attribute a kind of resource is judged on (a policy, an address range, an encryption flag, the days of backups, a
  bucket's public access block) that the plan only knows after the apply needs the second yes, in words that name it.
- A policy is read as JSON and an address range with the standard library, so `*:*`, `NotAction`, a principal list
  holding `*`, split ranges, IPv6 ranges, retention given as a string or null and versioning `Disabled` are seen, and a
  Deny or a range written with host bits set no longer asks.
- Removing or replacing a safeguard (a public access block, versioning, a bucket policy, an encryption configuration)
  needs the second yes.
- A plan whose entries have a shape the reader does not know reads as "this plan could not be read" instead of raising.
- What the provider computes (an id, an arn, an endpoint, a status) no longer counts as something not understood, and
  the creation of a kind of resource the reader does not know asks the first yes alone and is listed on it, unless its
  name holds a word of identity and access, keys and secrets, or network exposure.
- `factory doctor` and the plan step refuse a plan, show or apply command that is a script of the repository.
