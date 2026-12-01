The plan, show and cost commands of a change now run with a fresh empty HOME made after the checkout (a random
`.infra-home-` folder, removed afterwards) and with `TF_CLI_CONFIG_FILE` and `TOFU_CLI_CONFIG_FILE` set to `/dev/null`,
so a `.terraformrc` shipped at the root of a pull request can no longer make the tool run the change's own binary as
an allowed provider.
