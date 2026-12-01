# Doctor says the nested builds the root build does not list

Set-up says which folders have a build of their own that the build above does not list (so the root's test command may not run
their tests, and the one gate guards them in name only). Doctor now says the same sentence on every run until a gate of its own
covers the folder, so a nested build is never counted as guarded in silence after set-up. A test runs doctor on a plain root
with a nested package and sees the sentence, then gives the folder a gate and sees it gone.
