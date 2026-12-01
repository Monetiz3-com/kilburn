Packs now call their parts by the word "servers" (the recipes for servers a test needs), and the code that owns a part
(servers, test-runner profiles, skills, conventions, the glossary) registers itself with the pack reader, giving its
check, the commands it would run and, for servers and profiles, a proof. A pack change that adds or changes a server or
a test runner lands only if its proof holds, and says why in plain words when it does not. The three packs the kit ships
now each carry an example server. The reader names each file it left out and why.
