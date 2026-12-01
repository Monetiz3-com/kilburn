On a Mac, Claude Code keeps its sign-in in the Keychain, so it can be signed in for the owner and still give an agent's own
folder nothing. The check before set-up now says so in plain words ("signed in for you", then what to do: make a token in the
owner's own terminal and give it to the runner, never typing it into a chat); doctor's probe says the same instead of
telling the owner to sign in again, and so does the page when a card waits for the sign-in. Codex is told where its sign-in
is kept. An agent is given the token when there is one, and nothing else of the owner's sign-in. A Node project that uses
bun has its tests run by `bun run test`, because `bun test` is bun's own runner and ignores the script. The first-hour page
has the Mac case.
