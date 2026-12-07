# Policy behavior and validation

[English](POLICY.md) | [日本語](POLICY.ja.md) · [Overview](README.md) · [Deployment](INSTRUCTION.md)

`cost-mgmt-tagging` supplies a missing `ai-cost-project` value from recognized Claude Code or Codex context. Its output becomes an input to the existing Attribution integration. This page describes the current `0.1.0` development implementation, its configuration, and what the tests establish.

## Request processing

The policy runs as a **global `rewrite` policy**. Its priority is `900`, before the recorded Attribution 1.1.0 priority of `700`. A Model-scoped instance does not provide the same global rewrite behavior. Check the phase and priority relationship again when changing the Gateway or Attribution version.

For each request, the handler follows this sequence:

1. Check whether any project feature is enabled. With all features disabled, return without parsing client context.
2. If `ai-cost-project` already exists, preserve it and skip project extraction. This includes empty, whitespace-only, and duplicate values. Validation of that existing input belongs to Attribution.
3. Validate the project rules and identify the selected client from its native headers. Ambiguous client signals or incomplete header retrieval produce no derived project.
4. Extract the workspace or working directory using the client-specific rules below.
5. Resolve the path against the configured rules. If the result is valid, set `ai-cost-project` once.

The handler protects optional feature execution with `pcall`. A parsing or PDK error skips tagging rather than deliberately terminating the AI request. It logs a bounded feature/configuration warning, not the path, body, or raw exception. This behavior does not turn errors from the Gateway or provider into successful responses.

### Codex context

The handler reads `x-codex-turn-metadata`. A single valid workspace root is sufficient, so the body is not read in that case.

When `workspaces` is empty or absent, a body fallback is available only for `turn` or `compaction` requests with a nonempty native `session_id`. It reads a known user-message environment block that starts with `<environment_context>` and `<cwd>`. It decodes XML character references once and applies the same project resolver to the result.

Malformed metadata and multiple workspace roots are rejected. Unknown request kinds cannot use the body fallback, although a valid single workspace root can still be used. Conflicting project candidates remain untagged. The fallback does not search arbitrary prose or tool output for a plausible directory.

### Claude Code context

The handler recognizes Claude Code through a nonempty `x-claude-code-session-id`. It reads known environment blocks in message text and the root `# Environment` section in `system` strings, text-block arrays, or system-role messages.

Support for system sections handles the recorded compact behavior, where the native environment was combined with other system text. The parser requires the known section format and working-directory label, stops at the next root heading, and excludes fenced code and blockquotes. Missing or conflicting context remains untagged. A session ID alone does not supply a project.

## Resolution order

Existing project input takes precedence before any path parsing. For a request that needs a project, the path resolver uses:

1. The enabled explicit rule with the longest matching root.
2. The standard Orca Worktree layout, if `orca_project` is enabled and no explicit rule matched.
3. No derived project when neither method supplies a valid result.

Path matching respects directory boundaries. A root `/home/example/repos` does not match `/home/example/repos-other`. If a matching explicit rule cannot identify a child or valid project, the result remains untagged; it does not fall through to an unrelated rule.

For example, `/home/example/orca/workspaces/sample/project-a/src` resolves to `project-a`, not `src`. Different repositories with the same Worktree name resolve to the same project value. Use a fixed rule or explicit project input when those names must remain distinct.

## Configuration

| Field | Accepted values | Default |
|---|---|---|
| `client` | `all`, `claude-code`, `codex` | `all` |
| `features.orca_project` | Boolean | `false` |
| `features.repository_project` | Boolean | `false` |
| `features.bot_project` | Boolean | `false` |
| `project_rules` | Up to 128 rules | Empty array |

The **schema defaults disable all project features**. The generated distribution policy deliberately enables `orca_project`; these are different defaults at different layers.

```yaml
config:
  client: all
  features:
    orca_project: true
    repository_project: true
    bot_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos
      mode: repository
    - feature: repository_project
      root: /home/example/repos/vault
      mode: fixed
      project: main
    - feature: bot_project
      root: /home/example/.orca/bots
      mode: bot
```

These are synthetic roots. See the complete [instance example](examples/layout-policy.json) and the [custom configuration procedure](INSTRUCTION.md#4-deploy-custom-project-rules).

Each rule has a `feature`, `root`, and `mode`. A `fixed` rule also requires `project`.

| Mode | Feature | Result under the root |
|---|---|---|
| `repository` | `repository_project` | First child plus `-main`, such as `example-main`. |
| `bot` | `bot_project` | `orca-bot-` plus the first child, such as `orca-bot-helper`. |
| `fixed` | Either feature | The configured project for the root and its descendants. |

An explicit rule is active only when its feature is enabled. An identical root cannot appear twice, even under currently disabled features. Rules must use normalized POSIX absolute roots: no root consisting only of `/`, trailing separator, repeated separator, dot/dot-dot segment, control character, or invalid UTF-8. `repository` and `bot` cannot carry a fixed `project` value, and their mode and feature must agree.

The schema handles field types and supported fields; the shared `validate_config` function handles cross-field constraints during preflight and request processing. Run preflight before deployment. If any rule makes the configuration invalid at runtime, project derivation is skipped for the request without reading its body. Valid rules are not applied selectively from that invalid configuration.

## Limits and trust

| Input | Bound or behavior |
|---|---|
| Path | 4,096 bytes; POSIX absolute paths only. |
| Codex metadata | 64 KiB. |
| Extracted environment block | 64 KiB. |
| Request body considered by the parser | 32 MiB. A Gateway may impose its own limits. |
| Derived/fixed project | 256 Unicode characters; values are not truncated. |
| Project rules | 128 maximum. |
| Native header retrieval | Up to 100 headers; incomplete retrieval skips derivation. |

The handler uses request data and operator configuration. It does not read the client's filesystem, follow symlinks on that machine, query Git, or discover a branch. The `-main` suffix is a naming convention for a repository checkout, not a branch assertion. URL-looking escapes in paths are not decoded; Codex's specific XML fallback is the exception described above.

No request-to-request project cache is used. Requests with no working directory, such as some background calls, remain untagged even when their main request has a project. Caller-controlled context can be forged, so the project tag is not an authentication or authorization signal. Confirm the Cost event's subject separately for identity attribution.

Project derivation does not guarantee event persistence. Unmatched saved events were observed during the recorded work, and their historical cause was not established. Do not convert them to zero usage or use later successes to claim complete delivery. API-price-based cost estimates also do not establish a subscription's actual bill or remaining allowance.

Large-body parsing has a measurable cost. Earlier 32 MiB, two-worker samples were small and not controlled performance comparisons. They do not establish a performance SLO or a speed advantage for either distribution method.

## What moved from client launchers

The deployment moved project-name extraction and configured path aliases to the Gateway. Explicit project headers were removed only from validated launcher locations. The launcher files and resolver/map files were retained; stopping an input is not the same as deleting its implementation.

Connection URLs, provider selection, Gateway credentials, TLS trust, model settings, and optional issue/run metadata remain client or launch-environment concerns. Native session and request-kind attribution continues through Attribution. This repository does not remove launchers, generate workflow roles, or reconstruct issue relationships.

## Test coverage

Tests are organized by the claim they can verify, rather than presenting every passing check as a full deployment test.

| Layer | What is exercised | What it does not establish |
|---|---|---|
| Definition checks | Unique case IDs, requirements, input shape, expected results, and the case catalog. | Runtime policy behavior. |
| Contract and mutation tests | Handler/schema with mock request PDK; existing values, feature selection, extraction, rules, exceptions, and detection of deliberate faults. | Complete provider traffic or CP delivery. |
| Gateway tests | Real Kong 2.3.2 PDK/strict execution for both methods, body integrity, SSE, boundaries, concurrency, and update/recovery fixtures. | Every production AI Proxy or Konnect analytics path; a capture adapter is explicit. |
| Client request tests | Installed Codex/Claude binaries against localhost fixtures with external traffic and ordinary credentials isolated. | Provider response quality or normal subscription enrollment. |
| Packaging tests | Shared Lua, registrations, license, checksums, source archive, reproducibility, and rejection of modified/extra/symlinked inputs. | A publisher signature or all deployment environments. |
| Recorded live validation | CP content, DP synchronization, selected real-client project/usage events, and old/new policy rollback. | Every event, background project, client version, scheduler, or multi-DP workload. |

The [case catalog](docs/test-cases.md) links stable IDs to their purpose. The original definitions retain `not_run`: they are inputs and expected results, not a mutable execution log. Codex body and Claude system regressions are separate case files. Actual execution records belong in ignored `test-results/` or an approved evidence store, not in the synthetic source fixtures.

## Run the tests

Run commands from the repository root. Definition and package checks use Python's standard library. Runtime and contract commands need the prepared Docker image described in [INSTRUCTION](INSTRUCTION.md#before-you-begin).

```sh
python3 -I -B tests/validate_cases.py
```

```sh
python3 -I -B scripts/test_release.py
```

```sh
python3 -I -B scripts/test_contract.py
```

```sh
python3 -I -B scripts/test_mutations.py
```

```sh
python3 -I -B scripts/test_preflight.py
```

```sh
python3 -I -B scripts/test_gateway.py
```

`test_gateway.py` can use `--attribution-handler HANDLER_FILE --attribution-schema SCHEMA_FILE` when you can lawfully access the existing Attribution source. Without those inputs, do not report Attribution integration as tested. Keep product source outside this repository.

```sh
python3 -I -B scripts/test_extended.py
```

```sh
python3 -I -B scripts/test_clients.py --codex-binary CODEX_BINARY --claude-binary CLAUDE_BINARY
```

The client test requires macOS `sandbox-exec` and installed client binaries. Its requests go to a fixed localhost response, not a real model provider.

```sh
python3 -I -B scripts/test_package.py --image PACKAGE_TEST_IMAGE
```

The package test needs a prepared 2.3.2 image with `unzip`; [tests/Dockerfile.package-test](tests/Dockerfile.package-test) describes the test image. Scripts do not fetch or publish it automatically. Local outputs go to ignored `test-results/`. Keep the command, source commit, dirty state, image identity, result, and limitations together when recording a run.

### Continuous integration

The current workflow checks case definitions, Python syntax, artifact generation, clean-artifact verification, and release regressions. It does not run the Docker contract/Gateway suite, actual clients, or live Konnect validation. A successful CI check should be reported with that scope.

## Validation record

The development baseline before this documentation revision recorded:

- 167 contract cases plus the extension-isolation check, including the original 63, Codex body regressions, Claude system regressions, and layout cases.
- 71 preflight cases per distribution method and 142 Gateway case groups per method, with the stated fixture/capture boundaries.
- Client-request capture and replay, including compact/resume conditions, followed by local Streaming delivery and rollback checks.
- Verification of project input removal for six known nonstandard launcher locations and matching project events after DP synchronization.
- Release integrity hardening and independent review of the source-parent-symlink fix. This local independent review is separate from GitHub review approval or a published release.

These are recorded development results, not tests newly rerun whenever this page changes. The initial 83 definition entries include integration scenarios with different prerequisites; they are not an 83-of-83 acceptance claim. Do not sum counts from different layers into a pass rate.

Outstanding scope includes individual child-agent event correlation, background calls without project context, full production load/multiple-DP coverage, later client versions, and unresolved historical event matches. Formal Release publication remains pending.
