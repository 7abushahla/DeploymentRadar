# Deployment Radar

A live map of edge and neuromorphic deployment. It pulls papers and industry news every day, tags each item with the
platform it runs on, the application, the precision and the toolchain, and shows which hardware, applications and
groups are gaining ground. It covers conventional edge hardware (MCUs, MCUs with NPUs, edge accelerators, FPGAs) and
neuromorphic hardware in one view.

The project is in Phase 0: building the data spine and measuring volume, tagger quality, map coverage, vendor feeds
and model usage before the backfill and the site.

## Development

```bash
uv venv && uv pip install -e '.[dev]'
uv run pytest -q
```

Tests never touch the network and never call a model.

## Environment

- `RADAR_CONTACT_EMAIL` (optional): contact address sent to OpenAlex's polite pool. Never commit it.
- `OPENALEX_API_KEY` (map only) and `S2_API_KEY`: free keys. Put them in an untracked `.env` file at the repository root (`KEY=value` lines, loaded automatically). Never commit them.
- `RADAR_MODEL_BACKEND`: `cli` (default, Claude Code in print mode with a subscription token) or `api`
  (`ANTHROPIC_API_KEY`).

## Phase 0 commands

Added as the measurement scripts land.
