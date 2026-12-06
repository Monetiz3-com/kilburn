`run` and `machine` now refuse on fifteen more signs of a shared build server in the environment (GoCD, Bamboo, Bitrise,
Harness, JetBrains Space, Gitea and Forgejo actions, Taskcluster, Expo, Azure DevOps, Netlify, Vercel, Screwdriver,
Nevercode, Heroku CI), each with a test. A sign that holds nothing, `0` or `false` refuses nothing, and a variable an
owner's own computer may set (`BUILD_NUMBER`, `BUILD_ID`) is still not a sign.
