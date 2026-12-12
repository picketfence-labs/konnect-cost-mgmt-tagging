# Konnect Cost Management tagging

[English](README.md) | [日本語](README.ja.md)

`cost-mgmt-tagging` is a Kong AI Gateway custom policy that **sets the Cost Management `project` tag from the client's working context**. It gives requests from the same unit of work a consistent Project, so you can total AI usage and cost across conversations, models, and supported clients.

## Background

Cost Management records model usage, cost, and attribution information. A conversation ID groups one conversation, while a model name groups activity using that model. Project supplies the working unit that can span both: for example, several Claude Code and Codex conversations contributing to the same task.

Clients already include workspace or working-directory information in supported requests. This policy translates that information into a Project name at the Gateway. For a standard Orca Worktree such as `.../orca/workspaces/sample/atlas/src`, the Project is `atlas`. Requests from other conversations or models in that Worktree receive the same name.

The result is a shared Project naming rule. Operators can use the built-in Orca layout, configured repository roots, or fixed aliases to choose the grouping that matches their work. A caller's explicit Project value remains authoritative.

## Goals

- Set a consistent Project from supported Claude Code and Codex request context.
- Group usage across conversations and models under the intended unit of work.
- Keep Project naming rules at the Gateway and preserve explicit caller values.
- Support standard Orca Worktrees, configured repository and bot roots, and fixed Project aliases.
- Let operators choose the clients and Project-resolution rules they use.
- Run the same Project resolver through Plugin Streaming and DP-installed deployment.

## Scope and responsibilities

The policy's output is `ai-cost-project`, which Gateway capture records as the event's `project` tag. It complements the other parts of the tracking setup:

| Component | Responsibility |
|---|---|
| This custom policy | Read supported working context, resolve the Project, and set `ai-cost-project` when needed. |
| Native Attribution | Convert supported client session, agent, and request metadata into attribution fields. |
| Gateway authentication and usage capture | Identify the authenticated subject and record model, token usage, and cost information. |
| Standard client settings and authentication adapters | Connect to the Gateway and manage the required credentials and TLS configuration. |

With Project naming at the Gateway, the reference client setup uses native request context instead of a launcher-specific Project lookup. The [client migration record](POLICY.md#reference-client-migration-2026-12-08) describes that deployment result. Client simplification is an operational benefit of the Project feature; this repository's central purpose is Project attribution.

## No-Goals

- Manage client login, credentials, model selection, or client launchers.
- Build a complete attribution system or add every Cost Management tag.
- Discover the client's filesystem, Git state, or issue tracker.
- Use Project tags for identity or authorization, or guarantee delivery of every usage event.

## Compatibility and client extensions

This project grew out of personal use and is validated with Claude Code and Codex in Orca on **Kong AI Gateway 2.3.2**. The candidate version is `0.1.0`. Some resolution rules specifically support Orca's Worktree and bot layouts, and further Orca-specific features may be added as that use case evolves.

Configured repository roots and fixed aliases also cover supported Claude Code and Codex requests outside Orca. The parser must recognize the request format, and the request must include the working context needed by the rule. Validate a different Gateway or client version against those conditions.

To support another client, add a parser for its working context, expose the client selection in configuration, and verify its request lifecycle and saved Project values. The new parser can reuse the existing path resolver. SCM enrichment and logical agent naming are separate feature choices, explained in [the context assessment](POLICY.md#scm-context-and-agent-names).

The [validation record](POLICY.md#validation-record) distinguishes parser and Gateway tests, selected real-client observations, and remaining gaps. Missing working context produces a Project gap; event delivery is a separate condition to verify.

## Read the documentation

| Document | Purpose |
|---|---|
| [INSTRUCTION](INSTRUCTION.md) | Deploy declaratively with Plugin Streaming; use a custom DP image when an installed plugin is required. Verify, update, and roll back the configuration. |
| [POLICY](POLICY.md) | Understand processing, configuration, limits, and test coverage. |
| [CHANGELOG](CHANGELOG.md) | Review changes to the policy and its distribution. |

English is the primary edition. Each document links to a corresponding Japanese edition. Commands, defaults, and limitations have the same meaning in both languages.

## Directory layout

The four primary documents are at the repository root, alongside their `.ja.md` editions. Implementation, deployment inputs, and test support are separated as follows:

| Path | Contents |
|---|---|
| [`kong/plugins/cost-mgmt-tagging/`](kong/plugins/cost-mgmt-tagging/) | Shared `handler.lua` and `schema.lua`. |
| [`deploy/`](deploy/) | Declarative Plugin Streaming and DP-installed examples for `kongctl`. |
| [`docker/Dockerfile`](docker/Dockerfile) | Custom DP image that installs the policy's Lua modules. |
| [`examples/`](examples/) | Synthetic configuration examples for path resolution. |
| [`tests/`](tests/) | Case definitions, fixtures, and test support. |
| [`scripts/`](scripts/) | Build and verification tools; none is required for the declarative deployment procedure. |
| [`docs/`](docs/) | Detailed case catalogs and links from previous documentation paths. |
| `dist/` | Generated distribution artifacts, ignored by Git. |
| `test-results/` | Local test evidence, ignored by Git. |

## Notes

Examples use synthetic paths. Keep credentials, private request captures, and personal paths outside this public repository. Project context is caller-controlled, so tags are suitable for analysis rather than identity verification. Requests without enough context remain untagged.

This project uses the [MIT license](LICENSE). Kong AI Gateway and the tools used to run it have their own access and licensing requirements.
