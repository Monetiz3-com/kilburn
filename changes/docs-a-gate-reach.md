### Changed
- Step 8's "who" no longer says the gate runs on a machine the builders cannot touch: it runs in a clean copy of the
  exact version, on the checks machine when the checks run there. With the default (`checks_on: runner`) it runs on
  the owner's computer, where practice-mode builders run as the owner's user. Changed at its source,
  `docs/flow-proof.json`, with `docs/FLOW.md` written from it, and in the Master PRD, the README and the long form.
- The long form's gate step says only a separate checks machine is out of the builders' reach in practice mode (in real mode the builders run in a container).
