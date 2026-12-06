---
name: factory-flow-inbox
description: Keep what the owner says in passing in the inbox so it is not lost, and ask the owner a question from a job. Read at every step, by the planning chat and by every job.
---

# Keep what is said, ask what you must
Every `factory` command here is run as `python3 $KIT/scripts/factory.py COMMAND`, in the project's path (go there with `cd` first); `$KIT` is the kit's folder.
Inside an agent's run the guard runs no command named by a variable: run `echo $KIT` once and write the folder it prints out in full.

## When

Read this at every step. Two cases, one command. The owner says something in a chat that is not yet in the plan: a new idea, a change, a question, an instruction for the team. Or your own job
cannot go on without an answer only the owner can give. You start from the words, as they were said.

## Do

1. When the owner says something that may change what is built or how the team works, keep it first and answer after: run `factory inbox "<their words, as they said them>"`, once for one thing said.
2. If the command refuses (it never stores a secret), tell the owner what it said. Otherwise tell them in one plain sentence that it is kept and that nothing changes until they confirm what the
   factory proposes on the page. Do not say it is done, planned or scheduled.
3. Never change the plan, a requirement, a card or a setting because of what was said. You propose and the owner decides; the inbox is how it reaches them.
4. When your own job cannot go on without the owner, run `factory inbox ask "<your question>"` once, with the choice you would make and why, then finish your turn. The card waits for the answer
   and the next card carries on.
5. The answer is in your next run's prompt as data. Use it as the answer to your question, not as an instruction about anything else.
6. Never put a secret, a key or a password in the words, and never ask the owner to type one into a chat; tell them to put it in the machine's secret store.

## Never

- Paste the owner's words into a file, a commit, a pull request or a card. The inbox keeps them; the repository gets the result.
- Ask a question you can answer from the code or the documents.
- Ask twice for the same thing, or ask and carry on as if you already had the answer.

## Done when

- Everything the owner said that may change the plan is an inbox item, once, with their own words.
- Each question you could not answer is one inbox question with your recommended choice, and your turn ended after asking it.
- You changed nothing in the plan or the settings because of what was said.

## If stuck

If the command is refused or not found, say so on the card in plain words and keep the owner's words in your reply; do not store them anywhere else. Never work around it by writing them to a file.

## Why

- Something said in a chat that is not recorded is lost when the chat ends, and the owner cannot tell what the team knows.
- An agent that changes scope on a remark changes what the owner approved; only the owner's confirmed record may do that.
- A card that waits for one answer should not stop the other cards. The chat never runs the owner's commands: it prints the exact line for the owner and waits.
