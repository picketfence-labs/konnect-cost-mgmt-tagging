# Deploy and operate the policy

[English](INSTRUCTION.md) | [日本語](INSTRUCTION.ja.md) · [Overview](README.md) · [Processing and tests](POLICY.md)

Use this guide to build the policy, deploy one distribution method, verify the result, and restore the previous configuration. The current target is **Kong AI Gateway 2.3.2**. Compatibility with Kong Gateway 3.x or other versions has not been established.

## Before you begin

Konnect stores the policy definition and configuration in the control plane (CP). Data planes (DPs) run that configuration and process client requests. Deployment is complete only after the intended configuration reaches every target DP and request checks pass.

You need Git, Python 3.10 or later, and access to the target Gateway configuration. Konnect operations use an installed `kongctl` and an existing login or approved authentication environment. The helper maps `KONNECT_PAT`, when present, to `KONGCTL_DEFAULT_KONNECT_PAT` internally. `--credential-env` selects another variable and `--region` selects another region; the helper defaults to `us`. Keep token values out of command arguments and configuration examples.

Preflight and runtime tests require Docker and an already available `kong/kong-ai-gateway:2.3.2` image. The scripts use `--pull never` and isolated containers use `--network none`. Obtain the image and satisfy its access and licensing requirements before testing. The scripts do not install Docker or fetch the image for you.

`GATEWAY_ID`, `POLICY_ID`, `TREE_PATH`, and `PACKAGE_TEST_IMAGE` below are placeholders. Replace them with values for your environment. Record the existing policies, source hashes, enabled states, configuration version, and DP synchronization state before changing the Gateway.

## 1. Obtain the development source

There is no published Release yet. For the current review candidate, clone the implementation branch:

```sh
git clone --branch feat/request-tagging --single-branch https://github.com/picketfence-labs/konnect-cost-mgmt-tagging.git
```

```sh
cd konnect-cost-mgmt-tagging
```

```sh
git rev-parse HEAD
```

Record that commit with your validation evidence. A future release should be obtained by its published tag and checksums; `0.1.0` is currently a candidate version, not an available download promise. Run the remaining commands from the repository root.

## 2. Build and inspect the artifacts

```sh
python3 -I -B tests/validate_cases.py
```

This checks case definitions and their documentation. It does not run the policy.

```sh
python3 -I -B scripts/build_release.py
```

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0
```

The output contains a source archive, a LuaRocks source package, the Streaming and installed registration files, the shared Lua source, licenses, a manifest, and `SHA256SUMS`. English and Japanese documentation are included in the source archive. The manifest records the source commit and whether the working tree was dirty.

For a formal distribution, validate a clean source commit:

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0 --require-clean
```

The build preserves unrelated files: it stops if the output contains unexpected files or symlinks. Preserve anything you need and select a clean output state before rebuilding. Checksums establish artifact consistency; verify the source commit and distribution origin separately.

## 3. Choose a deployment method

| Method | Code delivery | DP preparation | Konnect registration |
|---|---|---|---|
| Plugin Streaming | Konnect delivers the handler to DPs. | Enable Plugin Streaming. | Register schema and handler as `streaming`. |
| DP-installed | You install the package on every DP. | Install Lua modules and enable the plugin. | Register the schema as `installed`. |

Both use the same handler, schema, and configuration contract. Choose one method for the plugin name on a DP. Loading both installed and streamed code with the same name conflicts. Method changes need a migration plan; changing a registration's `type` is not a supported shortcut.

### Plugin Streaming

1. Enable `KONG_CUSTOM_PLUGIN_STREAMING_ENABLED=on` on the target DPs and retain the `strict` sandbox setting. If Streaming is already enabled, the policy does not itself require an image replacement. Do not add the streamed name to `KONG_PLUGINS` as a second installed copy.
2. Validate the generated registration and policy before writing to the CP:

```sh
python3 -I -B scripts/validate_policy.py
```

3. Inspect the target by its Gateway UUID:

```sh
python3 -I -B scripts/konnect_policy.py plan --gateway-id GATEWAY_ID
```

4. After reviewing the target and rollback source, apply the generated default:

```sh
python3 -I -B scripts/konnect_policy.py apply --gateway-id GATEWAY_ID
```

5. Read the CP state:

```sh
python3 -I -B scripts/konnect_policy.py status --gateway-id GATEWAY_ID
```

The helper manages only the generated `cost-mgmt-tagging` Streaming definition and its default global policy. It refuses a different existing definition, scope, configuration, or condition. It stops when a list has another page instead of guessing from a partial list. It does not update an arbitrary alias or deploy `examples/layout-policy.json` automatically.

`apply` creates missing resources and verifies matching existing resources. It does not re-enable an existing disabled instance; use `enable` when that is intended.

The generated policy selects `client: all` and enables `orca_project`. Repository and bot features remain disabled unless you deploy a reviewed custom configuration. A `cp_readback` result confirms CP content only; complete the DP and request checks below.

### DP-installed

1. Make the generated source package available on each target DP. Direct installation of `.src.rock` requires `unzip`, which is absent from the standard image used in the recorded tests. Prepare the required tools in your own image process.

```sh
luarocks install --deps-mode none --tree TREE_PATH dist/v0.1.0/kong-plugin-cost-mgmt-tagging-0.1.0-1.src.rock
```

Alternatively, extract the source archive and run the following command from its top-level directory. Return to the repository root for the remaining steps:

```sh
luarocks make --deps-mode none --tree TREE_PATH kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec
```

2. Preserve existing `KONG_PLUGINS` entries and add `cost-mgmt-tagging`. For a custom tree, include `TREE_PATH/share/lua/5.1/?.lua;;` in `KONG_LUA_PACKAGE_PATH`. Reload using your DP's deployment procedure and confirm that the module loads on every target DP.
3. Validate the installed definition and instance:

```sh
python3 -I -B scripts/validate_policy.py --definition dist/v0.1.0/installed/custom-policy.json --policy dist/v0.1.0/installed/policy.json
```

4. List existing CP definitions and instances, and inspect entries named `cost-mgmt-tagging` before creating anything. Set `GATEWAY_ID` to the target UUID in your shell.

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/custom-policies"
```

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/policies"
```

Follow any pagination before concluding that a name is absent. If both are absent, register `dist/v0.1.0/installed/custom-policy.json` as the Custom Policy and `dist/v0.1.0/installed/policy.json` as its global instance. For example, with `GATEWAY_ID` set in your shell:

```sh
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/custom-policies" --body-file dist/v0.1.0/installed/custom-policy.json
```

```sh
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/policies" --body-file dist/v0.1.0/installed/policy.json
```

The installed registration contains the schema, not the handler. Do not use the Streaming-only `konnect_policy.py apply` helper for this method. If the names already exist, compare their definitions and plan an update rather than repeating creation requests.

## 4. Deploy custom project rules

[examples/layout-policy.json](examples/layout-policy.json) demonstrates repository, bot, and fixed-name rules. Its roots are synthetic. Replace the roots and names with a reviewed configuration for your environment and store that local payload outside version control, for example under ignored `local-config/`.

Keep `dist/` as the verified distribution. Editing its JSON invalidates the manifest and checksums. Validate a separate instance payload against the chosen registration instead:

```sh
python3 -I -B scripts/validate_policy.py --definition dist/v0.1.0/streaming/custom-policy.json --policy local-config/policy.json
```

Inspect the target type and instances, then create the reviewed instance through the policies API or update its verified ID with a reviewed full payload. Preserve its `name`, `display_name`, `type`, `global`, `condition`, and `labels` as appropriate. For an existing instance, set `POLICY_ID` to the ID you have just verified and submit the reviewed full payload:

```sh
kongctl --log-file /dev/null --no-telemetry api put "/v1/ai-gateways/$GATEWAY_ID/policies/$POLICY_ID" --body-file local-config/policy.json
```

The default helper does not apply this custom payload. Read [the resolution order](POLICY.md#resolution-order) before adding overlapping roots.

## 5. Verify the deployed result

First compare CP registration source and instance configuration with your reviewed files. Then retrieve the DP list:

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/nodes"
```

Follow every `meta.page.next` cursor with `page[after]`, including a terminal empty page when the API returns one. Confirm each target DP is `STATE_IN_SYNC` at the intended CP configuration version.

Use a small controlled request to verify a known Project, an explicitly supplied Project, and a request with insufficient context. Confirm the response, body integrity, and any streaming completion separately from the Cost event. Match the event with request/session/time evidence, then compare project, model, authentication subject, and token fields. A missing event is unresolved evidence, not zero usage or a successful match.

Changes to launcher headers affect newly started or resumed processes that read those settings. Existing processes retain their start-time configuration. Confirm the absence of an explicit project input before crediting the policy with deriving that value.

## Update, disable, and roll back

For the default Streaming instance, these commands change its enabled state while preserving its current configuration and condition:

```sh
python3 -I -B scripts/konnect_policy.py disable --gateway-id GATEWAY_ID
```

```sh
python3 -I -B scripts/konnect_policy.py enable --gateway-id GATEWAY_ID
```

Keep the old registration, handler, configuration, and hashes before an update. The `apply` helper refuses a changed definition; use a reviewed full update payload for a handler update with an unchanged schema. After any write, verify CP content, DP synchronization, and baseline requests. Do not automatically repeat an ambiguous write.

### Migrate a schema through a separate type

A schema in use needs a planned transition. Prepare a new registration with a distinct name, such as `cost-mgmt-tagging-layouts`. Change both the registration name and the schema's embedded name, then prepare an instance with matching name/type and the reviewed rules. Validate both files with `validate_policy.py --definition ... --policy ...`; the default helper does not manage this alias.

1. Create the new type and instance while keeping the old instance available. If both are temporarily enabled, ensure overlapping paths produce the same Project; do not depend on order between policies with equal priority.
2. Verify CP content and every target DP's synchronization.
3. Stop explicit project input only for the launcher locations you have validated. Preserve all other settings and the original files for rollback.
4. Disable the old instance, wait for synchronization, and verify new client requests and saved events.

To restore the old path, enable the old instance and wait for synchronization, restore the old launcher input for locations the old policy cannot resolve, then disable the new instance and verify again. Do not disable the new resolver first while clients no longer supply the old input. Keep the old type until its references and rollback requirements are resolved.

For a DP-installed rollback, restore the previous package and configuration on every DP and reload through your normal procedure. Remove temporary Models, Providers, or mock services in reverse dependency order after tests; retaining the production policy and removing test resources are separate decisions.

## Diagnose common problems

| Observation | Check |
|---|---|
| A feature produces no project. | Check the feature flag, recognized client input, path rules, and [documented limits](POLICY.md#limits-and-trust). |
| A supplied project remains unchanged. | This is the fixed existing-project precedence, including empty or duplicate values. |
| CP content matches but requests use old behavior. | Check every DP's version/synchronization and whether the client process still holds old headers. |
| The helper refuses an existing policy. | Compare definition, scope, configuration, and condition. Use the update/migration procedure instead of an overwrite. |
| Deployment succeeds but no Cost event can be matched. | Treat response, tagging, and event persistence as separate checks. Preserve identifiers and the search range. |

See [POLICY](POLICY.md#run-the-tests) for isolated tests that do not deploy to Konnect.
