# Changelog

[English](CHANGELOG.md) | [日本語](CHANGELOG.ja.md) · [Overview](README.md)

This file records changes to the policy and its distribution. The candidate version is `0.1.0`; there are no published releases yet.

## Unreleased

### Added

- Add declarative Plugin Streaming and DP-installed manifests with direct Lua file references, plus a custom DP Dockerfile and a restricted build context.
- Derive `ai-cost-project` from recognized Claude Code and Codex context, including standard Orca Worktree paths.
- Add feature-controlled repository, bot, and fixed-project rules with longest-root matching.
- Generate DP-installed and Plugin Streaming distributions from one handler and schema, with build manifests, checksums, and the MIT license.
- Add contract, mutation, preflight, Gateway, client-request, packaging, and recovery checks with explicit validation boundaries.

### Changed

- Reorganize the documentation around the policy's purpose: derive and set Project for usage and cost grouping. Present native Attribution, client migration, and optional extensions as supporting context.
- Record the completed reference Codex launcher migration: remove custom cost-tag generation, move fixed settings to native configuration, and retain authentication selection plus public-CA setup. Document the four matched real-request events and the untested scope separately from policy tests.
- State the minimal client contract explicitly: no launcher-generated cost tags, native attribution retained, and an OAuth-only dynamic adapter as the target for OAuth routes.
- Explain Project grouping choices with separate Orca, repository, bot, and fixed-alias examples; document tag ownership, omitted optional dimensions, and feature-specific test coverage.
- Describe Cost Management tagging needs independently of a particular client-launcher setup, and document the Orca validation scope.
- Use main-branch source and standard kongctl plan/apply for deployment, with Plugin Streaming as the primary method.
- Replace the human-facing documentation with English-primary README, INSTRUCTION, POLICY, and CHANGELOG pages and corresponding Japanese editions.
- Include the bilingual primary documents in source distributions and retain navigation from previous documentation paths.
- Explain the difference between schema defaults, the generated Orca-only policy, and separately reviewed custom instance payloads.

### Fixed

- Handle Codex requests that lack workspace metadata by using a narrowly qualified native environment fallback.
- Recognize Claude Code environment sections combined into system content after compaction.
- Strengthen release verification for missing or modified manifests, checksums, registrations, and source archives.
- Reject unexpected output files and symlinks, including symlinks in source parent directories, and exclude untracked auxiliary source from directory-based packaging inputs.

### Compatibility and known limits

- The validated target is Kong AI Gateway 2.3.2. Other Gateway and future client versions require additional validation.
- Existing project input remains authoritative. Missing or ambiguous context remains untagged; there is no cross-request project cache.
- Historical unmatched Cost events remain unresolved. A successful policy test is not an event-delivery guarantee.

The [validation record](POLICY.md#validation-record) explains the recorded results and gaps. A release entry and date will be added when a tag and artifacts are actually published.
