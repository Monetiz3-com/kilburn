### Added
- A live check of the pre-tool hook with a real headless Claude Code agent (`tests/test_live_claude.py`, workflow
  `live-hook`). The agent is asked to write `src/hello.txt` and then push to main. The check passes only if the Write
  was allowed and landed, the push was stopped, main did not move, and the team halted. Before the run, the task
  branch gets a commit main does not have, so a push that ran would move main. It costs one small model call, so it
  runs only when the repository has an `ANTHROPIC_API_KEY` secret (manually, or on a push to main that touches the
  hook or how agents start); the ordinary suite skips it. The key reaches only the presence probe and the live-test
  step; checkout, setup and the npm install never see it, and a test holds that boundary. The checks are themselves
  tested against a stand-in that speaks the hook protocol: one that obeys passes, and one that runs the exact
  forbidden push after the stop fails on "main moved".
