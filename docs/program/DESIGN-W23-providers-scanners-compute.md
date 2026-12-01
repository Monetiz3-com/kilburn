# A design for a later landing: providers, security scanners and rented compute

This is a plan, as of 27 November 2026, for providers, security scanners and rented compute in a later landing; status: planned, nothing built. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

This is a design for a later landing. Nothing in it is built. It widens the infrastructure block of wave 22
(W22-I1..I13). Public product names are examples; nothing here is about any private project. Tasks are named W23-P1..
(the sixth landing, after wave 22).

## One infrastructure role, every provider

The owner talks to ONE infrastructure role, and it manages all of a project's infrastructure: whatever the project runs
on, including compute rented by the hour for model inference (a pod on a GPU rental marketplace is the owner's own
example of a need). Every request, whatever the provider, comes in the same way (the inbox kind "infrastructure
request"), is planned by the same role, is shown on the same page with its cost, is applied only on the checks machine,
and is listed in the same roster of what is alive and what it costs per hour across all providers. The role knows
exactly the providers the project has parts for, and says so when asked for one it has none for: "this project has no
provider part for X: adding one is a pack change you approve". A provider is never a limit of the design; it is a file
(section 1).

### The kinds of infrastructure the design covers, through parts

| Kind | Examples (public names, as examples only) | Covered through |
|---|---|---|
| Machines and containers | a cloud's virtual machines, container services, functions | a provider part (section 1) |
| Networks and names | virtual networks, DNS records, certificates, a content network | a provider part |
| Storage and databases | object storage, database instances, key-value stores | a provider part, with the data-store second yes |
| Queues and messaging | message queues, topics | a provider part |
| Secrets stores | a cloud's secret manager | a provider part; the secret's value never passes the role (the role handles names only) |
| Security scanning | dependency, code and container scanners | a scanner profile (section 2) |
| Rented compute for models | inference pods and GPU hosts on a rental marketplace | a provider part with desired state and ceilings (section 3) |

What stays out, and is said so: container-orchestration operators (Kubernetes controllers), cost optimisation,
compliance reports, autoscaling, anything that manages a model's weights or data, and any provider the project has no
part for.

## 0. What exists today (file and line, at the head)

- A **pack** is a folder on main of six text parts (skills, conventions, servers, profiles, glossary, closed paths):
  `docs/PACKS.md` "What a pack is"; read by `scripts/teampack/reader.py` with fixed limits (10 packs, 60 files, 20 KB a
  file, a command at most 500 characters); a change to a pack lands only on the owner's approval on the page; every part
  is read from main only. A **profile** "changes how the gate runs and reads your tests": its commands and the patterns
  that decide a test ran, did not run or failed; it is proved at the landing step, after the owner approves, by reading
  its own recorded output right (`pack.py` `check_profile` :188, `check_canary` :306, `profiles_prove` :280;
  `gateprofile.py`).
- "Did not run" is its own state, never a pass (`gateprofile.NotRun`, `gateprofile.py` top). The leak scan (`leaks.py`)
  is the secret scanner already; it reads a person's own words from their git config's user name, the computer's name
  and the variable `FACTORY_LEAK_TERMS`.
- Secrets: `services` (name, for, environment, secret NAME), `secret_cmd` printing a value on the machine, a step gets
  only its environment's secrets (`services.release_env` :76), every output scrubbed (`services.scrub` :62). No agent
  run ever holds a secret name or value.
- The release path stages a version and promotes it only on the owner's record for that exact version (`release.py`);
  the wave-22 infrastructure block adds plan, approval bound to the plan's hash, and apply on the checks machine only.

## 1. Providers as a pack part (not core)

**The change.** A seventh pack part, `providers/<name>.json`: data only, the same limits, read from main only, approved
by the owner like a profile, and proved at the landing step like one (it must read its own recorded output right: a
recorded plan that makes one thing and removes one, and a recorded read-back, are in its fixtures). The kit ships two in
its own `providers/` folder, as it ships `profiles/`: `aws` and `cloudflare`. A third costs a file, not a change to the
kit.

What a provider part holds, and nothing else (no script, no code):

| Field | Meaning |
|---|---|
| `tool` | the command family the project runs (OpenTofu for aws and cloudflare; a vendor's CLI for rented compute) |
| `plan_cmd`, `apply_cmd`, `read_cmd`, `drift_cmd`, `cost_cmd` | command templates with a closed set of placeholders the kit fills (an environment, a plan file, a resource id); no model text can reach a command |
| `reader` | how the tool's own output maps onto the kit's small **change list** `[{kind, name, action: create/update/delete/replace/scale, per_hour, store: yes/no, widens: yes/no}]` (paths into the tool's JSON; unknown means unknown) |
| `credentials` | the secret NAMES it needs, for `plan` and for `apply` (a provider with one key for both says so: `scope: single`) |
| `destroy` | which actions count as removing something (delete, replace, scale to zero) |
| `refused` | the resource types that are data stores, and the ones that widen access (today's I4 list, now data per provider) |
| `lint` | what a change to its files may not contain (today's I2 list for OpenTofu: provisioners, `external`, `http`, unpinned sources, a moved backend) |

**What in I1..I13 changes, and what stays.**
- I1 (settings): the three commands default from the provider part and stay overridable; a new `infra_providers` lists
  the parts in use.
- I2 (lint): becomes the part's `lint` list; the lint runner stays generic.
- I3 (the plan reader): reads the change list through the part's `reader`; the plan words, the unknown rule and the
  `tree_read` rule are unchanged.
- I4 (the refused list): the list moves into each part; the rule that decides (a data store removed or replaced, access
  widened, an unknown type removed or replaced: a second, separate yes) stays in the package.
- I6 (apply secrets): the service kind `infra` names a provider; the apply still gets only that environment's apply
  secrets.
- I8 (drift), I9 (spend): call the part's `drift_cmd` and `cost_cmd`.
- I10, I11 (roles, documents): the AWS role template moves into the AWS part's documents; the rule that an infra card
  only writes the plan's files stays.
- Stays unchanged: approval bound to the plan's hash; apply only on the checks machine with that environment's secrets;
  scrubbing; the second yes; a halt stops plan and apply; the repair card for a failed apply; the drift card once per
  run; the spend limit; no agent holds a key; the owner approves every apply in the first version.

### A shipped third part: a GPU rental marketplace (the one-key case)

So that the owner's case works from a shipped file and not from a promise, the kit ships a third example part beside
`aws` and `cloudflare`: `gpu-rental-example`, for a rental marketplace of the kind of Vast.ai (RunPod is a second
example of the kind). It declares `one_key: true` (section 3), `kind: rented-compute`, and the five command templates
(`plan_cmd` is the kit's own diff, `read_cmd`, `apply_cmd` for create and for destroy, `cost_cmd`) over the provider's
command-line tool. **Not verified.** In the session that wrote this design the providers' public documentation could not
be reached (both hosts refused to resolve), so nothing below is taken from their documentation. From general knowledge
only, and to be checked before the part is written: the marketplace publishes a command-line tool; it has commands to
search offers, create an instance from an offer, list one's instances, destroy one by id and show an account's charges;
some commands may print machine-readable output; an account has one key. Not known, and each must be read from the
documentation before the part holds a command: the exact command names and flags; how the key is given to the tool;
whether an instance carries a label the kit can set and read back (the whole of the "everything is labelled" guard rests
on it, and if there is none the part must record the kit's own ids in a file and say so); the billing step (per second,
minute or hour; storage billed while stopped); whether an instance can be taken away from the user; whether the usage
read lags. The part is marked "not run against a real account" until the real run, in `factory pack check` and on the
page.

## 2. Security scanners as gates

A scanner (a dependency scanner such as Snyk or its like, a code scanner, a container scanner) is a **gate profile**,
the same kind of file as a test runner's, with one addition.

- **Reading the result: three states, as for tests.** The profile says how to start the scanner and how its report is
  read: `found`, `clean` or `did not run`. `Did not run` is anything else: no token, no network, a timeout, a crash, a
  report the profile cannot read. It is never read as clean, and a landing waits on it exactly as it waits on a test
  that did not run. The profile is proved at the landing step with two recorded outputs (one with findings, one clean)
  that it must read right.
- **What blocks and what is only shown.** The profile (approved by the owner like any profile) names `block_at` (a
  severity). A finding at or above it that is not in the baseline blocks the landing; below it, it is shown on the page
  and blocks nothing.
- **The baseline, so day one is not a wall.** `.factory/baselines/<scanner>.json` holds a fingerprint of each finding
  that exists today (the scanner's rule id, the file, a hash of the matched text). It is created and changed only by a
  change of its own that the owner approves on the page, like the closed paths: a builder cannot touch it (the merge job
  refuses a pull request that edits it). The page shows its size and the worst finding in words, never the list. It only
  shrinks by itself (a fixed finding leaves it); nothing is ever added to it without the owner.
- **Findings in plain words.** "Your change adds a library with a known attack (one serious problem; the fix is version
  2.3 of `<library>`)." The scanner's own text is scrubbed and fenced, never pasted as the machine's words.
- **The token lives only on the checks machine.** The scan is its own phase, apart from the sandboxed test phase: it
  runs on the checks machine with the scanner's token from `secret_cmd` in that phase's environment only, with the
  network open to the scanner's named host and no other; no agent run ever sees it. Where the scanner is down, the
  landing waits with the sentence "the scan did not run: <why>"; the owner's only way past is a record for that exact
  version ("land this one without the scan"), never a setting that turns scanning off.
- **Where in the pipeline.** Dependency and code scanners: a gate on the landing. A container scanner needs the built
  image: it is a gate on the promotion to production (after staging), not on the landing. A secret scanner is the leak
  scan the kit already has.

## 3. Rented compute (the dangerous one)

Hourly machines for models (inference pods, GPU hosts on marketplaces such as Vast.ai or RunPod) cost money every minute
they live and can be made, scaled and destroyed by a command.

**The shape.** A file in the project, `infra/compute.json`, says the **desired state**: `[{name, provider, kind, gpu,
count, max_price_per_hour, image, env names (never values), lifetime_hours}]`. An agent may write it, in a pull request,
like any infra card. The kit reads back what is alive with the provider part's `read_cmd`, computes the difference
itself, and shows the owner a **plan**: what it would make, scale and destroy, the cost per hour of each and of the
whole, and what 24 hours would cost. The owner approves that exact plan (a record for `compute/<card>/<plan hash>`; a
changed plan voids it).

### What stands between a mistake and a bill, and what does not

These are separate guards, and each covers a different failure. The ceilings and the read-back cover a plan that is
wrong; the labels and the unplanned report cover a machine nobody planned; the kill switch covers the owner's own
decision to stop; the cap policy covers a day's cost that is rising.

1. **Ceilings in the settings** (read from main, changed only by the owner): `compute_max_machines`,
   `compute_max_per_hour`, `compute_max_per_day`. The apply refuses any plan whose result, counted from what is ALIVE
   (the read-back) plus what the plan adds, would pass them, whatever the owner approved. Money spent today comes from
   the provider's usage read; if it cannot be read, creates are refused (fail closed).
2. **Apply only on the checks machine**, only the saved plan whose hash was approved, with the provider's key that
   exists only there. No agent holds a key; the command templates take no model text.
3. **A read-back after every apply.** What the provider says is alive must equal what the plan said; a difference is a
   page item at the top and a repair card by the existing rule.
4. **Everything is labelled.** Each machine the kit makes carries the project and the plan hash. A machine alive that no
   approved plan names is **reported at the top of the page** with its cost per hour and "made by someone else or by an
   old plan"; the kit **never destroys it by itself**. One press (an owner record for that machine's id) destroys that
   one.
5. **A kill switch.** A file the owner can drop on the checks machine (`.factory/state/compute-stop`), and the same as
   an owner record the page offers ("stop all new compute"), blocks every create and every scale at once. Creates happen
   only inside a pass and a pass reads the switch first, so nothing is made between passes. Destroying stays allowed
   (and one press on the page destroys everything the kit labelled, as an owner record).
6. **The cap policy** `compute_on_cap` (ruled): `alert` is the default and means the page says so at the top and the kit
   refuses further creates; `destroy-to-cap` exists only if the owner writes it in the settings (the newest labelled
   machines are destroyed until the day's cost is under the cap), and the page says in plain words what it will destroy
   before it is ever switched on. It is the only destroy the kit ever does on its own, and only because the owner wrote
   it.
7. **A machine passed its planned lifetime** is a page item with the cost so far and one press to destroy; it is not
   destroyed by the kit.
8. **Reads stay allowed while a halt or the kill switch is on,** but not from anywhere: `factory compute status` (what
   is alive, what it costs per hour, what was spent today) is read-only and works with the read key. For a provider with
   `one_key: true` no command of its part runs off the checks machine, status included: the roster and the page show
   what the checks machine last read and when ("as read by the checks machine at <time>"), and say so.

**What still gets through, plainly.** Usage that is read late: the day's cost can lag the real bill. A kill switch that
acts at the next pass: nothing is made between passes, but a machine already alive keeps costing until someone destroys
it. A provider that bills by the minute before the read-back: a machine that was created and is gone again before the
next read is paid for and never seen. A one-key provider's key, which can make and destroy, held on the checks machine:
the guards above limit what the kit does with it, not what a person with the machine can do. The design does not promise
that money cannot be spent; it promises that each of these is said, and that nothing the kit does is outside an approved
plan, an owner's record and the ceilings.

**What the kit will NOT do:** schedule or autoscale machines on its own; pick a provider or a price; re-create a machine
a marketplace took back (it says "gone" and waits for a new plan); manage a model's weights or data; destroy a machine
it did not label.

**A provider with one key only** (the rental marketplaces give one key per account; refusing them would leave out the
case the owner asked for). Ruled: the provider part declares `one_key: true`; for such a provider the plan's read-back
runs on the checks machine too, not only the apply, so the key exists in exactly one place and no agent, and no step on
the owner's computer, ever holds it; the kit refuses to run any of that part's commands anywhere but the checks machine
and `factory doctor` says so in words. The protection is then the checks machine alone, plus the ceilings and the kill
switch.

## 4. How (2) and (3) meet wave 22

- **The inbox:** "we need a GPU box for the evals" said in any chat is an inbox item; the classifier proposes the kind
  "infrastructure request"; the owner confirms; it becomes an infra card that edits `infra/compute.json`. Nothing is
  made by being said. A scanner finding is not an inbox item: it is a gate result on a change.
- **Roster (W22-M2):** lists what is alive (from the read-back) with its hourly cost and which plan made it, and each
  scanner gate's last state; unplanned machines come first.
- **Controls (W22-M3):** the kill switch is a control record of the same kind; a halt stops plan and apply, never reads.
- **Hand-over (W22-M4):** lists live compute, unplanned machines, open baselines and scans that did not run.
- **Digest (W22-IN13):** one more clause: "compute: 2 machines, 0.80 an hour, 6.40 today of 20".
- **Page:** over-ceiling, unplanned machines and a scan that did not run are first items, each with what to do.

## 5. Tasks (each tested through the real entry with stand-ins, never a network)

Stand-ins: a "rental" CLI in `tests/fast.py`'s style that keeps its machines in a file (list, create, destroy, usage)
and a scanner stand-in that prints a recorded report. Every task has a removal proof, "demo ok" and a reviewer who is
not its builder.

- **W23-P1.** The provider part: format, reader, limits, the proof at the landing step with a recorded plan and a
  recorded read-back; checked by `factory pack check`; `aws` and `cloudflare` shipped; W22-I1, I2, I3 and I4 read
  through it. Test through `factory pack check` and the merge job's landing step: a third provider added as a file only
  works with no change to the kit; a part whose reader reads its own recorded output wrong does not land; a field the
  reader does not know stays "unknown" and is never read as fine. Removal proof: the landing proof removed lets the
  wrongly reading part land.
- **W23-P1b.** The shipped example part for a GPU rental marketplace (`gpu-rental-example`, `one_key: true`). The first
  step is to read the provider's public documentation and write down, for each command the part holds, the page it came
  from; a command with no page is not put in the part. The part is proved at the landing step with recorded output that
  the builder takes from the real tool's own documentation or a real run, never invented, and is marked "not run against
  a real account" until a real run. Test with the rental stand-in: the part's templates run against the stand-in's list,
  create and destroy; the one-key rule refuses them off the checks machine; the page says "not run against a real
  account". Removal proof: the one-key check removed runs a command on the owner's computer.
- **W23-P2.** `infra/compute.json`: the schema check (no free text reaches a command; environment names only, never
  values) and the diff against the read-back. Test through the merge job's grade of a pull request that edits the file:
  a field holding free text, a value in place of a name, or an unknown provider is refused with the line; a good file
  gives exactly the creates, scales and destroys that differ from the stand-in's list. Removal proof: the free-text
  check removed lets a planted shell fragment reach the command template in the test.
- **W23-P3.** The compute plan words (what is made, scaled and destroyed, the cost per hour of each and of the whole,
  the cost of 24 hours), the approval bound to the plan's hash, and the form for a page with no buttons. Test through
  the machine's pass and the page: press, change the desired state, next pass: the press is not used and the page says
  why; where there are no buttons the item shows the one command to copy. Removal proof: the hash left out of the item
  name applies a changed plan.
- **W23-P4.** The ceilings (machines, money per hour, money per day), counted from what is alive plus what the plan
  adds. Test with the rental stand-in holding 2 machines and `compute_max_machines` at 2: an approved plan that adds one
  is refused with the numbers in words; a plan that would pass the per-hour or the per-day ceiling is refused; usage
  that cannot be read refuses a create. Removal proof: count from the plan only and the 2-machine test fails.
- **W23-P5.** The apply on the checks machine only, the labels, the read-back after every apply, and a mismatch giving
  the page item and the repair card. For a provider with `one_key: true` the plan's read-back also runs only there.
  Test: a one-key provider's plan asked for on the owner's computer is refused in plain words and doctor says why; the
  same plan on the checks machine runs and the stand-in's machines carry the project and the plan's hash; a stand-in
  that creates one machine fewer than planned gives the page item. Removal proof: the check removed lets the owner's
  computer run it; the read-back removed leaves the missing machine unreported.
- **W23-P6.** Unplanned machines: a machine alive that no approved plan names is reported first on the page with its
  cost per hour and never destroyed by the kit; one press (an owner record for that machine's id) destroys that one.
  Test: the stand-in holds a machine with no label; three passes report it and destroy nothing; the press destroys that
  one and no other. Removal proof: a pass that destroys what it did not label makes the test fail.
- **W23-P7.** The kill switch (a file on the checks machine and an owner record): no create and no scale; destroy stays
  allowed; a pass reads it first. Test: with the file present an approved create is not made and the page says why; with
  the owner record the same; with neither it is made; a destroy still runs under both. Removal proof: the read of the
  switch removed makes the create.
- **W23-P8.** `compute_on_cap` (alert by default, and then further creates are refused; destroy-to-cap only when the
  owner set it, and the page says in plain words what it will destroy before it is switched on), and the over-lifetime
  page item. Test: the day's cost passes the cap with the default: the page says so at the top, nothing is destroyed and
  the next create is refused; with `destroy-to-cap` set the newest labelled machines are destroyed until the cost is
  under the cap and no unlabelled machine is touched; a machine past its planned lifetime is a page item and is not
  destroyed. Removal proof: the default changed to destroy makes the first case fail.
- **W23-P9.** `factory compute status` and the roster, digest and hand-over lines. Test through the real command and the
  page: it lists what is alive with its cost per hour and what was spent today; for a one-key provider asked on the
  owner's computer it shows the checks machine's last read-back with its time and starts no provider command there; the
  roster rebuilt from the provider with the local records removed lists the same. Removal proof: the one-key guard
  removed runs the provider's command on the owner's computer.
- **W23-P10.** The scanner profile: report reading (found, clean, did not run), `block_at`, proved with two recorded
  outputs. Test through the merge job's grade with a scanner stand-in: a report with a finding at or above `block_at`
  blocks the landing; below it is shown and blocks nothing; no token, a timeout, a crash or an unreadable report is "did
  not run" and holds the landing, never clean. Removal proof: reading "did not run" as clean lets the landing through.
- **W23-P11.** The baseline: owner-approved fingerprints, builder edits refused, shrink-only, the page counts it in
  words. Test: a change that edits the baseline file is refused by the merge job; findings in the baseline do not block;
  a new one does; a fixed finding leaves the baseline and the next scan cannot put it back without the owner; the page
  says the count and the worst finding, not the list. Removal proof: the refusal of a builder's edit removed lets a
  builder baseline a finding.
- **W23-P12.** The scan phase: the token only on the checks machine, the network only to the scanner's host, did-not-run
  never clean, the owner's per-version exception record. Test: the stand-in records its environment and its network: the
  token is present only in the scan phase and absent from the test phase and from every agent run; a host other than the
  scanner's is refused; the exception record for one version lets that version land and not the next. Removal proof: the
  token in the test phase's environment fails the canary check.
- **W23-P13.** The container scanner as a gate on promotion (staging to production), not on landing. Test through the
  release path: a finding at or above `block_at` in the staged image stops the promotion and not the landing; a scan
  that did not run stops it too. Removal proof: the gate moved to the landing fails the test.
- **W23-P14.** Findings in plain words, scrubbed and fenced. Test: a report whose text carries factory marks or a secret
  is shown in the kit's words, scrubbed, and never as the machine's own mark (the forged-text attack of
  `test_attacks_sf8` run on a report). Removal proof: the fence removed lets the planted mark through.
- **W23-P15.** The joins: the inbox kind "infrastructure request", the roster, the controls, the hand-over and the
  digest. Test through the pass and the page once wave 22's managing layer is on the branch: a request said in a chat is
  an item, confirmed, becomes an infra card and creates nothing by itself; the roster lists live compute first when it
  is unplanned; the kill switch is a control record; the digest carries the money clause. Removal proof: the join
  removed leaves the item out of the roster.
- **W23-P16.** One demo step through the walk with the rental stand-in and the scanner stand-in: a plan, an approval, a
  create, a read-back, an unplanned machine reported, the kill switch dropped, a scan that did not run holding a
  landing. Test: "every step is done" on the merged tree; removal proof: any guard removed fails its step.

**What only a real account can show:** the real marketplace CLIs' outputs and their price meaning (bid, on-demand,
interruptible); start-up latency and billing granularity (per minute or per hour); a machine that vanishes; a single-key
provider's real limits; the usage read's accuracy and delay (the day's cost can lag); real scanner reports (formats
change with versions, so baseline fingerprints may churn); the scanner's network needs; rate limits; whether the checks
machine's hourly wake is quick enough for the owner's wishes (the kill switch holds from the next pass, and creates
happen only inside a pass).

## 6. Size

About 40 core lines (the ceiling settings and their checks in `common.py`, one call each in the pass for the scan phase
and the compute read-back, the page's first-line hook for unplanned and over-ceiling). Packages beside the core: the
provider part's loader and reader in the existing pack reader (about 150 lines, against that package's own ceiling),
`scripts/infra/` grows by about 500 (provider reading, change list), and two new packages: `compute` (about 600: desired
state, diff, ceilings, labels, read-back, kill switch; first ceiling 700) and `scanners` (about 450: report reading,
baseline, plain words; first ceiling 550). Each ceiling is decided at its first landing.

## 7. Left out, and said so

Kubernetes operators; cost optimisation (choosing a cheaper machine, spot bidding); compliance reports; autoscaling;
managing a model's weights; choosing a provider.

## 8. Ruled by the coordinator (were the two open questions)

(a) The cap never defaults to destroying: the default is alert and refuse further creates; destroy-to-cap only when the
    owner writes it, and the page says what it will destroy before it is switched on. (b) A one-key provider is not
    refused: the plan's read-back and the apply both run on the checks machine, the provider part says `one_key: true`,
    the kit runs none of its commands off the checks machine, and doctor says so.
