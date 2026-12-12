# Deploy and operate the policy

[English](INSTRUCTION.md) | [日本語](INSTRUCTION.ja.md) · [Overview](README.md) · [Processing and tests](POLICY.md)

Deploy this policy to **assign Project names from supported client working context**. Choose the grouping rules, deploy them with **Plugin Streaming and declarative `kongctl` configuration**, and verify the saved `project` tag. The YAML declares both the Custom Policy definition and its global instance; `!file` reads the shared Lua source directly. You do not need a repository-specific deployment script or a generated package for this method.

This guide uses the source on `main`. Plugin Streaming is the primary procedure. [DP-installed deployment](#deploy-with-a-custom-dp-image) is an alternative for environments that require plugin code in a custom image.

## Before you begin

You need:

- Git and [kongctl 1.31.0](https://github.com/Kong/kongctl/releases/tag/v1.31.0), the version used to validate these declarative examples. Earlier versions, including 1.13.0, do not have the required Custom Policy resource support. Verify support before using a different version.
- An existing Konnect AI Gateway and its UUID, with permission to manage its Custom Policy definitions and policy instances.
- Target data planes (DPs) running **Kong AI Gateway 2.3.2**, with access and licensing requirements already satisfied.
- An existing Cost Management setup. The Gateway captures `ai-cost-*` headers as usage-event tags; configure the Attribution integration separately if you also need its native-client attribution sources.
- Docker if you choose to build the alternative custom image.

Konnect's control plane (CP) stores definitions and configuration. DPs receive that configuration and process requests. A saved CP definition alone does not prove that every DP has loaded it.

The examples reference an **existing** Gateway with `_external.id`; they do not declare a new Gateway or its Models, Providers, or credentials. Use a unique namespace for this policy's resources. The supplied namespace is `cost-mgmt-tagging`.

For the declarative resource contract, see [kongctl Custom Policies](https://github.com/Kong/kongctl/blob/v1.31.0/docs/ai-gateway-custom-policy-ownership.md). These resources are beta in kongctl and require a backend with Custom Policy API support.

## 1. Get the source and authenticate

```sh
git clone --branch main https://github.com/picketfence-labs/konnect-cost-mgmt-tagging.git
```

```sh
cd konnect-cost-mgmt-tagging
```

```sh
git rev-parse HEAD
```

Keep the commit with your deployment evidence so you can restore the same Lua and configuration. All following commands run from the repository root.

```sh
kongctl version
```

Use your existing authenticated profile, or sign in through the standard CLI flow:

```sh
kongctl login --profile PROFILE_NAME
```

Replace `PROFILE_NAME` and `REGION` in the following commands with your profile and Konnect region. Authentication stays in kongctl's normal configuration; do not put credentials in the YAML.

## 2. Prepare the Streaming manifest

```sh
mkdir -p local-config
```

```sh
cp deploy/streaming.yaml local-config/policy.yaml
```

Edit the copy before planning:

- Set `_external.id` to your existing Gateway UUID.
- Replace `/home/example/repos` with the repository root your clients send. With `mode: repository`, its first child becomes the Project, such as `atlas-main` for `/home/example/repos/atlas/src`.
- Select the features you need. The example enables repository rules and leaves Orca Worktree and bot handling disabled. Enable `orca_project` only when you want the standard Orca Worktree layout, and add bot rules if needed.
- Keep `global: true`, and ensure that the definition's `name`, schema name, and instance `type` agree.

The file is ignored by Git, so local paths stay outside the public source. Its `!file` references read `../kong/plugins/cost-mgmt-tagging/handler.lua` and `schema.lua`. Keep the manifest one directory below the repository root, as in this example, or adjust those relative paths. `--base-dir` below allows those files within the repository boundary.

See [POLICY](POLICY.md#configuration) for the full configuration and precedence rules. Review its cross-field rule constraints as well: a successful kongctl plan does not execute the Lua resolver or prove that a client path will match. The declarative example's repository-only configuration differs from the optional package builder's Orca-only JSON instance; do not apply both to the same deployment.

## 3. Enable Plugin Streaming on the DPs

Add these settings to the target DPs through your existing runtime configuration:

```yaml
environment:
  KONG_CUSTOM_PLUGIN_STREAMING_ENABLED: "on"
  KONG_UNTRUSTED_LUA: strict
```

This is an environment fragment, not a complete Compose deployment. Retain your CP connection, certificates, license, ports, volumes, and other runtime settings. Restart or roll out the DPs if you changed their environment. If Streaming is already enabled, no custom image is needed for this policy. Do not also load an installed `cost-mgmt-tagging` module on the same DP.

## 4. Review and apply the declarative plan

Generate a create/update plan:

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry plan --region REGION --mode apply --require-namespace cost-mgmt-tagging --base-dir "$(pwd)" -f local-config/policy.yaml --output-file local-config/plan.json
```

Review the saved plan before applying it. For a fresh installation, expect the policy definition and its global instance to be created. The existing Gateway and unrelated resources must not be created, updated, or deleted. For an update, check the complete schema, handler, configuration, and enabled state. `apply` creates and updates; it does not prune omitted resources.

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry apply --region REGION --plan local-config/plan.json -o text
```

kongctl orders the definition before the instance that uses it. Treat an ambiguous write result as unresolved and inspect the current state before generating another plan.

**Existing definitions need an ownership check.** A matching name does not adopt a resource. If an existing definition or instance is unowned or belongs to another namespace, stop and review its owner, full definition, labels, references, and rollback requirements. Do not overwrite reserved ownership metadata to force the example through. Custom Policy adoption is a separate operation; this fresh-install procedure does not perform it.

## 5. Verify the deployment

Check that the same declarative input has no remaining intended drift:

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry diff --region REGION --mode apply --require-namespace cost-mgmt-tagging --base-dir "$(pwd)" -f local-config/policy.yaml -o text
```

Then confirm every target DP is `STATE_IN_SYNC` at the intended CP configuration version. Use your existing DP status view or the nodes API; follow all pages when listing nodes. CP convergence and DP synchronization are separate checks.

For the [minimum client contract](POLICY.md#minimal-client-contract), remove legacy Project lookup and launcher-generated cost headers after verifying DP synchronization. Keep native client metadata and authentication, and put static connection/model/TLS settings in the normal client configuration. Start new client processes so old injected headers are not retained. Excluded workflow/Role/Issue dimensions do not need replacement generators.

Send controlled requests from a supported client for three conditions: a recognized working path, an explicit project value, and insufficient context. Expect a derived project, the unchanged explicit value, and no derived project, respectively. Confirm that no client-supplied project masks the first case. Check normal responses and streaming completion separately from the saved usage event.

Match each event using request/session/time evidence, then compare Project, model, authentication subject, and usage. A missing event remains unresolved; it is not zero usage or proof of successful persistence.

### Verify a client after removing launcher tags

Check the client migration separately from policy deployment. Keep native metadata, existing OAuth or key authentication, and TLS trust while removing legacy tag generation. Move fixed connection and model values to native client settings; keep only the authentication adapter and runtime setup that the installed client actually requires. Confirm that your app-server accepts a profile before making profile selection part of its launch command.

Start a new client process and verify a normal streaming response, a read-only tool round trip, and the effective default model. Match the saved events to the expected Project, session, client, and authentication subject. Back up the original client files and restore only matching changed files if rollback is needed. The [reference migration result](POLICY.md#reference-client-migration-2026-12-08) records this procedure's observed coverage; it is not a universal launcher installer.

## Update, disable, and roll back

Use the same YAML as the configuration source. Edit its features or rules, or change the referenced Lua through a reviewed source revision, then repeat plan, review, apply, and verification. Do not switch to an imperative helper for routine updates.

To disable the instance, set `policies[].enabled: false` in your manifest and apply a reviewed plan. To restore behavior, return it to `true` and plan/apply again. This retains the definition and makes the desired state visible in the YAML.

For rollback, restore the previous reviewed manifest and matching Lua source, then generate a fresh apply plan. Retain the existing Gateway UUID and namespace. If clients previously supplied a project value that the old policy needs, restore that input before disabling the new resolver. Verify DP synchronization, requests, and events after rollback.

### Migrate a schema through a separate type

Definition names and installed/streaming types are immutable. When a replacement is needed, declare a new definition with a distinct name and matching schema name, and point the instance to the new type. Keep its Lua source in a separate file referenced by `!file`. Review the replacement and its references before applying.

If old and new instances overlap temporarily, make their results agree and do not depend on order between equal priorities. Stop referencing the old definition before considering its deletion. Routine deployment uses apply mode; removing YAML entries alone does not delete resources. Do not use an organization-wide sync to clean up this policy.

## Deploy with a custom DP image

Choose this alternative when you need **DP-installed** code. It uses the same Lua modules, but distributes them in your own image instead of streaming the handler. Both methods still register their definitions and instances declaratively.

[`docker/Dockerfile`](docker/Dockerfile) copies only the handler, schema, and MIT license into the base image. The root `.dockerignore` limits the build context to these inputs and the recipe, excluding credentials, local configuration, and test evidence:

```dockerfile
ARG BASE_IMAGE=kong/kong-ai-gateway:2.3.2
FROM ${BASE_IMAGE}
USER root
COPY kong/plugins/cost-mgmt-tagging/handler.lua kong/plugins/cost-mgmt-tagging/schema.lua /usr/local/share/lua/5.1/kong/plugins/cost-mgmt-tagging/
COPY LICENSE /usr/local/share/licenses/cost-mgmt-tagging/LICENSE
ENV KONG_PLUGINS=bundled,cost-mgmt-tagging
USER kong
```

Build from the repository root with the required base image available:

```sh
docker build --pull=false -f docker/Dockerfile -t cost-mgmt-tagging-dp:0.1.0 .
```

Check module loading without a Gateway connection or provider traffic:

```sh
docker run --rm --pull never --network none --entrypoint /usr/local/openresty/bin/resty cost-mgmt-tagging-dp:0.1.0 -e 'local h=require("kong.plugins.cost-mgmt-tagging.handler"); assert(h.VERSION=="0.1.0" and type(h.rewrite)=="function"); print("policy module loaded")'
```

Roll out that image to every target DP using your existing deployment definition. Preserve connection settings and secrets outside the image. The Dockerfile sets `KONG_PLUGINS=bundled,cost-mgmt-tagging`; if you already use additional installed plugins, supply the full list including those names. The original base image entrypoint and startup command are inherited.

Prepare the installed manifest:

```sh
cp deploy/installed.yaml local-config/policy.yaml
```

Set its Gateway UUID and project rules as in the Streaming procedure. Its definition has `type: installed` and a schema; it has no handler field because the image provides the code. After the image rollout, repeat the same declarative plan/apply/diff and DP/request verification steps.

The two manifests are alternatives. Do not apply both with the same definition name, and do not change an existing definition's type from `streaming` to `installed`. For a method change, plan a distinct definition name and a controlled DP rollout. An installed replacement also needs Lua modules under that replacement plugin name; the supplied Dockerfile installs only the original name. For rollback, restore both the prior image and its matching declarative configuration.

## Troubleshoot by the failing step

| Observation | What to check |
|---|---|
| The CLI rejects `custom_policies`. | Check the kongctl version and `kongctl explain ai_gateways.custom_policies`. The required support is absent from older binaries. |
| `!file` cannot be read. | Check paths relative to the manifest and the repository boundary passed through `--base-dir`. |
| Planning reports an ownership conflict. | Compare namespace and existing ownership. Matching names alone do not permit adoption. |
| CP configuration matches but behavior is old. | Check every DP's configuration version, synchronization, and installed image when applicable. |
| No project is derived. | Check the enabled features, recognized client context, and path rules in [POLICY](POLICY.md#limits-and-trust). |
| The response succeeds but the event cannot be matched. | Preserve identifiers and the search range, and treat event persistence as a separate unresolved check. |

Offline behavior and packaging tests are described in [POLICY](POLICY.md#run-the-tests). They supplement the deployed-request checks rather than replace them.
