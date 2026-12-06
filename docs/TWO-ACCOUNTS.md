# Two GitHub accounts

> **Kilburn**: From functional spec to finished software.

This page gets the kit working with two GitHub accounts, for an owner who has two. Three accounts is the stronger
arrangement; two is the fewest the kit accepts. With two accounts, account two may be your own login in practice mode;
real work needs account two to be an account you do not sign in with yourself, because the machine holds its sign-in
(three GitHub identities in all: yours, and two that the machine and the agents hold). In practice mode with your own
login as account two, the reviewing agent and the account that lands work act as you on GitHub: you approve on the page
or by a typed command, never by a GitHub review, and an agent that set out to could act as you, so practice mode is a
net for mistakes.

## What changes

With two accounts, account one builds: it writes every branch and pull request of the factory's work. Account two
(in practice mode it may be your own login) reviews, lands, and may be the runner whose marks on the status page are believed. The factory's
reviews are posted under account two's name. What keeps reviewing and landing apart is no longer the account but the
powers of each key. Kilburn tests those powers before it starts, and again whenever a key changes. Three accounts is
the stronger arrangement, because then no key has to be trusted to be narrow.

An organisation may have to allow fine-grained tokens before you can make the keys below. That is not yet shown on a
real run.

Set-up's summary says this to you when the pool is two: "With two accounts the factory's reviews are posted under account two's name. The separation between reviewing and landing rests on the keys' powers, which Kilburn tests before it starts and again when a key changes. Three accounts is the stronger arrangement. An organisation may have to allow fine-grained tokens (not yet shown on a real run). When account two is your own login, a GitHub review from it never counts as your approval as the owner: you approve through the records (the press on the status page, or the typed command), never by a review. In practice mode account two may be your own login: the reviewing agent and the account that lands work then act as you on GitHub, and an agent that set out to could act as you, so practice mode is a net for mistakes. Real work needs account two to be an account you do not sign in with yourself, because the machine holds its sign-in."

## The setting

Set `accounts_pool` to `two` (the default is `three`: builder, reviewer and merger are different accounts). Only with
`two` may `accounts.merger` and `accounts.runner` be the reviewer's account. The builder must still be another account
than every other role, and a second reviewer (`reviewer2`), when you name one, must still be another account than the
reviewer.

## The three keys, and the runner's own

Make each a fine-grained token, for this repository only. Under "Repository permissions", tick exactly:

**Builder key** (account one, held by the building agents): Contents: read and write (it pushes `task/` branches).
Pull requests: read and write (it opens them). Issues: read and write (the cards' comments). Metadata: read.

**Reviewing key** (account two, held by the reviewing agents): Contents: read. Pull requests: read and write (a
review is a write on a pull request). Issues: read. Metadata: read. Nothing else: not Commit statuses, not
Administration, not Workflows, not Issues write (a label on a card is what raises a change's risk, and only an Issues
write can take it off).

**Landing key** (account two, held only by the checks machine's merge job, in `FACTORY_MERGE_TOKEN`): Contents: read
and write (it merges and brings a branch up to date). Pull requests: read and write. Issues: read and write (the
status page, the cards it opens, labels). Commit statuses: read and write (its grade). Administration: read (it
reads branch protection before it merges, and a read of protection needs it). Checks: read. Actions: read. Metadata:
read. It is never in an agent's or the relay's environment.

**The runner's own sign-in** (account two, on the computer that runs the runner): the runner reads the cards and
posts its marks with the `gh` sign-in of that computer, or with the key `tokens.runner` names. It makes branch
references (its claim on the project), writes issues and commit statuses and reads protection, so it needs the same
as the landing key bar the merge. It is held by the runner's process, never given to an agent, exactly as in three
accounts; it is not probed.

A classic token has broad powers; the reviewing key may not be one. Which permission each call needs is GitHub's
word, and it has not yet been shown on a real run (see REAL-RUN.md, item 81).

**Logins you already have.** When `gh` on your computer is signed in to both accounts, the builder key may be the
builder account's own sign-in (`gh auth token --user <builder login>`): Kilburn does not try the builder key's powers.
That sign-in reaches every repository the account can reach, though, so make the narrow key above when the builder
account can reach anything that matters. The reviewing key is never a `gh` sign-in: Kilburn tries it before any agent
starts and stops with "the reviewing key can do more than review". With two accounts signed in to `gh`, keep your own
login the active one (`gh auth switch` changes it): the runner reads and posts with the active sign-in, and with the
builder's it would act as the builder.

## What the reviewing key can still do

With Pull requests: write the reviewing key can, beside reviewing: label, comment on, close, re-open, retitle and
re-base a pull request, and dismiss reviews, including a person's request for changes. That is the power a review
needs and GitHub gives it as one. What it cannot do, and Kilburn checks: make a branch, post a commit status, write on
the status page. GitHub refuses it a change of the labels on a card (the key holds Issues: read only). And in any mode a risk
label on a card can be taken off only by an owner: the merge job reads the card's history, counts every risk label that
anyone added, and ignores a removal by anyone who is not an owner (it says so on the card, once). If a label on a card has no event of its own in that history (a label renamed at the
repository level, say), the pass waits with a sentence that names the label: take it off the card and put it back, which
makes the event the check needs; this is also the way to lower a risk label as an owner (take it off the card yourself). A label deleted at the repository level still counts on
the cards that carried it; the owner takes it off the card to lower it.

## What Kilburn tries, and undoes

Each machine tries the keys it holds: the reviewing key is tried on the computer where the reviewer runs, before any
agent starts there (a runner without the reviewing key starts no reviewer and says which variable to fill); the landing
key is tried on the checks machine, which lands and starts no agent; `doctor` and the end of set-up try what the
computer holds. The key must be able to read the code and the pull requests. It must be refused
three things, tried in this order: making a branch, writing on the status page, posting a commit status. A try that
GitHub lets through is undone at once (the test branch and the comment are deleted), and the tries stop there: the
status, which cannot be deleted, is tried only when the other two were refused. It is posted on main's newest commit,
which no pull request has as its head, under a name that says it is a test. Then Kilburn stops with: "the reviewing key
can do more than review: make a new one that may only read code and write reviews".

At the first set-up the status page does not exist yet: the settings may be written with two accounts, and nothing starts
(the runner, the checks machine, `doctor`) until set-up has made the page and the keys have been tried ("the page is not
made yet: finish set-up").

The landing key must be a key of its own, not the reviewing key's value. If GitHub cannot be reached, the key is "not
proven" and no agent starts until it has been tried.

A pass is kept on this computer against a keyed hash of the key (it reveals nothing of the key), so that the runner does
not try the key again at every pass; a changed key is tried again. The record is a file an agent could write in practice
mode, so it is trusted only on the computer where the reviewer runs, and it saves time and nothing more: `doctor` and the
checks machine try the keys they hold afresh. A fresh trial of the reviewing key at landing exists only when the checks
machine holds the reviewing key too. Kilburn recommends that: give the checks machine the variable of the reviewing key
(`FACTORY_REVIEWER_TOKEN`) as well as the landing key. Its one cost: one more secret sits on that computer. It is safe: the reviewing key can only read and review, so the
checks machine gains no power by holding it, and a reviewing key that was widened is then caught before a change lands.
Without it, an agent on the runner's computer that wrote the kept record in practice mode could keep a widened key
unseen until `doctor` is run there.
A card's history that lost its first page is noticed only through a label the card still carries.

## The owner's approval with two accounts

When account two is your own login, a GitHub review from it never counts as your approval as the owner: you approve through the records (the press on the status page, or the typed command), never by a review.

## Which tools will do the work, and what if one may not run

With two accounts the reviewing job runs on the second tool, by default Codex, under the reviewer's own key. A tool may run only where the guard for it has been shown working on a real run, or where the agents run in a container, or where the project reaches no cloud or server. Set-up asks this for each of the day's jobs (the plan's critique and check, the spec, its review, the build, its check and the review of the change) before it writes anything. If one has no tool that may run, it stops and names the job, the reason and the ways out that would make every job run: a container, your own typed record that nothing here reaches a cloud or goes live (bound to the exact text of the files that look like a deploy, and it names how many), or one tool for both jobs with one family allowed (the second pair of eyes is then the same model family). Doctor says the same, as a problem, and the hand-over of a card to the other family names what would work when it refuses. Nothing in this changes who holds which key.

## The honest limit

Account two, with the landing key, can push a commit onto the builder's branch and then approve it: nothing checks who
wrote each commit, only who opened the change. What stands against it is that the landing key is never given to an
agent (it is held by the merge job alone, and Kilburn tests that no agent launch and no relay session carries it).
A change to the settings is landed on the owner's own record, not by the check that a change was opened by the
builder: a settings change is the owner's. A change opened from a fork of the repository is not landed, in any mode. A settings change is separate: it lands
only on the owner's record for that exact head.
