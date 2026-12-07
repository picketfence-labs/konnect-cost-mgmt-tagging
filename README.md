# Konnect Cost Management tagging

[English](README.md) | [日本語](README.ja.md)

`cost-mgmt-tagging` is a custom policy for Kong AI Gateway that derives a Cost Management `project` tag from Claude Code and Codex requests. It groups requests by their working location, so several conversations and models can contribute to the same project without a launcher supplying the project name on every request.

## Project status

This repository contains a development implementation targeting **Kong AI Gateway 2.3.2**. The candidate version is `0.1.0`; no GitHub Release or release tag has been published. The implementation is on `feat/request-tagging` and is under review in [PR #2](https://github.com/picketfence-labs/konnect-cost-mgmt-tagging/pull/2). The default branch has not yet received the implementation. See [INSTRUCTION](INSTRUCTION.md) for the development checkout and deployment procedure.

The policy has been applied through Plugin Streaming in a local environment. Configuration delivery, project attribution, and rollback were checked with actual clients. The [validation record](POLICY.md#validation-record) distinguishes these observations from isolated tests and remaining gaps. Successful tagging does not establish that every Cost Management event was saved.

## Background

Agent clients already send session information and, on supported requests, workspace or working-directory information. A launcher can translate that information into a project tag, but repeating the translation in each client adds configuration and maintenance work.

This policy performs the translation at the Gateway. It requires an existing Attribution and Cost Management integration to consume the resulting header; it does not save Cost events itself. It reads recognized client metadata, applies operator-defined path rules, and supplies `ai-cost-project` before the existing Attribution policy processes the request. Existing project values take precedence. Requests without enough information remain untagged rather than inheriting another request's project.

## Goals

- Group Claude Code and Codex requests by Orca Worktree, repository checkout, or bot location.
- Keep project naming rules at the Gateway and preserve explicit project values from callers.
- Let operators select clients and enable each project-resolution feature independently.
- Use the same Lua implementation for data plane (DP)-installed and Plugin Streaming deployments.
- Provide deployment, verification, update, and rollback instructions that identify what each check proves.

## Non-goals

The policy does not manage client login, Gateway credentials, provider credentials, model selection, or client launchers. It does not discover a filesystem, Git repository, branch, or issue tracker on the user's machine.

The policy also does not infer projects from arbitrary conversation text, retain session-to-project state, or guarantee complete event delivery. Project tags are caller-influenced metadata for analysis, not proof of identity or an authorization boundary. Native session and agent attribution remain the responsibility of the existing Attribution integration.

## Read the documentation

| Document | What you can do with it |
|---|---|
| [INSTRUCTION](INSTRUCTION.md) | Build the artifacts, choose a deployment method, verify deployment, and restore the previous configuration. |
| [POLICY](POLICY.md) | Understand request processing, configuration, limits, and the test strategy and results. |
| [CHANGELOG](CHANGELOG.md) | Review the changes being prepared for release. |

Each primary document has a Japanese edition linked at the top. English is the primary edition. Commands, configuration keys, defaults, and stated limitations have the same meaning in both editions.

## Directory layout

```text
README.md / README.ja.md            Overview, background, and scope
INSTRUCTION.md / INSTRUCTION.ja.md  Deployment and operation
POLICY.md / POLICY.ja.md            Processing, configuration, and tests
CHANGELOG.md / CHANGELOG.ja.md      Release history
kong/plugins/cost-mgmt-tagging/    Shared handler.lua and schema.lua
examples/                        Synthetic configuration examples
scripts/                         Build, verification, deployment, and test tools
tests/                           Case definitions, fixtures, and test support
docs/                            Case catalog and compatibility links
dist/                            Generated distribution artifacts, ignored by Git
test-results/                    Local evidence, ignored by Git
```

## Notes

Orca's standard path layout is a supported input, not a required runtime dependency. Repository and bot rules can cover other POSIX paths. Two repositories with the same Worktree name produce the same project value unless you configure a distinguishing rule or supply an explicit project tag.

Examples use synthetic paths. Keep credentials, actual request bodies, private paths, and product-internal source outside this public repository. Read [POLICY](POLICY.md#limits-and-trust) before interpreting the tags as a complete view of agent activity.

This project is distributed under the [MIT license](LICENSE). Kong AI Gateway and other tools used to run or test it have their own licensing requirements.
