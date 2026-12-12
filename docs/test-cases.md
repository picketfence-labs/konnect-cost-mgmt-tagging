# Test case catalog

[English](test-cases.md) | [日本語](test-cases.ja.md) · [Policy and validation](../POLICY.md)

This catalog describes inputs and expected behavior. It is not a pass log. The original definitions retain `not_run`; recorded execution results and limitations are described in [POLICY](../POLICY.md#validation-record).

The exact headers, bodies, configuration, and expected counters are in [cases.json](../tests/cases.json) and [layout-project-cases.json](../tests/layout-project-cases.json). Sequential expected results below describe requests within one fixture sequence. The separate [Codex body](../tests/codex-body-cases.json) and [Claude system](../tests/claude-system-cases.json) regressions supplement this original catalog.

## Common expectations

Preserve existing project values, skip unnecessary body reads, and add only the project input. Unknown or ambiguous context stays untagged. Optional extraction must not terminate an otherwise valid request. Body bytes, unrelated headers, authentication, native attribution, and SSE remain unchanged under the relevant fixtures. Invalid configuration is tested separately from an invalid request.

## Configuration and request cases

| ID | Input or condition | Expected behavior |
|---|---|---|
| `SEL-01` | Select Claude and process a Claude request | Set `project-a`. |
| `SEL-02` | Select Claude and skip Codex | No derived project; no body read. |
| `SEL-03` | Select Codex and process a Codex request | Set `project-a`; no body read. |
| `SEL-04` | Select Codex and skip Claude | No derived project; no body read. |
| `SEL-05` | Select all and process Claude | Set `project-a`. |
| `SEL-06` | Select all and process Codex | Set `project-a`; no body read. |
| `SEL-07` | Ignore arbitrary cwd from an unrecognized client | No derived project. |
| `SEL-08` | Skip conflicting native client signals | No derived project. |
| `SW-01` | Disable Orca extraction for Claude | No derived project; no body read. |
| `SW-02` | Disable Orca extraction for Codex | No derived project; no body read. |
| `SW-03` | Treat omitted feature settings as disabled | No derived project; no body read. |
| `SW-04` | Use all clients when client is omitted | Set `project-a`; no body read. |
| `CFG-01` | Reject an unknown client | Reject before sending a request. |
| `CFG-02` | Reject a string in place of a Boolean | Reject before sending a request. |
| `CFG-03` | Reject an unknown feature | Reject before sending a request. |
| `CFG-04` | Reject the retired overwrite setting | Reject before sending a request. |
| `CFG-05` | Reject the retired per-project mapping setting | Reject before sending a request. |
| `EX-01` | Preserve an explicit Claude project | Preserve existing values; no body read. |
| `EX-02` | Preserve an explicit Codex project | Preserve existing values; no body read. |
| `EX-03` | Preserve an empty project | Preserve existing values; no body read. |
| `EX-04` | Match the project header case-insensitively | Preserve existing values; no body read. |
| `EX-05` | Preserve duplicate project values | Preserve existing values; no body read. |
| `EX-06` | Preserve a whitespace-only project | Preserve existing values; no body read. |
| `EX-07` | Skip malformed body parsing when a project exists | Preserve existing values; no body read. |
| `EX-08` | Skip malformed Codex metadata when a project exists | Preserve existing values; no body read. |
| `CDX-01` | Resolve a nested path from one workspace | Set `project-a`; no body read. |
| `CDX-02` | Skip multiple different workspaces | No derived project; no body read. |
| `CDX-03` | Skip an auxiliary request without workspaces | No derived project; no body read. |
| `CDX-04` | Skip empty workspaces without eligible fallback | No derived project; no body read. |
| `CDX-05` | Skip malformed JSON metadata | No derived project; no body read. |
| `CDX-06` | Skip null metadata | No derived project; no body read. |
| `CDX-07` | Skip a workspace with the wrong type | No derived project; no body read. |
| `CDX-08` | Skip duplicate native metadata headers | No derived project; no body read. |
| `CLA-01` | Read string message content | Set `project-a`. |
| `CLA-02` | Resolve the Worktree from a nested cwd | Set `project-a`. |
| `CLA-03` | Read an environment in a later message | Set `project-a`. |
| `CLA-04` | Accept repeated matching environments | Set `project-a`. |
| `CLA-05` | Skip conflicting environments | No derived project. |
| `CLA-06` | Ignore an environment quoted in prose | No derived project. |
| `CLA-07` | Do not infer cwd from a conversation-file path | No derived project. |
| `CLA-08` | Ignore an environment inside tool_result | No derived project. |
| `CLA-09` | Skip tagging on malformed JSON | No derived project. |
| `CLA-10` | Skip an environment without a cwd line | No derived project. |
| `CLA-11` | Skip an auxiliary request with only a native session | No derived project. |
| `PATH-01` | Skip a path outside Orca | No derived project; no body read. |
| `PATH-02` | Reject a lookalike Orca directory | No derived project; no body read. |
| `PATH-03` | Reject a relative path | No derived project; no body read. |
| `PATH-04` | Skip a path without a Worktree name | No derived project; no body read. |
| `PATH-05` | Reject parent traversal | No derived project; no body read. |
| `PATH-06` | Reject dot segments | No derived project; no body read. |
| `PATH-07` | Reject repeated separators | No derived project; no body read. |
| `PATH-08` | Reject control characters | No derived project; no body read. |
| `PATH-09` | Do not guess between multiple Orca boundaries | No derived project; no body read. |
| `PATH-10` | Preserve a valid Japanese Worktree name | Set `案件-a`; no body read. |
| `PATH-11` | Group equal Worktree names across repositories | Set `project-a`; no body read. |
| `PATH-12` | Preserve literal URL-looking escape sequences | Set `project%2Fa`; no body read. |
| `PATH-13` | Reject an oversized Worktree name without truncation | No derived project; no body read. |
| `SEQ-01` | Group sessions and models in the same Worktree | Set `project-a`; no body read → Set `project-a`; no body read → Set `project-a`. |
| `SEQ-02` | Do not reuse a previous project when context is missing | Set `project-a` → No derived project → Set `project-b`. |
| `SEQ-03` | Keep alternating Worktree requests separate | Set `project-a`; no body read → Set `project-b`; no body read → Set `project-a`; no body read. |
| `ERR-01` | Skip optional tagging on a body PDK exception | No derived project. |
| `ERR-02` | Skip optional tagging on a header PDK exception | No derived project; no body read. |
| `ERR-03` | Preserve request flow when the output PDK fails before writing | No derived project; no body read. |

## Integration scenarios

These scenarios have distinct environment, evidence, and cleanup requirements. Their presence in the catalog does not claim that every environment has passed.

| ID | Scenario | Expected verification |
|---|---|---|
| `GW-01` | Load both distributions under 2.3.2 strict | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-02` | Check global rewrite order relative to Attribution | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-03` | Preserve explicit project, native attribution, and authentication | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-04` | Check large bodies and Gateway boundaries | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-05` | Preserve SSE content, order, and tool round trips | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-06` | Exercise continue, compact, resume, and model changes | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-07` | Process concurrent sessions and Worktrees | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-08` | Keep raw context out of logs and tags | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `GW-09` | Observe and report parsing cost | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `PKG-01` | Build both distributions from one source state | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `PKG-02` | Install and test the generated package | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `STR-01` | Check Streaming from CP registration to DP delivery | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `STR-02` | Reject invalid artifacts and configuration before deployment | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `LIVE-01` | Record the local deployment baseline and rollback source | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `LIVE-02` | Match client requests with Cost events in the local Gateway | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `UPD-01` | Update Streaming and restore the previous version | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `UPD-02` | Restore a previous installed package | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `MODE-01` | Switch distribution methods without loading duplicate names | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `CLEAN-01` | Remove references and temporary test resources | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |
| `EXT-01` | Keep a future feature independent of the project feature | Validate the scenario outputs, evidence, and cleanup in the JSON definition. |

## Repository and bot rule cases

| ID | Input or condition | Expected behavior |
|---|---|---|
| `LAY-01` | Codex: Repository descendant | Set `example-main`; no body read. |
| `LAY-02` | Codex: Fixed main alias | Set `main`; no body read. |
| `LAY-03` | Codex: Bot collection rule | Set `orca-bot-review`; no body read. |
| `LAY-04` | Codex: Fixed bot alias | Set `orca-bot-vault`; no body read. |
| `LAY-05` | Codex: Standard Worktree | Set `project-a`; no body read. |
| `LAY-06` | Codex: Directory boundary mismatch | No derived project; no body read. |
| `LAY-07` | Codex: Repository collection root itself | No derived project; no body read. |
| `LAY-08` | Codex: Bot collection root itself | No derived project; no body read. |
| `LAY-09` | Codex: Unknown layout | No derived project; no body read. |
| `LAY-10` | Codex: Parent traversal | No derived project; no body read. |
| `LAY-11` | Codex: Unicode path | Set `検証用-main`; no body read. |
| `LAY-12` | Codex: Fixed repository rule with its feature disabled | No derived project; no body read. |
| `LAY-13` | Codex: Fixed bot rule with its feature disabled | No derived project; no body read. |
| `LAY-14` | Codex: Preserve explicit project | Preserve existing values; no body read. |
| `LAY-15` | Codex: Preserve empty project | Preserve existing values; no body read. |
| `LAY-16` | Codex: Preserve duplicate projects | Preserve existing values; no body read. |
| `LAY-17` | Codex: Nonselected client | No derived project; no body read. |
| `LAY-18` | Codex: All features disabled by default | No derived project; no body read. |
| `LAY-19` | Codex: Resolve repository with Orca disabled | Set `example-main`; no body read. |
| `LAY-20` | Codex: Alternate main and bot across sessions | Set `main` → Set `orca-bot-review` → No derived project. |
| `LAY-21` | Claude: Repository descendant | Set `example-main`. |
| `LAY-22` | Claude: Fixed main alias | Set `main`. |
| `LAY-23` | Claude: Bot collection rule | Set `orca-bot-review`. |
| `LAY-24` | Claude: Fixed bot alias | Set `orca-bot-vault`. |
| `LAY-25` | Claude: Standard Worktree | Set `project-a`. |
| `LAY-26` | Claude: Directory boundary mismatch | No derived project. |
| `LAY-27` | Claude: Repository collection root itself | No derived project. |
| `LAY-28` | Claude: Bot collection root itself | No derived project. |
| `LAY-29` | Claude: Unknown layout | No derived project. |
| `LAY-30` | Claude: Parent traversal | No derived project. |
| `LAY-31` | Claude: Unicode path | Set `検証用-main`. |
| `LAY-32` | Claude: Fixed repository rule with its feature disabled | No derived project. |
| `LAY-33` | Claude: Fixed bot rule with its feature disabled | No derived project. |
| `LAY-34` | Claude: Preserve explicit project | Preserve existing values; no body read. |
| `LAY-35` | Claude: Preserve empty project | Preserve existing values; no body read. |
| `LAY-36` | Claude: Preserve duplicate projects | Preserve existing values; no body read. |
| `LAY-37` | Claude: Nonselected client | No derived project; no body read. |
| `LAY-38` | Claude: All features disabled by default | No derived project; no body read. |
| `LAY-39` | Claude: Resolve repository with Orca disabled | Set `example-main`. |
| `LAY-40` | Claude: Alternate main and bot across sessions | Set `main` → Set `orca-bot-review` → No derived project. |
| `LAY-41` | Codex body fallback to main | Set `main`. |
| `LAY-42` | Codex body fallback to a fixed bot | Set `orca-bot-vault`. |
| `LAY-43` | Choose the longest matching root | Set `specific`; no body read. |
| `LAY-44` | Choose an explicit rule before standard Orca derivation | Set `explicit-alias`; no body read. |
| `LAY-45` | Reject a relative root | Reject before sending a request. |
| `LAY-46` | Reject a root consisting only of slash | Reject before sending a request. |
| `LAY-47` | Reject a trailing slash in a root | Reject before sending a request. |
| `LAY-48` | Reject a dot segment in a root | Reject before sending a request. |
| `LAY-49` | Reject a parent segment in a root | Reject before sending a request. |
| `LAY-50` | Reject repeated separators in a root | Reject before sending a request. |
| `LAY-51` | Reject an unknown mode | Reject before sending a request. |
| `LAY-52` | Reject an unknown feature | Reject before sending a request. |
| `LAY-53` | Reject a mode/feature mismatch | Reject before sending a request. |
| `LAY-54` | Reject a missing fixed project | Reject before sending a request. |
| `LAY-55` | Reject project on a nonfixed rule | Reject before sending a request. |
| `LAY-56` | Reject an empty fixed project | Reject before sending a request. |
| `LAY-57` | Reject an oversized project | Reject before sending a request. |
| `LAY-58` | Reject control characters in a project | Reject before sending a request. |
| `LAY-59` | Reject control characters in a root | Reject before sending a request. |
| `LAY-60` | Reject an oversized root | Reject before sending a request. |
| `LAY-61` | Reject conflicting rules at the same root | Reject before sending a request. |
| `LAY-62` | Reject duplicate roots | Reject before sending a request. |
| `LAY-63` | Reject 129 rules | Reject before sending a request. |
| `LAY-64` | Reject a string in place of a Boolean | Reject before sending a request. |
| `LAY-65` | Reject an unknown rule field | Reject before sending a request. |
| `LAY-66` | Treat null rules as empty and keep Worktree derivation | Set `project-a`; no body read. |
| `LAY-67` | Enable repository only with other features omitted | Set `example-main`; no body read. |
| `LAY-68` | Accept the 128-rule boundary | Set `allowed-127`; no body read. |
| `LAY-69` | Accept a 256-character Unicode fixed project | Set `許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許許`; no body read. |
| `LAY-70` | Accept body cwd candidates resolving to one project | Set `example-main`. |
| `LAY-71` | Skip body cwd candidates resolving to different projects | No derived project. |

Run `python3 -I -B tests/validate_cases.py` to check the catalog against the definitions. See [POLICY](../POLICY.md#run-the-tests) for runtime and packaging tests.
