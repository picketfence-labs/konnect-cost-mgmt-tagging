# Configurable request tagging for Konnect Cost Management

Status: draft for review. No runtime implementation is included in this revision.

## Goal and users

Provide a reusable policy that derives Cost Management tags from AI client
requests. Gateway operators choose the clients and tagging features they need.
The first feature maps an Orca worktree to a Cost Management project.

## Requirements

| Requirement | Initial behavior |
|---|---|
| Client selection | Configure Claude Code, Codex, or all supported clients. |
| Orca project tagging | Resolve a request's worktree path against an operator-supplied project map. |
| Feature switches | Each tagging feature has an independent boolean setting. |
| Additional clients | Add an adapter while keeping the shared tagging rules. |
| Additional tags | Add a named, independently switchable tagging feature. |
| Distribution | Publish installed and Streaming artifacts from the same implementation and release. |

Requests from multiple sessions or models in the same worktree must resolve to the
same project. Client type and model name are not project identifiers.

Future tagging features are extension points. This design does not select extra
tags for the initial release or require clients to send new fields for hypothetical
future features.

## Configuration proposal

The field names and defaults below are proposed for review, not an implemented API.

```yaml
config:
  client: all
  features:
    orca_project: true
  orca:
    projects:
      - root: /workspaces/example-project-a
        project: example-project-a
      - root: /workspaces/example-project-b
        project: example-project-b
  preserve_existing_project: true
```

All paths and project names in this example are synthetic.

| Field | Proposed values and behavior |
|---|---|
| `client` | `claude-code`, `codex`, or `all`. Default: `all`. `all` means clients supported by the installed release. |
| `features.orca_project` | Boolean. Proposed default: `false`; configure `true` with your project map to enable it. |
| `orca.projects` | Explicit absolute worktree roots and project identifiers. No filesystem scan or automatic folder-name fallback. |
| `preserve_existing_project` | Boolean. Proposed default: `true` during adoption; preserve an existing explicit project value. |

New tagging features add a boolean under `features` and default to disabled.
Disabling a feature stops that feature's extraction and output. If no enabled
feature needs a request body, the policy must not decode it.

Do not treat unknown feature names as enabled. Validate configuration errors
before deployment. A malformed request is a separate condition and must not fail
an otherwise valid AI request merely because optional tagging cannot complete.

## Processing architecture

Keep three responsibilities separate within the shared implementation:

1. Client adapters recognize native request metadata and return only the context
   required by enabled tagging features.
2. Tagging features turn that context and operator configuration into proposed
   tags. Each feature declares the context it needs.
3. An output adapter applies approved tags through the documented Cost Management
   input contract, while preserving native attribution and caller identity.

Initially keep the implementation self-contained in `handler.lua` and `schema.lua`
so both distribution modes can use the same files. Separate these responsibilities
as functions and contracts; a module framework is not required. Add a build step
for bundling only if separate source modules become useful.

### Client adapters

| Client | Candidate native input | Qualification |
|---|---|---|
| Codex | Workspace roots in the `x-codex-turn-metadata` header | Earlier inspection used Codex 0.173.0. Multiple or missing workspace roots require explicit handling. |
| Claude Code | Primary working directory in the native environment block in request messages | Earlier inspection used Claude Code 2.1.335. This is generated text, not a stable typed path field. |

With a specific client selected, skip other clients. With `all`, identify the
adapter from native signals. Do not guess a project from a user agent or model.
Ambiguous client or worktree information produces no derived project.

Treat native input as untrusted metadata. Tags must not grant access or replace
the authenticated billing identity. Do not scan arbitrary conversation text for
project names or copy request bodies into diagnostic logs.

### Orca worktree mapping

Resolve the candidate path against the configured roots using longest-prefix
matching at a directory boundary. A nested directory belongs to its enclosing
worktree. Overlapping roots resolve to the most specific configured root.

An unknown root, conflicting candidates, or malformed path produces no derived
project. Reject duplicate conflicting map entries during configuration validation.
Project identifiers may differ from directory names, so use the configured value.

The policy runs at the Gateway and does not read the client's filesystem or call
the Orca API. An operator supplies the worktree-to-project map. How an existing
Orca registration process keeps that deployment map current remains a design
question; it does not require adding a new per-request launcher header by default.

### Execution phases and attribution

The candidate uses `rewrite` for Codex header extraction and `access` for Claude
body extraction. Derived project input must be available before the relevant Cost
Management capture, including the deferred AI request pipeline.

Use the existing attribution path for native session and agent metadata. The
initial feature emits only the project input, currently `ai-cost-project`; it
does not reimplement session, principal, token, or cost collection.

Determine handler priority against the actual authentication, attribution, and
capture order. Do not adopt a priority from a partial fixture as a production
value. Missing context must not cause a project from another request or session
to be reused. A cross-request session cache is outside the initial design.

## Package and distribute one implementation

Use the standard source layout:

```text
kong/plugins/cost-mgmt-tagging/
  handler.lua
  schema.lua
```

`cost-mgmt-tagging` is a proposed runtime plugin name. The repository name is
`picketfence-labs/konnect-cost-mgmt-tagging`.

Produce the following artifacts from each release:

| Artifact | Use |
|---|---|
| LuaRocks package or source archive | Install on each data plane. |
| The same schema and handler | Register a Streaming Custom Policy in Konnect. |
| Installed and Streaming configuration examples | Register the chosen type and configure a policy instance. |
| Checksums and compatibility notes | Verify the selected release and target runtime. |

For installed mode, operators install the implementation on every data plane,
enable the plugin, and register its schema in Konnect as an installed Custom
Policy. For Streaming mode, operators register both files and enable Plugin
Streaming on the data planes.

Choose one mode for a given plugin name on a data plane. An installed plugin and
a streamed plugin with the same name conflict. A Custom Policy's registration
name and deployment type are immutable; switching modes needs an explicit
migration and recovery procedure.

Keep schemas compatible with Konnect's restrictions, including no Lua
`custom_validator` or `custom_entity_check` callbacks. A custom schema does not
make Konnect validate every policy instance configuration; validate against the
target data plane before rollout.

Keep the shared implementation within the Streaming execution constraints. Avoid
custom filesystem dependencies, worker initialization, timers, or external network
access for this feature. Preserve the strict sandbox setting where supported.

Publish synthetic examples and original policy code. Do not publish deployment
project maps, credentials, licenses for running Kong, request transcripts, or Kong
product internals used during local investigation. The software license for this
repository remains to be selected.

## Runtime scope and evidence

The first target is Kong AI Gateway 2.3.2. The AI Custom Policy documentation lists
2.2 as the feature minimum; this is not a claim that all 2.2 versions were tested.
Maintain separate compatibility rows for AI Gateway 2.x and Kong Gateway 3.x.

Earlier isolated experiments exercised Claude body extraction in 2.3.2 with the
strict setting, synthetic SSE, and a capture adapter. They did not validate the
complete AI Proxy pipeline, Konnect distribution, a released installed package,
or production Cost Management events. They are design inputs, not release
acceptance evidence for this repository.

## Acceptance plan

| Requirement | Verification and expected result |
|---|---|
| Client selection | Each single-client setting skips the other client; `all` processes both supported formats. |
| Feature disabled | No project mutation or feature-specific body decoding when Orca tagging is disabled. |
| Worktree aggregation | Multiple sessions and models under one root yield one configured project. |
| Root boundaries | Nested, overlapping, unknown, conflicting, malformed, and duplicate roots follow the defined rules. |
| Existing project | Preserve explicit project by default; separately verify any reviewed override mode. |
| Native attribution | Session, agent, authenticated identity, and normal cost collection remain intact. |
| Request integrity | Preserve body contents, content handling, and SSE behavior, including the configured maximum request size. |
| Installed distribution | Install the release package and verify the same functional fixtures. |
| Streaming distribution | Register and deliver a pinned release through Konnect, then verify the same fixtures. |
| Recovery | Restore the previous handler and configuration without mixing deployment modes or project mappings. |

Use synthetic requests and a local mock upstream first. Production configuration
changes, real credentials, and paid inference require a separate bounded test
plan. No deployment or inference is authorized by this document.

## Decisions to review before implementation

- Confirm configuration names, defaults, and preservation of an explicit project.
- Confirm how operators maintain and update the Orca project map.
- Verify the exact output and phase contract with the supported attribution path.
- Select the software license and initial compatibility commitment.
- Define the package build and release checks after agreeing the configuration
  contract. No unimplemented test or installation command is presented as working.

## Next deliverables

Review this document before implementing the schema, adapters, first tagging
feature, package builds, or deployment helpers. Runtime implementation changes use
feature branches and pull requests. A maintainer reviews and merges them.

## References

- [AI Custom Policies](https://developer.konghq.com/ai-gateway/entities/ai-custom-policy/)
- [AI Policy scopes and priorities](https://developer.konghq.com/ai-gateway/entities/ai-policy/)
- [AI Gateway Lua sandboxing](https://developer.konghq.com/ai-gateway/sandboxing/)
- [Custom plugin installation and distribution](https://developer.konghq.com/custom-plugins/installation-and-distribution/)
