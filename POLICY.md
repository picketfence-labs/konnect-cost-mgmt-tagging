# Project resolution and validation

[English](POLICY.md) | [日本語](POLICY.ja.md) · [Overview](README.md) · [Deployment](INSTRUCTION.md)

`cost-mgmt-tagging` sets a consistent Project for AI usage originating from supported working contexts. It reads a workspace or working directory from a Claude Code or Codex request, applies the configured naming rule, and supplies `ai-cost-project`. Gateway capture stores that value as the usage event's `project` tag. This page describes the `0.1.0` development implementation and the evidence for that behavior.

## Set Project from working context

Choose the unit whose usage and cost you want to total. A Project can group several conversations, models, or working locations. The rules translate client context into that shared name.

| Stage | Input or result |
|---|---|
| Read working context | Codex workspace/cwd or a recognized Claude Code environment section. |
| Resolve the Project | An enabled root rule or the standard Orca Worktree layout supplies the Project name. |
| Set the output | `ai-cost-project` carries the resolved value into Gateway tag capture. |
| Use the result | Cost Management groups matching events by `project`; session, client, model, and usage provide the other analysis dimensions. |

For example, requests from different Claude Code and Codex conversations under `.../orca/workspaces/sample/atlas/` resolve to `atlas`. A fixed alias can assign the same Project to another configured location. Existing explicit Project input takes precedence. The [grouping choices](#choose-the-project-grouping) describe how to select those rules.

## Request processing

The policy runs as a **global `rewrite` policy**. Its priority is `900`, before the recorded Attribution 1.1.0 priority of `700`. A Model-scoped instance does not provide the same global rewrite behavior. Check the phase and priority relationship again when changing the Gateway or Attribution version.

For each request, the handler follows this sequence:

1. Check whether any project feature is enabled. With all features disabled, return without parsing client context.
2. If `ai-cost-project` already exists, preserve it and skip project extraction. This includes empty, whitespace-only, and duplicate values. Validation of that existing input belongs to Gateway attribution.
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

## Choose the Project grouping

A Project is the value of the `project` tag used to group usage events. It does not have to be a Git repository, an Orca Worktree, a conversation, or an issue. Decide which activity you want to total together, then choose how requests receive the same value. The policy does not discover or synchronize an external project registry.

`orca_project`, `repository_project`, and `bot_project` are **implemented switches for resolving this one value**. They do not create three tags or three kinds of Cost Management Project. `repository_project` and `bot_project` enable configured rules; enabling either without a corresponding rule does not discover a repository or bot.

| Choice | Configuration | Example result | Choose it when |
|---|---|---|---|
| Explicit caller value | Send `ai-cost-project`; no resolver feature is required. | `ai-cost-project: atlas` remains `atlas`. | The caller knows the business project or its path cannot identify it. |
| Standard Orca Worktree | Enable `orca_project`. | `.../orca/workspaces/repo/fix-login/src` becomes `fix-login`. | Each Worktree is the unit of work. |
| Repository child naming | Enable `repository_project` and a `repository` rule. | A child `atlas` under the configured root becomes `atlas-main`. | A parent directory contains several repository checkouts. |
| Bot child naming | Enable `bot_project` and a `bot` rule. | A child `reviewer` under the configured root becomes `orca-bot-reviewer`. | Each bot working directory needs its own total. |
| Fixed alias | Enable either rule feature and use `mode: fixed` with `project`. | One or several selected roots can resolve to `atlas`. | You want a business name, a single-checkout rule, or aggregation across locations. |
| No automatic resolution | Leave all features disabled. | No derived project. An existing header remains unchanged. | You use explicit tags only or do not want path-based grouping. |

These choices can coexist. An explicit header always wins; enabled rules are evaluated before the standard Orca fallback. The [resolution order](#resolution-order) defines overlapping-root behavior.

### Orca Worktree names

```yaml
config:
  features:
    orca_project: true
```

No `project_rules` entry is needed for the standard `/orca/workspaces/REPOSITORY/WORKTREE/...` layout. The Worktree component is the project value, including when the client starts in a subdirectory. This uses the path string already in the request, not an Orca API call.

Two repositories with a Worktree named `fix-login` both resolve to `fix-login`. If those costs must stay separate, supply an explicit project or an overriding fixed rule. Other Orca layouts are not recognized just because the process runs inside Orca.

### Repository roots

```yaml
config:
  features:
    repository_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos
      mode: repository
```

`/home/example/repos/atlas/src` and `/home/example/repos/atlas/tests` both resolve to `atlas-main`. `/home/example/repos/payments` resolves to `payments-main`. The root directory itself has no child name and produces no project.

Set `root` to the **container of the checkouts**, not a single checkout, for this mode. If you set it to `/home/example/repos/atlas`, a request in its `src` directory would resolve to `src-main`. Use a fixed rule for a single checkout instead. The `-main` suffix is a literal naming convention; the policy never checks the Git branch, so it also uses that suffix on a feature branch.

### Bot roots

```yaml
config:
  features:
    bot_project: true
  project_rules:
    - feature: bot_project
      root: /home/example/.orca/bots
      mode: bot
```

`/home/example/.orca/bots/reviewer/run` resolves to `orca-bot-reviewer`. The rule needs a child under the configured root; the root itself produces no project. The root may be any supported POSIX path, not only `.orca/bots`.

This mode reads no bot identity, scheduler state, or process relationship. It groups requests by the path they expose. The `orca-bot-` prefix is literal and is not configurable in this mode. Use a fixed alias when you need a different name. Enabling `orca_project` alone does not enable bot rules.

### Fixed aliases and aggregation across locations

```yaml
config:
  features:
    repository_project: true
    bot_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos/atlas
      mode: fixed
      project: atlas
    - feature: repository_project
      root: /home/example/worktrees/atlas-review
      mode: fixed
      project: atlas
    - feature: bot_project
      root: /home/example/.orca/bots/atlas-helper
      mode: fixed
      project: atlas
```

Each root and its descendants resolve to `atlas`, so repository work, a review checkout, and a bot can share one cost total. Alternatively, give each rule a different project to keep them separate. A fixed rule is enabled through its `feature`; `fixed` is a mode, not another feature switch.

All paths above are synthetic. Replace them with paths your clients actually include in supported request context. Matching is case-sensitive and does not resolve local symlinks. Check the resulting grouping rather than assuming a display name, repository name, and project tag are interchangeable.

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

The **schema defaults disable all project features**. The optional package builder enables `orca_project` in its generated JSON instance. The recommended `deploy/` manifests instead enable repository rules with a synthetic root and leave Orca-specific features disabled. Choose and review one configuration; these are defaults at different layers.

Choose the configuration that matches the [Project grouping](#choose-the-project-grouping) you need. The [complete instance example](examples/layout-policy.json) combines the rule types; the [deployment guide](INSTRUCTION.md#2-prepare-the-streaming-manifest) explains how to use your own instance. All example paths are synthetic.

Each rule has a `feature`, `root`, and `mode`. A `fixed` rule also requires `project`.

| Mode | Feature | Result under the root |
|---|---|---|
| `repository` | `repository_project` | First child plus `-main`, such as `example-main`. |
| `bot` | `bot_project` | `orca-bot-` plus the first child, such as `orca-bot-helper`. |
| `fixed` | Either feature | The configured project for the root and its descendants. |

An explicit rule is active only when its feature is enabled. An identical root cannot appear twice, even under currently disabled features. Rules must use normalized POSIX absolute roots: no root consisting only of `/`, trailing separator, repeated separator, dot/dot-dot segment, control character, or invalid UTF-8. `repository` and `bot` cannot carry a fixed `project` value, and their mode and feature must agree.

The schema handles field types and supported fields; the shared `validate_config` function handles cross-field constraints during preflight and request processing. Review these cross-field constraints before deployment; the offline preflight tests also exercise this validation. If any rule makes the configuration invalid at runtime, project derivation is skipped for the request without reading its body. Valid rules are not applied selectively from that invalid configuration.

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

## Tag inventory and responsibility

### Project output and native attribution

**Project derivation and native attribution are separate Gateway processing steps.** This custom policy supplies `ai-cost-project`; Gateway capture stores it as the event's `project` tag. The enabled native Attribution integration reads the client's own metadata and sets the session and agent tags in the attribution record.

| Event tag | Component that sets it | Input and reporting meaning |
|---|---|---|
| `project` | This custom policy, followed by Gateway tag capture | Supported workspace/cwd plus configured rules produce the Project name. An explicit caller Project takes precedence. |
| `agent-session` | Native Attribution | Client session context identifies the conversation. |
| `agent-id` | Native Attribution | The agent/thread ID reported by the client identifies the agent within that native context. |
| `agent-parent` | Native Attribution | The parent ID reported with a child-agent request connects it to its parent. |
| `agent-request-kind` | Native Attribution | Client request context classifies the operation, such as a main turn, compaction, or background request. |
| `agent-type` | Native Attribution | The reported agent/subagent type identifies the native kind of agent. Workflow roles such as Coordinator or Reviewer use a separate convention. |
| `agent-version` | Existing usage-event processing | Supported version metadata, including User-Agent information, identifies the client version. |

Agent tags follow the metadata present on each request. For example, a child request carrying both an agent ID and a parent ID supplies the inputs for both tags. A main request can carry its own ID while parent information applies to child requests. This client-reported relationship is the scope of native attribution; Orca's relationships between separate conversations belong to a different reporting model.

The `ai-cost-` prefix is an explicit header interface: a caller can send `ai-cost-agent-id` to supply the `agent-id` tag. Native Attribution supplies the event tag directly from native metadata, so the current client configuration uses that path. The migration therefore keeps the agent tags and changes their source from custom launcher headers to native client metadata.

Client classification such as `context.client`, the authenticated subject, model/provider fields, token quantities, and cost are event context or core event data. Gateway authentication and usage capture supply those fields alongside the tags.

### Tags excluded from the minimum client contract

The following dimensions are excluded from the minimum configuration because Project-level totals do not require them. Do not retain a launcher just to generate them. A legacy installation may still contain these emitters; removing them is migration work, not a dependency of this policy. The optional explicit header forms are documented for separate use cases and do not change the minimum contract.

| Tag keys | Explicit headers | Handling and reason |
|---|---|---|
| `workflow-agent-id`, `workflow-agent-parent` | `ai-cost-workflow-agent-id`, `ai-cost-workflow-agent-parent` | Not generated. These custom keys can describe launcher/process relationships across conversations, but Project totals do not require that extra graph. They are distinct from native `agent-id` and `agent-parent`. |
| `workflow-agent-role` | `ai-cost-workflow-agent-role` | Not generated and no default role is invented. Role-based cost allocation needs an explicit workflow convention; it is not the native `agent-type`. |
| `workflow-run`, `workflow-name` | `ai-cost-workflow-run`, `ai-cost-workflow-name` | Optional caller context for separating runs within a project. A session or working directory cannot reliably identify a cross-client workflow run. |
| `scm-provider`, `scm-repository`, `scm-commit`, `scm-branch` | `ai-cost-scm-provider`, `ai-cost-scm-repository`, `ai-cost-scm-commit`, `ai-cost-scm-branch` | Not derived here. Supported native inputs may provide some SCM fields; explicit values can supply others. The policy does not query Git, and a path or `-main` suffix cannot establish repository identity, commit, or branch. Extra launcher injection is not required for Project totals. |
| `scm-issue`, `scm-pull-request` | `ai-cost-scm-issue`, `ai-cost-scm-pull-request` | Optional explicit task context. A Worktree name does not establish an issue or PR. Use a consistent repository plus identifier when task-level allocation is required. |
| `agent-surface` | `ai-cost-agent-surface` | Optional launch-surface context. The policy does not assume every recognized Claude Code or Codex request comes from Orca. |
| `environment`, `use-case` | `ai-cost-environment`, `ai-cost-use-case` | Optional business context. Neither production/staging status nor the intended use case can be inferred reliably from a workspace path. |

### Other standard dimensions not generated here

These keys belong to the broader [Cost Management tag vocabulary](https://developer.konghq.com/ai-cost-management/attribution/#standard-tag-keys). They are listed to make the scope explicit; this does not mean they were previously emitted and removed from a launcher. Their explicit header form follows the same `ai-cost-` prefix rule.

| Tag keys | Why the policy leaves them to other sources |
|---|---|
| `ticket` | A business-ticket relationship requires an explicit convention; it is not implied by Project or automatically equated with `scm-issue`. |
| `feature`, `customer-account`, `experiment`, `experiment-variant`, `deployment` | These describe business or delivery context that the path resolver does not possess. |
| `agent-name`, `agent-plugin` | Optional agent/integration metadata belongs to the client or a supporting integration, not Project resolution. Availability depends on that integration's version and input. |
| `ci-provider`, `ci-pipeline`, `ci-run` | CI context must come from the actual CI execution, not a repository directory. |
| `chat-provider`, `chat-organization`, `chat-workspace`, `chat-channel`, `chat-channel-id`, `chat-channel-type`, `chat-trigger`, `chat-command` | Chat context must come from the actual chat integration. A bot directory does not identify a workspace, channel, or trigger. |

**Not generated does not mean stripped or forbidden.** The policy leaves other headers unchanged. A caller can still send valid `ai-cost-*` tags for dimensions its workflow needs. Credentials and private path strings should not be used as tag values.

Project input precedence in this policy is separate from the final [Attribution tag precedence](https://developer.konghq.com/ai-cost-management/attribution/#tag-precedence). Operator tags and configured header mappings can outrank an `ai-cost-project` header. Check the complete attribution configuration when an event's final Project differs from the policy's derived header.

## Relationship to client configuration

Use standard client/runtime settings for the connection URL, model choice, TLS trust, and authentication integration. These settings must remain available, but Project mapping and extra tag assembly do not need a launcher. The OAuth route can retain a narrow adapter for token handling without retaining cost-tag logic.

During migration, deploy and verify the Gateway resolver, then remove legacy Project lookup and custom cost-header injection for the minimum setup. Existing explicit headers can mask derivation, so check newly started client processes rather than assuming installation changed a running process. Native session and agent headers remain client-generated inputs to Attribution; do not remove them with the custom tags.

## Minimal client contract

The reference configuration assigns tagging to two Gateway components. **This custom policy derives Project from the working context; native Attribution sets session, agent, parent, and request-type tags from client metadata.** The client sends its native context, and the remaining adapter handles authentication and the required runtime setup. Together these components support Project-level cost tracking across conversations and models. The reference configuration uses Project and native attribution as its reporting dimensions.

For an OAuth-based client route, the intended remaining dynamic launcher responsibility is OAuth token acquisition, refresh, and handoff. Connection URLs, model settings, and TLS trust belong in standard client/runtime configuration. This policy handles neither authentication nor installation of those settings, so installing it alone does not complete a launcher migration.

The completion check is that the legacy launcher no longer resolves Project names or injects custom cost tags. Preserve the client's native metadata and authentication. A native background request with insufficient Project context can remain untagged within the documented coverage limits; excluded dimensions are not recreated to make every field nonempty.

Explicit project headers and extra tags remain supported interfaces for other use cases. Their availability is an extension point, not a requirement or recommendation to retain tag-setting code in this minimal configuration.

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

### Feature-specific validation

Both repository and bot resolution are implemented in the shared handler, not planned extensions. The [layout case definitions](tests/layout-project-cases.json) contain 71 cases, and the current contract run passed all 71 as part of 167 passing cases. This is a mock-request-PDK test of the actual Lua, not 71 live Cost events.

| Behavior | Representative case IDs | What is checked |
|---|---|---|
| Standard Orca Worktree | `LAY-05`, `LAY-25` | Worktree naming through both client formats. |
| Repository child naming | `LAY-01`, `LAY-21`, `LAY-19`, `LAY-39`, `LAY-67` | Child plus `-main`, including when Orca resolution is disabled. |
| Bot child naming | `LAY-03`, `LAY-23` | Child plus `orca-bot-` for both client formats. |
| Fixed aliases | `LAY-02`, `LAY-04`, `LAY-22`, `LAY-24`, `LAY-41`, `LAY-42` | Repository and bot aliases, including the qualified Codex body fallback. |
| Disabled/insufficient input | `LAY-07`, `LAY-08`, `LAY-12`, `LAY-13`, `LAY-32`, `LAY-33` | A collection root has no child; a rule's disabled feature cannot resolve it. |
| Ordering and isolation | `LAY-20`, `LAY-40`, `LAY-43`, `LAY-44` | No session carryover, longest root, and explicit rules before Orca fallback. |
| Invalid configuration and bounds | `LAY-45` through `LAY-69` | Invalid roots, fields, duplicate rules, and size limits, plus accepted boundary cases. |

The recorded migration configuration contained six **fixed-root aliases**. Saved live-client checks covered selected main/repository paths through Codex and Claude Code and a bot location through a dedicated Codex Chat. Those checks establish the exercised extraction/alias paths, not every configured root/client combination. They do not independently establish automatic `-main` or `orca-bot-` naming for every live environment. The bot check was manually driven, not a scheduler-wide test. Standard Orca Worktree resolution has separate recorded live validation. These limits explain why feature implementation, isolated tests, and live-client coverage are reported separately.

## Run the tests

Run commands from the repository root. Definition and package checks use Python's standard library. Contract, mutation, preflight, Gateway, and extended runtime checks require Docker and a locally available `kong/kong-ai-gateway:2.3.2` image. These scripts use `--pull never` and do not download it. The installed-package test uses a separate image with `unzip`, described below.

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

## Reference client migration (2026-12-08)

The reference Codex installation has completed the minimal-client migration. Its launcher no longer looks up Project names or generates custom cost headers. Project derivation stays in the deployed policy; native session and request metadata still reach the existing Attribution integration.

| Previous launcher responsibility | Current owner |
|---|---|
| Project lookup and `ai-cost-project` injection | The deployed Gateway policy derives Project from supported request context. |
| Agent identity, parent, and type, previously supplied through `ai-cost-agent-id`, `ai-cost-agent-parent`, and `ai-cost-agent-type` | Gateway native Attribution reads the client's agent/thread ID, parent ID, and agent/subagent type and sets the event tags `agent-id`, `agent-parent`, and `agent-type`. This replaces launcher-supplied values with the client's own metadata. |
| Workflow run, launch surface, and environment labels | The reference setup groups costs by Project and uses native sessions for conversation tracking. Run, launch-surface, and environment labels were retired from this setup as part of that reporting choice. |
| Connection URL, provider definitions, default model, and model catalog | Native Codex configuration. The previous effective launcher model alias is preserved. |
| Authentication selection and credential handoff | A small adapter selects the existing OAuth provider or the existing bot key route. Native OAuth handling remains unchanged. |
| Public CA trust | The adapter still sets the standard `CODEX_CA_CERTIFICATE` process environment variable. It does not change the trust scope. |

The installed app-server does not support selecting a named profile. The adapter selects a provider from native configuration with a per-process `model_provider` override instead. It starts the official client directly after that setup. This is why an authentication adapter remains, even though no custom tagging logic remains in it.

New Codex 0.174.0 processes were tested through the existing subscription route on Kong AI Gateway 2.3.2 and Attribution 1.1.0. A normal streaming response used one model request, a read-only tool round trip used two, and startup without a model override used one. All four corresponding Cost events matched the expected Project, native session, Codex client classification, and the same authentication subject. Synthetic offline checks also covered normal and bot authentication selection, empty/malformed bot-key rejection, and native provider configuration loading.

This result covers those new CLI processes. Existing Orca conversations were not restarted. The complete bot scheduler, compact/resume behavior after this migration, every configured path, and all background calls were not retested. Earlier policy/parser tests remain separate evidence. Historical unmatched events remain unresolved, and API-price-based reported cost is not a subscription invoice. A base-model probe stopped on provider high demand; test-only configuration and sandbox initialization failures were resolved separately before the successful default-model probe.

## SCM context and agent names

The [Kong integration reference](https://developer.konghq.com/ai-cost-management/integrations/) lists different native inputs for the two clients. In the inspected Attribution 1.1.0 implementation, Codex's single-workspace metadata supplies remote URL and commit information, while the Claude Code integration maps native session and agent headers.

| Information | Codex | Claude Code |
|---|---|---|
| SCM repository and provider | Native Attribution reads the workspace's origin URL when present. | The documented integration uses explicit `ai-cost-scm-repository` and `ai-cost-scm-provider` inputs. A Gateway root-to-repository mapping would be a separate enrichment feature. |
| SCM branch | The documented integration uses an explicit `ai-cost-scm-branch` input. | The documented integration also uses an explicit branch input. Claude's optional Git context offers a conversation-start branch snapshot as a possible parser input. |
| SCM commit | Native Attribution reads `latest_git_commit_hash` when present. | Claude's Git snapshot includes recent commits. Extracting one as the request's current revision would require a separately defined and validated rule. |
| Logical agent display name | Native request metadata and custom role labels are client-specific; a common display-name field across both clients has not been established. | The [Gateway protocol](https://code.claude.com/docs/en/llm-gateway-protocol.md) states that a user-chosen agent name is never sent in the agent-type hint header. |

Claude's [Git context](https://code.claude.com/docs/en/settings-reference.md#includegitinstructions) is a snapshot read at conversation startup. It includes branch, status, and recent commits, and can be disabled. It therefore describes startup context rather than a live Git query for every request. Enriching SCM tags from that text would add parsing and freshness rules beyond the current Project feature.

`agent-name` means an agent's display name in the [Cost Management vocabulary](https://developer.konghq.com/ai-cost-management/attribution/). Setting it to the fixed strings `Codex` or `Claude Code` would repeat the client classification already available in `context.client`. The reference setup uses that existing field for client comparison and reserves logical names for use cases such as distinct named bots. A bot's directory slug and its display name need an explicit naming rule.

The current feature choice remains Project derivation. Native attribution supplies the standard dimensions it can recognize; future SCM enrichment or agent naming can be added as independently enabled features when the reporting use case requires them.
