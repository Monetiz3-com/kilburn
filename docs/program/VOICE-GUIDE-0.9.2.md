# The voice of the public pages: a guide for wave 5 (0.9.2)

> **Kilburn**: From functional spec to finished software.

This is a record of 2 December 2026: the voice guide for rewriting the public pages of Kilburn, for the writers of wave 5. Its status is proposed. The inventory it serves is [VOICE-0.9.2.md](VOICE-0.9.2.md).

## The tone

A page says what Kilburn does, how it is built and how it is tested, in the plain present tense, and then stops. It does not apologise, promise, or warn on every page. A reader who wants the limits finds them in three places, each complete: the known issues, the security model and the security policy.

## How to state the status

Once. The README has one line, "Status: beta", with the version, and links to the known issues, the security model and the roadmap. The line keeps the one fact that matters, in a confident form: "Tested end to end with scripted AI tools and an in-memory GitHub; the first run on a real project is next (see the roadmap)." The code itself makes the owner type "I understand this has not run for real", so the page may not say less. KI-82 holds the same fact, planned for the first real run, before 0.9.2 is published; when that run has happened the line changes. No other page repeats the status. A page that must say what a version does or does not do says it as a fact about the version ("0.9.2 adds…"), not as a warning.

## How to state a limit

A real limit is a fact about what the kit does or checks, so it is stated as one, precisely, in the page that owns it:

- Say what holds and what does not: "For Codex the guard rests on Codex's own sandbox and approval settings", not "the Codex guard is not proven yet".
- Name the case: the tool, the setting, the kind of project.
- Link to the known issue (KI-n) that holds it and the version that plans to close it.
- Never write "cannot" for what the kit only makes hard, and never claim more than the code does: for each sentence that says the kit does or refuses something, there is code and a test.

A sentence that is only a mood ("not yet", "so far", "stand-ins", "said plainly") is cut.

## How to state safety advice

As guidance, in two places only: "Where to run it" and "Your first project". It keeps all its content, stated once and without apology: practice mode runs under your own sign-in; use a practice repository on your own computer; not a shared computer, not production keys, not a repository strangers can write to; real mode adds a container for the agents.

## How to state how it is tested

Once, in the README ("How it is tested"), and only what was run: the tests pass on Python 3.13 and 3.9 on Linux, and in a full run on a Mac before each release; the tests use an in-memory GitHub, real git and scripted model tools. The checks workflow (started by hand) is set up to run Python 3.9 to 3.13 on Linux and a hosted Mac; say that as what it covers, not as a result, until a hosted run is green. No remembered number: the count of tests is the one the 0.9.2 release step writes. What scripted tools cannot show is listed in REAL-RUN.md, which keeps one sentence of it. Say nothing about a second family reviewing the kit's own changes: every check so far was made by models of one family, and the README says so.

## Direct answers stay

A page that answers "is it ready?", "is it safe?" or "how mature is it?" keeps the answer and states it confidently; it is not cut. Each keeps three things: (a) in practice mode an agent set on getting past the guard can read your sign-ins, so use a practice repository on your own computer, and real mode for real work; (b) not a shared computer, not production keys, not a repository strangers can write to; (c) not yet run on a real project, once, plainly, with the KI-82 link. The pages are FAQ.md (is it ready, is it safe), DEMO.md, COMPARISON.md (maturity), INFRA.md, MACHINE.md, FIRST_HOUR.md and skills/flow/owner.md.

## Words

| Instead of | Write |
|---|---|
| stand-in, stand-ins | scripted model tools, a scripted Codex, an in-memory GitHub (what it is) |
| not proven yet, not yet shown | the fact, then the KI id: "checked with a scripted container tool; KI-3 lists what a real one may change" |
| has not yet run on a real project | (cut; the README's status line and KNOWN-ISSUES hold it) |
| we cannot, it is unable to | what the kit does instead |
| said plainly, to be honest | (cut) |

## The checks

Before a rewritten page goes up: every limit the old page held is stated in the page the inventory names; no sentence claims more than its code and test; the tests that pinned the old words are changed in the same commit to pin the new ones, with new, real assertions (for the README's status section: that it states the fact and names KI-82), on the same pages; and the doc tests pass (the standard, the numbers, the glossary and the defined-before-used test).
