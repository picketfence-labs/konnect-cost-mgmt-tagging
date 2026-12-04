# konnect-cost-mgmt-tagging

Derive Konnect Cost Management tags from AI client requests with a configurable
Kong AI Gateway policy.

## Project status

Design in progress. Runtime code and installable releases are not available yet.
Start with the [design draft](docs/design.md) to review the proposed configuration,
request processing, distribution, and acceptance criteria.

## Initial scope

- Select Claude Code, Codex, or all supported clients.
- Optionally map an Orca worktree path to a Cost Management project.
- Enable or disable each tagging feature independently.
- Add client adapters and tagging features without forking the policy.
- Provide a shared Lua implementation for installation on data planes and
  distribution through Plugin Streaming.

Project mappings belong in your deployment configuration. Public examples use
synthetic paths and project names.

## Planned distribution

| Mode | Code distribution |
|---|---|
| Installed | Install the plugin package on each data plane and register its schema in Konnect. |
| Streaming | Register the schema and handler in Konnect, which distributes the handler to data planes. |

Both modes will use the same versioned handler, schema, and configuration contract.
Publishing a GitHub release does not automatically install or update a policy in
your Konnect organization.

## Contribute to the design

Use a feature branch and pull request. Configuration names and defaults in the
design are proposals until reviewed. Implementation starts after the initial
design review.

## License

A software license has not been selected. This repository does not yet include a
LICENSE file.
