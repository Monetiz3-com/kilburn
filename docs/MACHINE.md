# The checks machine in your cloud account

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

This page takes you through setting up Kilburn's checks machine in your own cloud account. **This document and
`cloud/machine.json` have not been run in a real account.**

## Before you start

The template and this page were written and tested against stand-ins only, so treat the first set-up as a trial: read
each setting below, check it against your provider's own documentation, and expect to correct some of it. Have ready:

- an account with the provider, and a private network with outbound access, with its network and subnet ids;
- a machine image with `git`, Python 3 and the provider's command line, and its id;
- the commit or tag of the kit to run, a container image pinned by digest, and a secret in your secret store that holds
  the token that lands work;
- the sign-in identities of the owners, the name of the header your sign-in sets, a monthly spend limit and an address
  for the spend alert.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

The template is for the largest common provider (written as a CloudFormation template). It sets up, once, in your own
account, the machine that tests every change and lands the approved ones, with nothing for the internet to connect to.

## 1. What it makes

1. **One machine, with no way in.** No inbound rule, no public address, no key pair. It reaches out to GitHub and to
   your own storage, and nothing can reach it. (Put it in a private subnet that has outbound access.)
2. **The machine's own role.** It can read the record store, write the page data, and read secrets whose names start
   with the prefix you set. It can take the staging or production role and nothing else. It holds no release
   permission itself.
3. **A staging role and a production role,** used only by the release step. The template creates them empty on purpose:
   you add what your project needs to deploy to staging, and separately to production. Nothing else can use them.
   The two-family rule for a risky change reads the family each review carries in its first line, so it needs nothing
   shared between the runner's computer and this machine but GitHub.
4. **Two private stores.** One holds the owner's approval records, one holds the page data (`page.json`). Neither is
   public.
5. **The approval function.** A small function with a role that can only write one record file and read `page.json`.
   Its code is `cloud/approve_handler.py` (the rules) and `cloud/approve_lambda.py` (the thin cloud wrapper).
6. **A timer** that switches the machine on every hour (you can change it). The machine starts the loop
   (`factory machine --loop`) and switches itself off when the loop exits, which it does when it has had nothing to do for
   the idle time in your settings. A change that waits for you is not something to do: it costs nothing while it waits.
   A hard limit (`MaxRunMinutes`, 120 by default) switches it off whatever it is doing. Both run on every boot, not
   only the first: the template installs them in the image's per-boot folder, because the timer starts a stopped machine.
7. **A spend alert.** You give the most you are willing to spend in a month (`MonthlySpendLimit`) and an address
   (`AlertEmail`); you are told when the forecast passes 80 percent of it and when the bill passes it.
8. **The page behind your sign-in.** See "What you set up yourself".

## 2. A real project whose agents run on your own computer

Real work runs its agents in a container, unless the owner records that they run on this computer: `sandbox.where`,
`container` by default or `this-computer`. The owner records it with their own command,
`python3 $KIT/scripts/factory.py choose where this-computer`, which shows what it means and opens one settings change
only after they type the words `this computer`; it lands when they approve it on the page, like any settings change.
Set-up offers the same question when real work names no container. Only the value on `main` counts: a file in a
working copy chooses nothing.

The choice is about where the agents run. It does not change how this machine grades: a separate checks machine
(`checks_on: machine`) grades a change only behind its container wrapper, whatever is recorded, and with no
`FACTORY_GRADE_WRAPPER` there nothing is graded. Only checks that run on your own computer, already within the agents'
reach, may grade a change without one.

`factory doctor` and the runner, at every start, say plainly what follows from the choice, in five sentences:

- "Agents run on this computer, with the reach of your account (your files and sign-ins)."
- "An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write the runner's own notes on a card, such as attempt counts; it cannot approve or land work."
- "Your approvals are signed by the approval function, so an agent here cannot make one." (with a signing key) or
  "Your approvals are not protected from the agents here: no signing key is set."
- With `checks_on: machine`: "The checks run on a separate machine, in a container: the token that lands work is not on
  this computer." and "The tests of a change run on that machine, behind its container wrapper."
- Otherwise: "The checks run here, as you: the token that lands work is on this computer, so a test can read it.", then
  "The tests of a change run behind your wrapper, which the kit has not proved." when `FACTORY_GRADE_WRAPPER` is set
  here, or "The tests of a change run as you here and are not isolated from each other." when it is not.

The recommended shape: agents on your computer, the checks and the signing of approvals on this machine, so the
landing token, the signing key and every test of a change stay off your computer. The machine still needs the steps
below that the template leaves to you.

## 3. Set-up, in order

1. Create a private subnet with outbound access, and note its network and subnet ids.
2. Zip `cloud/approve_handler.py` and `cloud/approve_lambda.py`, upload the zip to a store you own.
3. Choose the machine image (`ImageId`) yourself: a Linux image with `git`, Python 3 and the AWS command line. The
   template installs the container tool when it is missing, but not those.
4. Create the stack from `cloud/machine.json`, filling its parameters (network, subnet, image, the owners' sign-in
   identities, the sign-in header name, the spend limit and the alert address), and four more: `KitAddress`,
   `KitVersion` (one commit or tag, never a branch), `ContainerImage` (pinned by digest) and `LandingTokenSecret` (the
   NAME of the secret that holds the landing token).
5. Store each secret yourself, in your own terminal, with the command `factory doctor` prints for it. Never paste a
   secret into a chat or a file.
6. **The template's start-up script does this at every start:** installs a container tool when there is none, puts the
   kit at `KitVersion`, pulls `ContainerImage`, sets `FACTORY_GRADE_WRAPPER`, reads the landing token from the secret
   store by its name, runs `factory machine --once` and prints what it said, and only then starts the loop. The
   wrapper it sets is the one below. Before it lets a change be graded, the kit runs one small program through the
   wrapper and refuses if the container mounts more than the work folder, runs as root, holds extra capabilities or
   has switched its confinement off (`doctor` says the same). The tests of a change run with no network inside it:
   one that needs its dependencies has them in the image or its cache.
7. On the machine, `factory doctor` says each step still missing, in a sentence of its own: no container tool, the
   image not pulled, the kit on a branch and not a version you pinned, no landing token.
8. Add the staging and production permissions to their roles.
9. Run `factory machine --once` on the machine by hand and read the result before you let the timer run it.

The wrapper the template sets, which passes the check above:

```
["docker","run","--rm","--network","none","--user","65534:65534","--cap-drop","ALL","--security-opt","no-new-privileges","--read-only","-v","{work}:/work","-w","/work","<ContainerImage>"]
```


## 4. A new machine keeps the halts

A halt does not live on the machine's disk, so a machine rebuilt from nothing is halted as the old one was. Before
each pass lands anything, the machine reads the halts' marks on the page issue: a halt GitHub knows is written back to
the machine's files, and a halt only its files know (the landing halt it raises when `main` was not what was checked)
is written to GitHub at once. If the marks cannot be read, the pass lands nothing and says the halts on GitHub cannot be
read. How a halt is raised and lifted is in [the runner's page](RUNNER.md#halts-and-one-runner-per-project).

## 5. What you set up yourself

- **The sign-in in front of the page and the function.** The template makes the function reachable only with a signed
  request and keeps both stores private, so nothing is public until you attach your sign-in. Which service you use, and
  the name of the header it sets to the verified person, are yours to choose and to check: the function trusts that
  header and nothing in the request body.
- **Outbound access for the machine** (a gateway or similar), because the template does not create one.
- **The permissions of the two release roles.**
- **The folder for hidden checks.** The template makes `/var/lib/factory/hidden` (empty, closed to other users) each time
  the machine starts, because a named folder that is missing stops every grade of a change that adds or fixes behaviour
  (a deleted folder must never read as a pass). On a machine you made yourself, run `python3 scripts/factory.py hidden
  init` there once; `doctor` run on the machine says whether the folder is there and how many checks it holds (run anywhere else it says the
  folder is not on that computer, which is no fault). The folder belongs to root: if `hidden_sync_cmd` copies in as another
  user (rsync over ssh, for example), give the folder to that user once with `chown`.

## 6. Settings to check on first use

These are named settings because the author was not sure of the exact provider behaviour: the identity header name
(`IdentityHeader`), the function's request and response shape (`cloud/approve_lambda.py`), the timer's way of starting
the machine (the `WakeTimer` target), the exact managed policy used for the function's logs, and the machine image
needs. If one of them is wrong the machine stays off or the button refuses; nothing becomes open.

## 7. What the test guards

`tests/test_cloud_template.py` reads the template and refuses it if any rule lets traffic in, if the approval
function's role can do more than write records and read the page data, or if the machine's role holds a release
permission directly. It runs on every change to the template; it does not replace reading the template yourself.

## If something goes wrong

- `factory doctor` on the machine says each step still missing, in a sentence of its own (step 3, item 7): start there.
- If the machine stays off or the approval button refuses, look first at the settings named in step 6; nothing becomes
  open when one of them is wrong.
- A change that is not graded because no container wrapper is set is the kit failing closed, not a fault (step 2).
- If the pass lands nothing and says the halts on GitHub cannot be read, see step 4.

## Next

- How a halt is raised and lifted: [the runner's page](RUNNER.md#halts-and-one-runner-per-project).
- Every setting of the machine, with what a wrong value does: [SETTINGS.md](SETTINGS.md).
- What only a real run can show, this page's template included: [REAL-RUN.md](REAL-RUN.md).
