# Repository instructions

Read [docs/design.md](docs/design.md) before changing the configuration or runtime
behavior. The current branch contains a design draft, not a released plugin.

- Keep request adapters separate from independently enabled tagging features.
- Maintain one implementation for installed and Streaming distribution.
- Use synthetic request fixtures and deployment mappings in public files.
- Do not copy product internals or runtime credentials into this repository.
- Use feature branches and pull requests; leave merging to a maintainer.
- Add runnable validation commands with the implementation that provides them.
  Do not invent a test or installation command for the design-only scaffold.
