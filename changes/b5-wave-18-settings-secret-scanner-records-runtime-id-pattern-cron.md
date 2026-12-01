# Settings: secret_scanner is a setting, and a name that must exist is judged against what exists

`secret_scanner` was documented and read by the code but missing from the defaults, so setting it made every command
refuse it as unknown; it is now a setting (auto, gitleaks or builtin). The documents test let a documented name through
if the code mentioned it, which is how it was missed; it now wants every documented name in the defaults, and a new test
wants every name the code reads from the config there too. In records mode an owner name that is an agent's login is a
problem in doctor, as it already was at the first approval. `sandbox.runtime` is judged once, in the settings check,
against the container tools the kit knows (`sandbox.RUNTIMES`), not three ways. An id pattern with a group of its own
is refused in set-up and in the settings check, because the plan wraps it in a group and the owner's would shift which
text is the id. A hidden-check proof reads a wave file by the one definition (`queue.is_wave_file`), so a data file such
as `budget.json` in the plan folder is no phantom wave. A schedule written with day names (MON-FRI) is priced, and one that
cannot be read says its cost cannot be worked out instead of "about 0 runs".
