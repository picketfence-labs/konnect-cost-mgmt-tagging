# Repository working rules

Read [POLICY.md](POLICY.md) before changing configuration or runtime behavior. Read [INSTRUCTION.md](INSTRUCTION.md) for deployment and recovery and [CHANGELOG.md](CHANGELOG.md) for the release state. This is a development implementation; do not describe it as a published release.

- Keep the client adapters separate from independently enabled tagging features.
- Preserve one shared implementation for DP-installed and Plugin Streaming distributions.
- Use synthetic request data and configuration examples. Never copy credentials, private request captures, or product-internal source into this repository.
- Keep case definitions and execution evidence separate. Read [docs/test-cases.md](docs/test-cases.md) before implementation changes. `tests/validate_cases.py` validates definitions, not runtime behavior.
- Work on a branch and submit changes through a pull request. Leave merge and release publication to the maintainer.
- Keep English as the primary human-facing documentation and maintain corresponding Japanese editions. Match commands, defaults, constraints, and claims across languages. Source identifiers and command names remain unchanged.
- Package both languages and check navigation whenever documentation paths change. Keep compatibility links from previous document paths.
- Record only commands and results supported by actual tools and evidence. Do not turn historical test success into a claim of complete runtime or Cost-event coverage.

- Deployment uses the declarative manifests under `deploy/` with standard kongctl plan/apply. Keep Plugin Streaming as the primary guide. The legacy imperative helper is not a prerequisite for deployment. Preserve external Gateway references and namespace boundaries.
