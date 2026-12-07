# Changelog

[English](CHANGELOG.md) | [日本語](CHANGELOG.ja.md) · [Overview](README.md)

This file records changes to the policy and its distribution. The candidate version is `0.1.0`; there are no published releases yet.

## Unreleased

### Added

- Derive `ai-cost-project` from recognized Claude Code and Codex context, including standard Orca Worktree paths.
- Add feature-controlled repository, bot, and fixed-project rules with longest-root matching.
- Generate DP-installed and Plugin Streaming distributions from one handler and schema, with build manifests, checksums, and the MIT license.
- Add contract, mutation, preflight, Gateway, client-request, packaging, and recovery checks with explicit validation boundaries.

### Changed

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
