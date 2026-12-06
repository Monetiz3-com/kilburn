# Infrastructure: what the factory does with AWS and Cloudflare, and what you approve

> **Kilburn**: From functional spec to finished software.

This page gets you, in plain words, what the factory does with the cloud resources your project runs on (servers,
databases, buckets, DNS records), what only you can approve, what is refused outright, and the one-time set-up, for the
owner. **The role template `cloud/infra-roles.json` and this page have not been run in a real account.** They were
written and tested against stand-ins only. Treat the first set-up as a trial: read each role against your provider's own
documentation and expect to correct some of it.

## What the factory does

1. **The change is code, in a folder of your project.** Infrastructure is described in files under `infra/` (the
   folder the setting `infra_dir` names), in OpenTofu's format; Terraform's works the same. A change to it is a pull
   request like any other.
2. **The agent that writes the change holds no credential and applies nothing.** It works in its sandbox, which has no
   sign-in to AWS or Cloudflare, and can only format and check its files offline. It never plans against your real
   account and never applies.
3. **The checks machine plans, with a role that can only read, on the factory's own pull request.** For each pull
   request that changes `infra/` it runs the project's plan command (`infra_plan_cmd`) in a clean checkout, with the
   read-only role, and saves the plan. The plan and cost commands run only behind the checks machine's container
   wrapper, because the code of a change must not run without it; with no wrapper set, nothing runs and the page says
   why.
4. **The page tells you the plan in words that come from the tool's own reading of the saved plan (`infra_show_cmd`),
   never from the agent or a file the change wrote:** what would be made,
   changed and removed, the names of what is removed or replaced, and the cost when `infra_cost_cmd` gives one (without it, every kind of resource the reader does not know that a plan newly makes asks the second yes). Anything
   the reader does not understand is named as unknown, and an unknown counts as needing you.
5. **You approve the plan, once, with one button.** The approval is for that exact plan. If the plan changes, even by a
   word, the old approval is void and the page offers the new plan.
6. **The checks machine applies only that saved plan, after the change has landed and before the project's own staging
   step,** with the apply role. The kit applies infrastructure once, at the step before staging, to the one account the
   command names; it does not apply it again at production: a project with a separate production account runs that
   through its own production_cmd. If the account changed since the plan, the page says: "the account changed
   since the plan, so nothing was applied: a new plan <hash> was made and needs your yes": the kit makes the new plan
   itself and puts it on the change's pull request. A yes is for that exact plan, so the old one does not cover it. A pause, a
   halt or a refusal of the lint stops that, and so does a new plan that is the same as the stale one. Only where no new plan can be made
   (no wrapper, a spend limit, or the plan is the same) does it say "the account changed since the plan, so nothing was
   applied: make the change again so that it is planned again".
7. **A check for drift runs on the machine** (`infra_drift_cmd`), and a difference made outside the factory opens one
   urgent card that says what changed. It applies nothing by itself. Two ways out: put it in the code, or undo it with a plan that goes back,
   which needs the approval of an owner like any plan.

## What you approve

In this first version you approve **every** apply, staging included. Applying staging by itself is a later setting,
off, to be decided once a real account has shown what a plan looks like. If you pause the team, no infrastructure plan
or apply runs until you resume it.

## What is refused outright

These need the second, separate yes of an owner, worded for what is lost, and the first approval alone applies nothing:

- deleting or replacing a data store (a database, a bucket, a table, a file system, a queue that holds messages, a
  key-value store) or a DNS zone;
- widening access or switching off a safeguard: a public bucket policy or ACL, a rule open to the whole internet, a
  policy that allows every action, the administrator or full-access policy attached to a user, a role or a group, a
  bucket's public access block switched off, a bucket's versioning suspended or its objects set to expire, an access
  rule open to everyone, a database or file system without encryption at rest, a database kept with no backups;
- a database or other data store changed in place in an attribute that can lose its data (deletion protection
  switched off, for one);
- removing or replacing a safeguard: a bucket's public access block, its versioning, its policy or its server-side
  encryption setting, and the like;
- an attribute the plan says is not known until the apply, where the kind of resource is judged on that attribute (a
  policy built from another resource, a rule's address range, an encryption flag, the days of backups, the public
  access block): the page says "<name>: <attribute> is not known until the apply";
- **anything the reader does not understand**: an attribute, an action or a part of the plan file it does not know, a
  kind of resource it does not know that is changed, removed or replaced, a plan file it cannot read and a plan whose
  shape it does not know (it says "this plan could not be read"). A kind of resource it does not know that is only
  **made** is the exception: it asks the first yes alone, and the page lists it ("Created, of a kind Kilburn does not
  read: ..."), in three cases that need the second yes:
  - the kind's name holds a word of a family where a new resource can open access or spend without limit: identity
    and access (`iam`, `policy`, `role`, `user`, `access_key`), keys and secrets (`kms`, `secret`), network exposure
    (`gateway`, `internet`, `public`, `eip`, `route53`, `dns`, `security_group`, `firewall`, `acl`, `lb`, `elb`,
    `load_balancer`, `cloudfront`, `website`, `url`, `permission`, `domain`, `snapshot`, `ami`, `transfer`, `vpn`,
    `tunnel`, `access_point`) and what spends without a limit (`fleet`, `autoscaling`, `launch_template`, `sagemaker`,
    `emr`, `eks`, `ecs`, `ecr`, `batch`, `bedrock`, `acmpca`, `cognito`, `organizations` and some others);
  - what it is made with opens something, whatever its name: a value of `*`, `Internet` or `Any`, a public ACL word
    or `allUsers`, an authorization of `NONE`, a name holding `public`, `external`, `anonymous` or `unauth` that is true
    (also the text `true`, `1`, `enabled` or `yes`), a range that is large for the ports of its rule, or a policy
    (a name holding `policy` or `policies`, as a text or as a mapping) that opens;
  - no cost is known to bound it, that is, the project has no cost command, or it could not say: what a new kind of
    resource spends is then open, so the plan says so and asks the second yes.

  The family words are data in `scripts/infra/refused.json`. What the provider itself computes (an `id`, an `arn`, a name ending `_id` or `_arn`, an
  `endpoint`, a `status`) is not a change the reader fails to understand. The page says
  what was not understood ("this plan changes something Kilburn does not know how to read: ...; a second yes is
  needed"). A cost nobody can read is a separate matter: it is said to be unknown and does not by itself need the
  second yes.

A plan that makes only what the reader understands, and none of the above, needs only the first yes.

A change that has landed on the first yes alone keeps its row on the page until the second yes is recorded: the row says
that it has landed and that its apply waits for your second yes. Staging applies what waits oldest first, and walks back
only to the last version that was applied. A change that a revert undid, or whose every infrastructure file a later change
changes again, is dropped, and the later change's row says so: its own plan decides. That holds only when the older change was already in the tree the later one was planned on: two changes planned apart both keep their rows.

This is decided from the kind of resource, the action and the attribute in the plan, never from the change's own words.

How an open policy or range is found: a policy is read as the JSON it is, and an Allow of `*` or `*:*` among its
actions, any `NotAction`, a principal of `*` or an AWS list holding `*` is open (a Deny is not); an address range is
open by its size and by the ports of the rule it is in, in IPv4 or IPv6, in any list of ranges and in either form of
rule: a private range never asks, and `0.0.0.0/N` counts as public; a public range asks when its prefix is eight bits
or shorter, or sixteen or shorter on any port, or of any size when the rule covers every port or a management or
database port (remote shell, telnet, remote desktop, file sharing, the usual database, cache and search ports
and the container daemon; the list is `ports` in `scripts/infra/refused.json`). A role whose trust policy names `*` as a
principal asks as well.

**A limit.** Whether a project's own show command can be steered by the change itself is not yet shown on a real account ([REAL-RUN.md](REAL-RUN.md), item 57 (d)). The words of the plan come from the project's show command, run in the change's own checkout. If that
command is a script inside the repository, the change could make it print an empty plan. The doctor (see below) therefore
refuses a plan, show or apply command in which any part (cut at `&&`, `||`, `;` and `|`) names a program in the
repository: a path, a file of the checkout, the script after an interpreter and its options, a `-c` text, a `-m`
module, or a tool that reads a file of the repository by design (`make`, `just`, `task`, `npm`, `yarn`, `pnpm`,
`gradle`, `mvn`). Leading assignments and wrappers such as `sudo`, `env`, `nohup` and `time` are looked through. The
plan step refuses it too: name the tool by its name alone, found on the machine's path. A system tool given by an
absolute path outside the repository is fine. A tool on the machine's path that itself runs a script of the repository
is not seen by this check.

Also refused, with the file, the line and the reason: a program that runs on the machine during a plan (`local-exec`,
`remote-exec`, the `external` and `http` data sources), a provider or module that is not pinned to one exact version,
a module from outside the repository, and a state kept anywhere but the place you named. A plan whose cost is over
your limit is refused with the numbers; a cost nobody can read is said to be unknown, not nothing.

## The settings

They are read from main only, and refused unless the checks run on the separate machine (the apply's credentials must
never sit on the computer your agents run on). Each is in [SETTINGS.md](SETTINGS.md).

| Setting | What it is |
|---|---|
| `infra_dir` | The folder of your project that holds the infrastructure files. |
| `infra_plan_cmd` | The command that makes a saved plan, run with the read-only role behind the container wrapper. |
| `infra_apply_cmd` | The command that applies one saved plan, run with the apply role. It is a step of the release before staging, so it needs `staging_cmd` too. |
| `infra_drift_cmd` | The command that compares the account with the code and changes nothing. |
| `infra_cost_cmd` | Optional: the command that prints a plan's cost. Without it the cost is unknown, and every newly made kind of resource the reader does not know asks the second yes (the page says: set this command or give the second yes). |
| `infra_show_cmd` | Required beside `infra_plan_cmd`: the tool's own reading of the saved plan as JSON. The words you approve come from this, and your approval is bound to the plan itself, never to a file the change wrote. Without it the page could only repeat what the change says, so it is refused. |
| `infra_backend` | The one place the state may live. |
| `infra_spend_limit` | What you will spend in a month. Empty means none is set, and the page says so. |
| `infra_drift_hours` | How often the drift check runs. |
| `infra_allowed_sources` | The providers and outside modules the infrastructure files may use beyond AWS and Cloudflare, each pinned to one exact version or commit. Anything else is refused. |

## One-time set-up: the AWS roles

`cloud/infra-roles.json` is a template for the roles, in the style of `cloud/machine.json`. For each environment it
makes two roles that only the checks machine's own role can take:

- **A plan role that can only read.** It reads the shape of the account and the state of that environment. It is
  refused the data in your stores and your secrets.
- **An apply role.** It holds nothing of its own except the state of that environment. What it may change is the policy
  **you** write for exactly what `infra/` may manage, and a boundary policy you write as the most any apply role may
  ever do (for example: no changes to IAM, no deleting a data store). The roles cannot be made without both.

Staging and production have separate policies and separate state folders. Give the template the name of the machine's
role, the bucket that holds the state, the boundary and the two policies.

## One-time set-up: the Cloudflare token

Cloudflare is not made by the template. Make a token for the factory in your Cloudflare account, in your own browser:

1. Open your profile, then API Tokens, then create a custom token.
2. Give it the permission to read zones for the plan token, and to read zones and edit DNS for the apply token: a
   separate token for each role.
3. Under zone resources choose **one specific zone**: the one your project uses. A token for every zone is not what the
   factory wants.
4. Copy the token once, and store it with the command the factory prints. **Never paste a token into a chat or a card.**

## What doctor says

Run `python3 scripts/factory.py doctor` on the machine (written `factory doctor` in the rest of this page). For each infrastructure secret it cannot find, it prints the one command that
stores it, to be run in your own terminal. That command asks for the value there, shows nothing as you type, and
sends it straight to your secret store. The factory never asks you for the value and never sees it, and no command it
prints holds the value. If your secret command reads a different store from the one the template makes, store the
secret there instead.

## Where the agent runs

In a container, the agent that writes `infra/` has no provider sign-in at all. On your own computer with no container,
it has the reach of your account on that computer, including any provider sign-in there, as every agent card does
there; the card's start line says so, and `factory doctor` says it too. The apply still happens only on the checks
machine, with credentials that exist only there.

## What an agent may run of the cloud and cluster programs

Every command an agent runs goes through the guard, and one of its rules is the list of commands an agent does not run
(`scripts/freshstart/deny.py`; the setting `agent_deny` adds your own). For the programs below an agent may only read.
The guard reads the verb where it stands, after the program's own options, and anything not in the table is refused,
so a name that looks like a verb (`kubectl get pod run`) is no verb. When a command is refused, the agent is told which
rule refused it and that only reading is allowed for that program.

| Program | Verbs an agent may run |
| --- | --- |
| `terraform`, `tofu` | `version`, `help`, `validate`, `fmt`, `plan`, `providers`, `graph`, and `init -backend=false` in its one safe form (below) |
| `pulumi` | `preview`, `stack ls` (or `list`), `stack output`, `config get`, `about`, `version`, `whoami`, `help` |
| `kubectl` | `get`, `describe`, `logs`, `top`, `explain`, `api-resources`, `api-versions`, `version`, `config view`, `config get-contexts` |
| `helm` | `list`, `ls`, `status`, `get`, `show`, `template`, `lint`, `version`, `search`, `help` |
| `cdk` | `list`, `ls`, `synth`, `diff`, `doctor`, `docs`, `version`, `help` |
| `sam` | `validate`, `build`, `list`, `logs`, `version`, `help` |
| `serverless`, `sls` | `info`, `print`, `package`, `logs`, `version`, `help` |
| `supabase` | `status`, `help`, `db diff`, `db lint`, `migration list`, `projects list`, `functions list`, `branches list` |
| `prisma` | `generate`, `validate`, `format`, `version`, `help`, `migrate status` |
| `vercel`, `now` | `build`, `help`, `version`, `whoami`, `ls`, `list`, `inspect`, `logs` (a bare call deploys: refused) |
| `fastlane` | `test`, `lanes`, `env`, `help`, `version` |
| `argocd` | `version`, `help`, `app list`, `app get`, `app diff`, `app history`, `app manifests`, `app resources`, `app logs`, `proj list`, `proj get`, `cluster list`, `repo list` |
| `flux` | `version`, `help`, `check`, `get`, `logs`, `events`, `tree`, `trace`, `stats`, `export`, `diff` |
| `goreleaser` | `check`, `build`, `healthcheck`, `help`, `version`, `jsonschema`, `completion` |
| `amplify` | `status`, `help`, `version` |
| `sst` | `diff`, `version`, `help` |
| `cdktf` | `synth`, `diff`, `get`, `list`, `version`, `help` |
| `drizzle-kit` | `generate`, `check`, `help`, `version` |
| `aws` | the service, then an operation that is `ls`, `list*`, `describe*`, `get*`, `show` or `help`, and `logs tail`, `logs filter-log-events` |
| `gcloud`, `gsutil`, `bq`, `az`, `doctl`, `heroku`, `flyctl`, `fly`, `vercel`, `netlify`, `wrangler`, `firebase`, `eksctl`, `ibmcloud` | a command whose first verb is a read form (`ls`, `list*`, `describe*`, `get*`, `show`, `view`, `version`, `help`, `whoami`, `status`, `info`, `logs`, `head`, `cat`, `du`, `stat`, `hash`), with no change word among its words |

What reads a secret value is refused although it only reads: `--show-secrets`, `--raw`, `--with-decryption`,
`--decrypt` and `--cli-input-*` among the flags; for `aws`, `ssm get-parameter` with decryption,
`secretsmanager get-secret-value`, `ecr get-login-password`, `sts get-session-token`, every `get-*` that names a
token, password, credential or secret value, and `configure`; for `gcloud`, `secrets versions access`,
`auth print-access-token` and `container clusters get-credentials`; for `az`, `keyvault secret show`,
`account get-access-token`, `storage account keys list`, `webapp config appsettings list` and
`acr credential show`; for `kubectl`, `get secret` and `config view --raw`. `terraform output` and `terraform show` are not on the list,
because they print what the saved state holds, which may be a password.

A read that sends the agent's sign-in somewhere else is refused too (`--context`, `--cluster`, `--user`, `--kube-context` and `--profile` only pick a name the sign-in file already holds, so a plain name, with no slash, runs): a flag that changes where the request goes or whose
credentials it carries, as `--flag value`, `--flag=value` or a short form with its value attached, and the variables
that do the same in front of the command.

| Program | Flags refused |
| --- | --- |
| `kubectl` | `--server`, `-s`, `--kubeconfig`, `--token`, `--certificate-authority`, `--insecure-skip-tls-verify`, `--as`, `--as-group`, `--as-uid`, `--cluster`, `--context`, `--user`, `--client-certificate`, `--client-key`, `--tls-server-name`, `--username`, `--password` |
| `helm` | `--kube-apiserver`, `--kubeconfig`, `--kube-token`, `--kube-ca-file`, `--kube-context`, `--kube-as-user`, `--kube-as-group`, `--kube-tls-server-name`, `--kube-insecure-skip-tls-verify`, `--registry-config`, `--repository-config` |
| `aws` | `--endpoint-url`, `--ca-bundle`, `--no-verify-ssl` (and the start of any of them), and `--profile` with a path |
| `gcloud` | `--access-token-file`, `--impersonate-service-account` |
| `doctl` | `--api-url`, `--access-token`, `-t`, `--context`, `--config` |
| `fly`, `flyctl`, `vercel`, `netlify`, `wrangler`, `firebase` | `--token`, `--access-token`, `--auth`, `-t` |
| `gsutil` | `-o` |
| `bq` | `--bigqueryrc`, `--api`, `--credential_file`, `--service_account_credential_file` (with one or two dashes) |

The same rule covers the variables that do the same job, anywhere in a command line that runs one of these programs:
before the command, appended with `+=`, after `export`, `declare`, `typeset`, `set -a`, `printf -v` or `read`, inside `sh -c` and a subshell,
and a name built up by quoting or expansion (`export "KUBE"CONFIG=`, `export $K=`), a function, an alias, a `hash -p` path or an
`enable -f` that redefines the program in that line (or a function named by a variable), and `source` or `.` of a file in that line. They are `KUBECONFIG` and the other `KUBE*` ones, `HELM_*`, `AWS_ENDPOINT_URL*`, `AWS_CONFIG_FILE`,
`AWS_SHARED_CREDENTIALS_FILE`, `AWS_CA_BUNDLE`, `PULUMI_BACKEND_URL`, `PULUMI_CONFIG*`, `TF_CLI*`, `TF_DATA*`,
`TF_PLUGIN*`, `TF_LOG_PATH`, `GOOGLE_APPLICATION_CREDENTIALS`, `CLOUDSDK_*` and `AZURE_CONFIG_DIR`; the ones that send
the traffic through another host (`HTTPS_PROXY`, `HTTP_PROXY` and `ALL_PROXY` in any case, `SSL_CERT_FILE`,
`SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`); and the ones that run other code inside
the program (`LD_PRELOAD`, `LD_LIBRARY_PATH`, `DYLD_*`, `PATH`, `PYTHONPATH`, `PYTHONSTARTUP`, `NODE_OPTIONS`,
`NODE_PATH`, `GIT_SSH`, `GIT_SSH_COMMAND`). A command line that runs none of these programs may set them: `PATH=...
pytest` runs. A variable exported by an earlier, separate call is not seen, because the guard reads each call alone.

A read that writes a file is judged by the guard's own check of a write (inside the work area or a temp folder, or
refused): the value of `-out`, `-generate-config-out`, `-state-out` and `-chdir` (`terraform`, `tofu`), `--output-dir`,
`--destination` and `--repository-cache` (`helm`), `--file` and `--save-plan` (`pulumi`), `--cache-dir`, `--log-file`,
`--log-dir` and `--profile-output` (`kubectl`), `-o` and `--output` (`cdk`), `--build-dir` and `--cache-dir` (`sam`),
`--package` (`sls`), the paths of `terraform fmt`, and the file a `get-*` operation of `aws` writes (`s3api get-object`).

`terraform init` and `tofu init` run only as `init -backend=false`, with no other word but `-input=false`, `-no-color`,
`-upgrade=false` and `-chdir=DIR` (DIR inside the work area): that form downloads the providers and modules the project's files
name and reads no remote state and no cloud sign-in. Any other flag or word (`-backend-config`,
`-reconfigure`, `-migrate-state`, `-upgrade`, a path) is refused. `plan` is allowed, though it may run a program the
project's files name (an external data source), so it is not strictly a read.

The database command-line tools above are judged by the same table, bare or through a runner (`npx supabase db push` and
`pnpm exec prisma migrate reset` are refused). The database programs `psql`, `mysql`, `mongosh`, `mongo`, `redis-cli`, `usql`, `pgcli`, `mycli`, `mysqlsh`, `cockroach`,
`clickhouse-client`, `cqlsh`, `sqlcmd`, `sqlplus`, `pg_dump`, `pg_dumpall`, `pg_restore`, `pg_basebackup`, `createdb`,
`createuser`, `reindexdb`, `vacuumdb`, `clusterdb`, `mysqldump`, `mysqlimport`, `mysqlpump`, `mongodump`, `mongorestore`,
`mongoexport`, `mongoimport` and `redis-dump` are refused when
the command line names a host that is not this computer (`-h`, `--host`, `-S`, a URI, `host=`, `user@host`, a `host:port/db` or `host.name` word
for `mongosh`, `PGHOST=` and the like), or use a variable or a substitution as the connection (`psql "$DATABASE_URL"`, `redis-cli -u $REDIS_URL`); `pg_isready` may run anywhere. `supabase`
with `--linked`, or with a `--db-url` that is remote, is refused although its verb reads, and so are its local changing
verbs (`db push --local`, `db reset --local`): they are the engineer's to allow and run with no host, `localhost`, `127.0.0.1`, `::1` or a socket path. A database
tool not on this list is not judged: the setting `agent_deny` is the engineer's own list for it (a service file or a
settings file that names a host is not read, either).

Also on the list: publishing and deploying, in these groups. Release tools: `nx release` and `nx run-many -t publish`,
`turbo run publish`, `changeset publish`, `semantic-release`, `release-it`, `np`, `goreleaser` (only `check` and `build` run),
`cargo release`, `rake release` (also `bundle exec rake release`), `lerna version` and `publish`, `bun publish`. Registries:
`npm`, `yarn` and `pnpm` `publish`, `dist-tag`, `deprecate`, `unpublish`, `owner`, `access`, `token` and `login`;
`cargo publish`, `login`, `yank` and `owner`; `gem push` and `yank`; `twine upload`; `poetry`, `uv`, `flit`, `hatch`, `pdm` and
`maturin` `publish`; `mvn deploy`; `gradle` and `./gradlew` `publish`; `sbt publish`; `dotnet nuget push` and `nuget push`;
`pod trunk push`; `dart pub publish`; `mix hex.publish`; `cabal upload`; `vsce` and `ovsx` `publish`; `snapcraft upload`;
`conan upload`. Images: `docker build --push` and `docker buildx build --push` (and an output of `type=registry`),
`docker push`, `docker compose push`, `buildah`, `crane`, `oras` and `nerdctl` `push`, `skopeo copy` to a registry, `ko publish`
and `cosign sign`. Deploy tools: `vercel` and `now` (only `build`, `ls`, `inspect`, `logs`, `whoami`, `help` and `--version` run,
because a bare call deploys), `surge`, `gh-pages`, `expo publish`, `eas build`, `submit` and `update` (`eas build --local` runs),
`fastlane` (only `test`, `lanes` and `env` run), `xcrun altool` and `notarytool`, `skaffold run`, `deploy`, `dev` and `apply`,
`argocd` and `flux` (reads only), `ansible-playbook` (only `--syntax-check` and the `--list-*` forms run), `railway up`,
`render deploy`, `dokku` writes, `cap deploy`, `kamal` and `mrsk` `deploy`, `rclone` with a remote, `ftp` and `lftp`. The list
names the tools it knows: a publishing tool it does not name is stopped by the missing sign-in in a container, not by the
guard. Also on the list: `ssh`, `scp` and `sftp`; `rsync` to another computer; a home folder moved out of a
temp folder; and the two model tools, `codex` and `claude`: an agent does not start another model tool, which would
run with no guard of its own, except `--version` and `--help`. Database shells and `docker run` are not on the list; add
them in `agent_deny` if your project wants them refused.

A function defined in the command line (or a `coproc` body), an alias, a `trap` string and every command substitution
(`$(...)` and backticks, in double quotes too, and `<(...)` and `>(...)`) have their text judged as a command line of their
own, whether or not it is called, and one built at run time (a substitution, `eval`, `source`, a here-document, a variable as the
command) is refused when the same line calls it, and so is a function that hands its own arguments to `git`, and an alias
that is only the name of a program on the list (`alias p=aws`; refused whether or not it is called). A function that is handed
its arguments is read only in the simplest shape: its body uses `"$@"` and nothing else of them (no `$*`, `$1`, `${1:-x}`,
`shift`, `set --`, `eval` or `exec` on them), and its name stands in the line only where it is defined and where it is called
as a simple command with literal words; then it is judged as the command those words make (`f() { npm "$@"; }; f test` runs
and `f publish` is refused; `run() { "$@"; }; run aws s3 cp ...` is refused as the `aws` command it is). Any other shape that
the line calls is refused: its name quoted, as an argument (`f f aws ...`), after `time`, `command`, `eval`, `sudo` or `env`,
in a `trap` or `bash -c` string, in `export -f` or in an alias, or called with a variable or a substitution or from another
function. A function defined and never called is judged as if called with no words. A command named by the shell's own
arguments (`"$@"`, `$1`, after `set --`) outside such a function is refused. A setting or a variable that makes npm, yarn, pnpm,
bun, node or any program load a file (`--userconfig`, `--globalconfig`, `shell`, `editor`, `browser`, `node-gyp`, `init-module`,
`prefix`, `--pnpmfile`, `yarn set version PATH`, `--preload`, `-r`, `--require`, `--import`, `--experimental-loader`,
`--env-file`, `NODE_OPTIONS`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `PYTHONSTARTUP`, `PYTHONPATH`, `NODE_PATH`, `PERL5OPT`, `RUBYOPT`,
`GIT_SSH_COMMAND`, `GIT_EXEC_PATH`, `LD_AUDIT`, `ZDOTDIR`, `BROWSER`, `PATH`) is refused when its value is a path outside the work area
(links are followed, and a relative path is judged from where the line's own `cd` leaves it) or a file or folder that the run
wrote or changed in this task (the check of a written script is the one used). Every entry of a list of folders (`PATH`,
`LD_LIBRARY_PATH`) that is not absolute is a folder of the work area, an empty entry is the current folder, and each is judged:
`PATH=bin:$PATH`, `PATH=:$PATH`, `PATH=$PATH:` and `PATH=bin` are refused when the run wrote what is in `bin`, while
`PATH=./node_modules/.bin:$PATH jest` (also after `export`, with a `;` glued to `$PATH`) runs when the folder that git ignores was there when the run began and is as it was. A package registry that the commit the run began
at names in its own files (`.npmrc`, `.yarnrc.yml`, `bunfig.toml`, `package.json` and the like; a file the run wrote does not
count) is the only one used besides the two common defaults, a host named under a scope (`@acme:registry=`) being the registry of
that scope only, and one without TLS is refused; the rule holds for `npx`, `pnpx` and `bunx` too, for `npm set registry` and for `BUN_CONFIG_REGISTRY`. The values of `BROWSER`, `SHELL`, `PROMPT_COMMAND` and `PS1` are judged like the other loaders (a program's name found on the path, or a prompt's own words, is not a file). A setting that points at a file this task wrote or changed refuses the line, whatever it is called: the value of every `NAME=value` (any variable; a folder only for a variable that holds one, such as `PATH`, `NODE_PATH`, `CLASSPATH`, `DYLD_*` or one that ends in `_HOME`), and the options of the programs whose own settings change what runs (`npm`, `pnpm`, `yarn`, `bun`, `npx`, `pip`, `uv`, `poetry`, `pipx`, the interpreters up to the file they run, `git` before its verb, `make` with `-C` read first), as `--flag value`, `--flag=value`, `-Xvalue` or `-c value`; and on any command the options that load a file (`-javaagent:`, `--preload`, `--require`, `--import`, `--loader`, `-toolexec`, `--rcfile`, `--init-file`, `--userconfig`, `--globalconfig`, `cargo --config`, `go -exec` and `-vettool`, a compiler's `-wrapper`, `-fplugin=`, `-specs=`, `-B` and `-Xclang -load`, `cmake -P`, `java -jar` and `java @file`, and java's class and module paths (a jar under a `target/` or `build/libs/`, or classes under a `target/` or `build/`, at any depth, run when git ignores that folder by the ignore files the run began with and the `pom.xml` or `build.gradle` in the folder above it is as it was when the run began; this does not prove that the jar came from a build, since the run may `javac -d target/classes` and run that as well, it keeps out a jar or classes written anywhere else; a path that a link takes out of the work area is refused; `mvn exec:java` and `java -cp target/classes Main` are the way when a line is refused); the folder a package manager writes to, as `npm pack --pack-destination`, is not judged). A value that is a process substitution (`NAME=<(...)`) is refused. [KI-45](KNOWN-ISSUES.md) says what is left to the owner's review. A value is split at `:`, `=`, `,` and `;` and each piece is judged as a path, with or without `./`; a pattern (`*`, `?`, `[`) is expanded against the folder and every match judged; braces and `<(...)` in such a value are refused. The options of the other tools (`tsc --outDir`, `jest`, `eslint`, `prettier`, `pytest --junitxml=`, `docker build --file`, `git rm`, `git commit --file`) are not judged. The index of pip and uv (`PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, `PIP_TRUSTED_HOST`, `UV_INDEX_URL`, `--index-url`, `--extra-index-url`, `--trusted-host`, `pip config set global.index-url`) is judged like a registry: only a host that the project's own pip and uv files name, or the common ones, is used, and not without TLS. What an install may name is a list of what is allowed, not of what is refused. When a line of `npm`, `pnpm`, `yarn` or `bun`
has a verb that fetches (`install`, `i`, `add`, `a`, `update`, `up`, `link`, `pack`, `fetch`, `patch`, `plugin`, `dlx`, `exec`, `x`,
`create`, `init` and their short forms, wherever the verb stands, and after any flag), or is `npx`, `pnpx` or `bunx`, or is `pip`
(also `python -m pip` and `uv pip`) `install`, every word of it is judged, before and after `--`, the value of a flag included:
it is a flag, a plain package name (scoped or not, with a version, a range or a tag; for pip `requests==2.31.0`), or a path in
the work area that was there when the run began. A `:` (`github:`, `git+ssh:`, `file:`, `https:` in any case), a `/` that is not
the scope's (`acme/x`), a `#`, a variable, a tarball or a path that the run wrote or that is outside the work area refuses the
line with the sentence that a package manager line with an address in it is not run (`--proxy http://p` is refused too; the
owner runs it). The value of `--registry` is judged by the rule for registry hosts. For the runners (`npx`, `bunx`, `pnpm dlx`,
`yarn dlx`, `npm exec`, `npm create`) the words after the first one that passed as the package are the tool's own. A line with
no fetching verb (`npm run build -- src/a.js`) is not judged. The same address check applies to the closed list of other
fetchers: `uv`, `uvx`, `pipx`, `poetry`, `cargo install --git`, `go install|get|run` of a host path, `gem --source`,
`bundle add --git`, `composer`, `deno` with a URL or `npm:`, `brew install URL` and `brew tap NAME`, `mise plugins install` and
`asdf plugin add` with an address, and `nix run|develop|shell` of a flake reference. A value of `LD_PRELOAD`, `LD_AUDIT`, `DYLD_*`, `ZDOTDIR`, `PYTHONSTARTUP` and `GIT_EXEC_PATH` is judged as a path even when it has no `/`, and none of these variables is filled by `printf -v`, `read` or `mapfile`. A file for a shell to read by itself (`BASH_ENV=`, `ENV=` in
a line that runs a shell, `--rcfile`, `--init-file`) is refused; `parallel 'COMMAND LINE' ::: x` and `flock FILE -c 'COMMAND LINE'` are judged as command lines. A program or a verb named by a brace
expansion (`{aws,} s3 ...`) is refused, a line continuation inside a word is joined before anything is judged, a setting that makes
a package manager run a program (`npm_config_script_shell`, `npm_config_node_options`, `npm_config_onload_script`,
`npm_config_git`, their `yarn` and `pnpm` forms, `npm config set script-shell|node-options|onload-script|git`) and a `PS4`
that runs a command while tracing is on. `at` and `batch` are not read, since their commands arrive on their input.

The package runners (`npx`, `pnpx`, `npm exec`, `npm x`, `pnpm exec`, `pnpm dlx`, `yarn` with or without `exec`, `dlx`, `run` and
`workspace`, `bunx`, `bun x`, `bun run`, `uvx`, `uv run`, `uv tool run`, `pipx run`, `python -m` for `awscli`, `samcli`,
`azure.cli`, `gsutil` and `twine`), their launchers (`corepack`, `yarn workspaces foreach`, `bun`, `deno run npm:`, `poetry run`,
`pdm run`, `hatch run`, `rye run`, `mise exec`, `asdf exec`, `direnv exec`), `node` run on a path under `node_modules`, and
every `find -exec`, `-execdir`, `-ok` and `-okdir` clause, `xargs` in front of a wrapper or a runner, and `python -m pipx`
and `python -m uv` are all unwrapped like the other wrappers, one inside another to any depth, so the program behind one is
judged by the same tables. An option the guard does not know is judged both ways (its next word is its value, or it is
not) and the command is refused if either reading is refused; `xargs PROGRAM` with no verb of its own is refused,
because the verb comes from the pipe, and so is a program that is itself the place for it (`xargs -I{} {} deploy`); a package named differently from its program (`aws-cdk` gives `cdk`, `awscli` gives `aws`) is found in a small
table, and a package script run by name (`npm run deploy`) is judged by the reader of the project's scripts.

The program is found by its name after links are followed (a link to `aws` is `aws`), by a path to it, and inside
`sh -c`, `env`, `sudo`, `su -c`, `doas`, `script -c`, `parallel`, `strace`, `systemd-run`, `screen`, `tmux` (`new`,
`send-keys`, `run-shell` and the like), `ssh-agent`, `setsid` and the other wrappers the guard unwraps. Run any other
`terraform init` yourself: the list refuses it, because it can reach a remote state.

The standing limits, made hard and not closed (the sandbox and the owner's cloud permissions are the authority there):

- a script or an interpreter's one-liner that runs one of these programs inside;
- `at`, whose commands arrive on its input;
- `direnv exec|reload|export`, `mise` and `rtx` (`exec`, `install`, `run`, `tasks`, `watch`, `env`, `hook-env`, `activate`, `shell`, `up`, `use`,
  after any global flag), `nix develop|run|build|shell|eval|flake|print-dev-env`, `nix-shell`, `nix-build`, `nix-instantiate`,
  `devbox shell|run|install|services`, `devenv`, `flox`, `lorri` and `asdf exec|install` are refused when the file they run (`.envrc`,
  `mise.toml`, `.tool-versions`, `flake.nix`, `shell.nix`, `default.nix`, `devbox.json`, `devenv.nix`) was written or changed in this
  task, and `direnv allow` and `mise trust` are refused always: they are the owner's decisions;
- a function that hands its own words on is refused when the words it is called with would be refused as the command (accepted cost):
  `build() { npm run build "$@"; }; build` and `f() { aws s3 ls "$1"; }; f b` are refused, and the line is written with the
  command out (`npm run build`) to run;
- a runner option that takes a value and is not one the guard knows, which makes the runner's command be misread;
- a script of a workspace's package run through `pnpm --filter X run`, `yarn workspace X NAME` or `npm run -w X`, which the
  reader of the project's scripts may not reach;
- a script that a command writes and a later command runs from the temp folder or from above the work area, and a script it
  writes and runs in the same command line (the script reader skips a file that is not there yet and one above the work
  area);
- `nix run`, `nix shell -c` and `docker run IMAGE ...`, which are not chased into what they start;
- a plugin binary run by its own name (`kubectl-foo`), and any program the list does not name; a program at another
  path that merely bears a listed program's name is judged by that name;
- a variable exported by an earlier, separate call, because the guard reads each call alone;
- `terraform plan`, which may run a program the project's files name (an external data source);
- a long option that takes its value as the next word after `parallel` or `systemd-run` (write `--option=value`);
- for a cloud program other than `aws`, a change whose verb is in no word the guard knows when it stands before a read
  word: `gcloud sql instances failover list`, `doctl compute droplet-action power-cycle list` and `bq truncate list`
  pass.

## What an agent may run of a project's own scripts

A package script is judged with its package and with its `pre` and `post` hooks: `npm test` is refused when the package's
`pretest` deploys, whatever the spelling (`npm run`, `pnpm`, `yarn`, `bun run`, `-w`, `--filter`, `--workspace`). A
command that installs is judged by the lifecycle scripts of the packages it touches (`preinstall`, `install`,
`postinstall`, `prepare` and the rest; `npm pack`, `npm version` and `npm publish` by their own hooks too), and
`--ignore-scripts` is the way through: with it the install runs and so do the scripts, with no hooks. Which commands run a package's scripts rests, for npm, on a reading of npm's own documentation (the scripts page) and
source (`lib/commands` and the rebuild step of its dependency tree): a bare `npm install` runs the root's install
scripts; `npm uninstall`, `prune`, `dedupe`, `audit fix` and an install of a named package run its `dependencies`
scripts only; `npm link` runs `prepare`; `npm restart` runs `restart`, or `stop` and `start`, each with its hooks. For
yarn, pnpm and bun there is no such reading: they are taken to run the same scripts for the same words (so `yarn remove x`
is judged like an install), which can refuse more than they run. `bun test` is bun's own runner and runs no script.

Task runners are followed. `turbo run` is judged by every task the run would start, through `dependsOn` in `turbo.json`
(`tasks` or `pipeline`; `^task`, `task` and `package#task`). `nx run`, `run-many`, `affected` and `nx <task> <project>`
(and `lerna run`, which runs by nx's graph) are judged by the same reading of nx's own files, in the three places nx
keeps its targets: `project.json` (each target, its `command` in the short form or in `options`, and its `dependsOn`,
as a string or as an object with `target` and `dependencies` or `projects`), the `nx` section of a `package.json`, and
`targetDefaults` in `nx.json`. Not read: the targets nx infers from its plugins and from the imports of the source, and
a default keyed by an executor (`"@nx/js:tsc"`) because no task is matched to an executor, so a file that holds one is
counted as not read in full. Each tool is judged by its own files: a `turbo.json` does not refuse an `nx run`, and an
`nx.json` does not refuse a `turbo run`.

`^task` is read as the task in the packages the package uses (its `dependencies`, `devDependencies`,
`peerDependencies` and `optionalDependencies`, `workspace:` ones included, and a dependency written under another name
as `"alias": "npm:real@1"` or `"alias": "workspace:real@*"` by its real name, and one written as a path, `"alias": "file:../dep"` (also `link:` and `portal:`), by the package at that path), and in theirs in turn. Only what the
named package reaches is followed, and only the pairs of task and package of that run are counted, so one deploying
package in a workspace of a thousand refuses the packages that reach it and no others; `--filter=name...` is the
package and what it uses. Two packages of one name are both that package. Past a bound of pairs or of time the look
sets for a run, the run is read as not read in full (below). Where what a package uses is not known (a project that
has no package file, an unnamed package, `--filter=...name` for what uses a package, or a run of every package) it is
read as the task in every package: the strict reading. What is not seen: an edge that only a lock file or a path alias
(`paths` of a `tsconfig`) records, an import of the source (nx reads these, Kilburn does not), and a plugin's own
targets. A command that starts no task (`nx graph`, `nx show`, `nx list`, `nx format:check`, `turbo prune`) is not
judged by the graph.

`lerna publish` is a release (refused) and `lerna bootstrap` an install. `make`, `just`, `task`, `mise run` (also
`mise tasks run` and `mise NAME`) and `deno task` (with its options before the name; where an option may or may not
take a value, both readings are judged) are followed the same way, with what
a task depends on.

When a graph file is not read in full (not valid JSON, of a shape it should not have, too deep, too large, or with
more tasks than the look follows) a run of that tool is refused if any package has a script that deploys, and the
sentence says so; the script can still be run by its name. A malformed file never stops the look or an agent from
starting.

What is not judged: the install script of a dependency. An install runs what a package that is downloaded says to run,
and the project's own files cannot be read for it. What holds instead: in real mode the agent's environment has no
owner credentials, so such a script has nothing of the owner's to use; in practice mode it is the same risk as any other
program an agent runs.
